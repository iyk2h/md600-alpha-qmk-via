/* SPDX-License-Identifier: GPL-2.0-or-later */
/* MD600 Alpha stock-protocol RGB driver, implemented from observed MMIO.
 * Sources: L V1.02.06 / R V1.02.00, application base 0x3200.
 * There is no assumption about the unidentified external LED controller.
 * See notes/RGB_DRIVER_EVIDENCE.md and notes/test_rgb_stock.py.
 */
#include "alpha_rgb.h"
#include "alpha_rgb_tables.h"
#include <string.h>

#ifndef ALPHA_RGB_HOST_TEST
#    include "quantum.h"
#    include "hal.h"
#    include "rgb_matrix.h"
#    include "rgb_matrix_drivers.h"
#    include "timer.h"
#    include "wait.h"
#else
extern uint32_t alpha_rgb_test_millis(void);
extern void alpha_rgb_test_pin(uint8_t signal, bool high);
#endif

/* Signals use protocol names, not unverified LED IC pin names. */
enum { SIGNAL_DATA, SIGNAL_CLOCK, SIGNAL_QUALIFIER };

static uint16_t channel_buffer[ALPHA_RGB_BANKS * ALPHA_RGB_CHANNELS];
static bool initialized, active, suspended, local_light;
static uint8_t bank, configuration_countdown;

#ifdef ALPHA_BUILD_LEFT
static uint8_t render_colors[ALPHA_RGB_LED_COUNT * 3];
static uint8_t pending_remote[ALPHA_RGB_RIGHT_COUNT * 3];
static uint8_t sending_remote[ALPHA_RGB_RIGHT_COUNT * 3];
static bool pending_enabled, sending_enabled, remote_dirty = true;
static uint8_t sending_part, sending_sequence;
static uint32_t last_remote_started;
#else
static uint8_t receiving_remote[ALPHA_RGB_RIGHT_COUNT * 3];
static uint8_t receiving_sequence;
static bool receiving_first, receiving_enabled, received_frame;
static uint32_t last_remote_received;
#endif

static uint32_t millis(void) {
#ifdef ALPHA_RGB_HOST_TEST
    return alpha_rgb_test_millis();
#else
    return timer_read32();
#endif
}

void alpha_rgb_pack_channels(bool right, const uint8_t *rgb, uint16_t channels[128]) {
    const uint8_t *map = right ? alpha_rgb_right_bank_map : alpha_rgb_left_bank_map;
    memset(channels, 0, 128 * sizeof(*channels));
    for (uint8_t b = 0; b < 8; ++b) {
        for (uint8_t slot = 0; slot < 5; ++slot) {
            const uint8_t led = map[b * 5 + slot];
            if (led == 255) continue;
            for (uint8_t component = 0; component < 3; ++component) {
                channels[b * 16 + slot + component * 5] = alpha_rgb_gamma[rgb[led * 3 + component]];
            }
        }
    }
}

static void accept_local_colors(const uint8_t *colors, bool enabled) {
#ifdef ALPHA_BUILD_LEFT
    alpha_rgb_pack_channels(false, colors, channel_buffer);
#else
    alpha_rgb_pack_channels(true, colors, channel_buffer);
#endif
    local_light = false;
    if (enabled) {
        for (uint8_t i = 0; i < 128; ++i) {
            if (channel_buffer[i] >> 6) {
                local_light = true;
                break;
            }
        }
    }
}

#ifndef ALPHA_RGB_HOST_TEST
#    ifdef ALPHA_BUILD_LEFT
#        define DATA_PORT GPIOB
#        define DATA_PAD 3
#        define CLOCK_PORT GPIOC
#        define CLOCK_PAD 15
#        define QUALIFIER_PORT GPIOB
#        define QUALIFIER_PAD 5
#        define ENABLE_PORT GPIOB
#        define ENABLE_PAD 4
#        define GCLK_PORT GPIOD
#        define GCLK_PAD 0
#        define GCLK_AF 13
#        define GCLK_BASE UINT32_C(0x40034000)
#        define GCLK_GATE (UINT32_C(1) << 28)
#        define SENSE_SHIFT 1u
#    else
#        define DATA_PORT GPIOC
#        define DATA_PAD 12
#        define CLOCK_PORT GPIOA
#        define CLOCK_PAD 14
#        define QUALIFIER_PORT GPIOA
#        define QUALIFIER_PAD 15
#        define ENABLE_PORT GPIOC
#        define ENABLE_PAD 11
#        define GCLK_PORT GPIOC
#        define GCLK_PAD 10
#        define GCLK_AF 4
#        define GCLK_BASE UINT32_C(0x4006F000)
#        define GCLK_GATE (UINT32_C(1) << 9)
#        define SENSE_SHIFT 0u
#    endif
#    define SENSE_MASK (UINT32_C(0xFF) << SENSE_SHIFT)
#    define TM_REG(offset) (*(volatile uint32_t *)(GCLK_BASE + (offset)))

static void pin_mode(ioportid_t port, uint8_t pad, uint8_t af, bool output) {
    const uint32_t mask = UINT32_C(1) << pad;
    const uintptr_t port_index = ((uintptr_t)port - UINT32_C(0x400B0000)) >> 13;
    volatile uint32_t *af_reg = (volatile uint32_t *)(UINT32_C(0x40022020) + port_index * 8 + (pad / 8) * 4);
    const uint8_t shift = (pad % 8) * 4;
    port->ODR &= ~mask;
    port->PUR &= ~mask;
    port->PDR &= ~mask;
    port->INER &= ~mask;
    /* Stock DRVR is a two-bit field. Avoid PAL's one-bit drive mask. */
    port->DRVR &= ~(UINT32_C(3) << (pad * 2));
    *af_reg = (*af_reg & ~(UINT32_C(15) << shift)) | ((uint32_t)af << shift);
    if (output) port->DIRCR |= mask;
    else port->DIRCR &= ~mask;
}

static void serial_pins(bool enabled) {
    if (enabled) {
        DATA_PORT->SRR = UINT32_C(1) << DATA_PAD;
        CLOCK_PORT->SRR = UINT32_C(1) << CLOCK_PAD;
        QUALIFIER_PORT->SRR = UINT32_C(1) << QUALIFIER_PAD;
    }
    pin_mode(DATA_PORT, DATA_PAD, 0, enabled);
    pin_mode(CLOCK_PORT, CLOCK_PAD, 0, enabled);
    pin_mode(QUALIFIER_PORT, QUALIFIER_PAD, 0, enabled);
}
#endif

static inline void data_write(bool high) {
#ifdef ALPHA_RGB_HOST_TEST
    alpha_rgb_test_pin(SIGNAL_DATA, high);
#else
    if (high) DATA_PORT->SRR = UINT32_C(1) << DATA_PAD;
    else DATA_PORT->RR = UINT32_C(1) << DATA_PAD;
#endif
}

static inline void clock_write(bool high) {
#ifdef ALPHA_RGB_HOST_TEST
    alpha_rgb_test_pin(SIGNAL_CLOCK, high);
#else
    if (high) CLOCK_PORT->SRR = UINT32_C(1) << CLOCK_PAD;
    else CLOCK_PORT->RR = UINT32_C(1) << CLOCK_PAD;
#endif
}

static inline void qualifier_write(bool high) {
#ifdef ALPHA_RGB_HOST_TEST
    alpha_rgb_test_pin(SIGNAL_QUALIFIER, high);
#else
    if (high) QUALIFIER_PORT->SRR = UINT32_C(1) << QUALIFIER_PAD;
    else QUALIFIER_PORT->RR = UINT32_C(1) << QUALIFIER_PAD;
#endif
}

static inline void protocol_nop(void) {
    __asm__ volatile("nop" ::: "memory");
}

/* L:0xBE44, R:0x996C. Every write is intentional, including repeated levels. */
void alpha_rgb_serial_command(uint8_t pulses) {
    qualifier_write(false);
    protocol_nop();
    protocol_nop();
    qualifier_write(true);
    for (uint8_t i = 0; i < pulses; ++i) {
        clock_write(false);
        protocol_nop();
        protocol_nop();
        clock_write(true);
        protocol_nop();
    }
    qualifier_write(false);
}

/* L:0xBE7C, R:0x99A0. Stock shifts the most significant bit first. */
static void serial_bits(uint16_t value, uint8_t count) {
    for (uint8_t i = 0; i < count; ++i) {
        protocol_nop();
        clock_write(false);
        data_write((value & 0x8000u) != 0);
        clock_write(true);
        value <<= 1;
    }
}

/* L:0x834C, R:0x687C. Sixteen channels, descending, ten clocks/channel.
 * The first nine clocks have qualifier LOW; the tenth has it HIGH. */
void alpha_rgb_serial_bank(const uint16_t channels[16], uint8_t *countdown) {
    if (*countdown && ((--*countdown & 0xF3u) == 0)) {
        alpha_rgb_serial_command(18);
        serial_bits(0, 2);
        clock_write(false);
        qualifier_write(true);
        serial_bits(0x0C00, 8);
        data_write(true);
        qualifier_write(false);
        protocol_nop();
        protocol_nop();
        qualifier_write(true);
    }
    for (int8_t channel = 15; channel >= 0; --channel) {
        const uint16_t value = channels[(uint8_t)channel];
        qualifier_write(false);
        serial_bits(value, 9);
        clock_write(false);
        qualifier_write(true);
        data_write((value & (1u << 6)) != 0);
        clock_write(true);
    }
    data_write(true);
}

uint8_t alpha_rgb_next_remote_packet(uint8_t out[64]) {
#ifdef ALPHA_BUILD_LEFT
    const uint32_t now = millis();
    if (!sending_part) {
        const uint32_t elapsed = now - last_remote_started;
        /* At most 50 complete RGB frames/second; a periodic snapshot also
         * restores the right half after a reset or cable reconnection. */
        if (elapsed < 20 || (!remote_dirty && elapsed < 200)) return 0;
        memcpy(sending_remote, pending_remote, sizeof(sending_remote));
        sending_enabled = pending_enabled && !suspended;
        remote_dirty = false;
        ++sending_sequence;
        last_remote_started = now;
    }
    out[0] = 0xAC;
    out[1] = 0x4C;
    out[2] = 1;
    out[3] = sending_sequence;
    out[4] = sending_part;
    out[5] = sending_enabled;
    memcpy(out + 6, sending_remote + sending_part * 51, 51);
    sending_part ^= 1;
    return ALPHA_RGB_REMOTE_PACKET_SIZE;
#else
    (void)out;
    return 0;
#endif
}

bool alpha_rgb_receive_remote_packet(const uint8_t *data, uint8_t length) {
#ifdef ALPHA_BUILD_RIGHT
    if (length != ALPHA_RGB_REMOTE_PACKET_SIZE || data[0] != 0xAC ||
        data[1] != 0x4C || data[2] != 1 || data[4] > 1 || data[5] > 1) return false;
    if (data[4] == 0) {
        receiving_sequence = data[3];
        receiving_enabled = data[5];
        receiving_first = true;
        memcpy(receiving_remote, data + 6, 51);
        return true;
    }
    if (!receiving_first || receiving_sequence != data[3] || receiving_enabled != (bool)data[5]) return false;
    memcpy(receiving_remote + 51, data + 6, 51);
    receiving_first = false;
    accept_local_colors(receiving_remote, receiving_enabled);
    last_remote_received = millis();
    received_frame = true;
    return true;
#else
    (void)data;
    (void)length;
    return false;
#endif
}

#ifndef ALPHA_RGB_HOST_TEST
static void timer_stop(void) {
    TM_REG(0x10) = 0;
    TM_REG(0x80) = (TM_REG(0) & (UINT32_C(1) << 24)) ? TM_REG(0x88) : 0;
}

static void hardware_off(void) {
    GPIOA->RR = SENSE_MASK;
    timer_stop();
    ENABLE_PORT->SRR = UINT32_C(1) << ENABLE_PAD;
    serial_pins(false);
    active = false;
}

static void hardware_init(void) {
    ENABLE_PORT->SRR = UINT32_C(1) << ENABLE_PAD;
    pin_mode(ENABLE_PORT, ENABLE_PAD, 0, true);
    serial_pins(false);
    /* GCLK is independent of the serial clock. These are exact active
     * pin records L:0xE051 / R:0xAA2A and timer records E318 / ACF0.
     * The common clock is 48 MHz. SCTM0/GPTM1 use channel0 mode7,
     * reload2, prescaler0 and compare1, as in the stock initialization. */
#ifdef ALPHA_BUILD_LEFT
    GCLK_PORT->SRR = UINT32_C(1) << GCLK_PAD;
#else
    GCLK_PORT->RR = UINT32_C(1) << GCLK_PAD;
#endif
    pin_mode(GCLK_PORT, GCLK_PAD, GCLK_AF, true);
    (*(volatile uint32_t *)UINT32_C(0x40088030)) |= GCLK_GATE;
    TM_REG(0x10) = 0;
    TM_REG(0x40) = 7;
    TM_REG(0x74) = 0;
    TM_REG(0x50) = 1;
    TM_REG(0x88) = 2;
    TM_REG(0x84) = 0;
    TM_REG(0x80) = 0;
    TM_REG(0x90) = 1;
    initialized = true;
    hardware_off();
}

static void hardware_on(void) {
    ENABLE_PORT->RR = UINT32_C(1) << ENABLE_PAD;
    wait_us(100);
    serial_pins(true);
    bank = 0;
    configuration_countdown = 255;
    alpha_rgb_serial_bank(channel_buffer, &configuration_countdown);
    alpha_rgb_serial_command(2);
    qualifier_write(true);
    active = true;
}

void alpha_rgb_before_scan(void) {
    if (!initialized || !active) return;
    /* Same ordering as the stock combined scan/refresh interrupt.
     * All bank lines must be LOW before they become matrix inputs. */
    GPIOA->RR = SENSE_MASK;
    timer_stop();
    wait_us(10);
    alpha_rgb_serial_command(2);
    qualifier_write(true);
}

void alpha_rgb_after_scan(void) {
    if (!initialized) return;
#ifdef ALPHA_BUILD_RIGHT
    if (received_frame && (uint32_t)(millis() - last_remote_received) >= 500) {
        local_light = false;
        received_frame = false;
        receiving_first = false;
    }
#endif
    if (suspended || !local_light) {
        if (active) hardware_off();
        return;
    }
    if (!active) hardware_on();
    GPIOA->SRR = UINT32_C(1) << (bank + SENSE_SHIFT);
    TM_REG(0x10) = 1;
    bank = (bank + 1) & 7;
    alpha_rgb_serial_bank(channel_buffer + bank * 16, &configuration_countdown);
}

void alpha_rgb_set_suspended(bool state) {
    if (state == suspended) return;
    suspended = state;
#ifdef ALPHA_BUILD_LEFT
    remote_dirty = true;
#endif
    if (initialized && suspended && active) hardware_off();
}

static void set_color(int index, uint8_t red, uint8_t green, uint8_t blue) {
#ifdef ALPHA_BUILD_LEFT
    if ((unsigned)index >= ALPHA_RGB_LED_COUNT) return;
    render_colors[index * 3] = red;
    render_colors[index * 3 + 1] = green;
    render_colors[index * 3 + 2] = blue;
#else
    /* The left half is the effect/VIA authority. Independent right-side
     * QMK rendering must not overwrite the received complete frame. */
    (void)index; (void)red; (void)green; (void)blue;
#endif
}

static void set_color_all(uint8_t red, uint8_t green, uint8_t blue) {
    for (uint8_t index = 0; index < ALPHA_RGB_LED_COUNT; ++index) set_color(index, red, green, blue);
}

static void flush(void) {
#ifdef ALPHA_BUILD_LEFT
    const bool enabled = rgb_matrix_is_enabled();
    accept_local_colors(render_colors, enabled);
    const uint8_t *right = render_colors + ALPHA_RGB_LEFT_COUNT * 3;
    if (memcmp(pending_remote, right, sizeof(pending_remote)) != 0 || pending_enabled != enabled) remote_dirty = true;
    memcpy(pending_remote, right, sizeof(pending_remote));
    pending_enabled = enabled;
#endif
}

led_config_t g_led_config = {
    ALPHA_RGB_MATRIX_MAP,
    ALPHA_RGB_POINTS,
    /* All 64 LEDs are switch lights, including the two B and space keys. */
    { [0 ... ALPHA_RGB_LED_COUNT - 1] = LED_FLAG_KEYLIGHT }
};

const rgb_matrix_driver_t rgb_matrix_driver = {
    .init = hardware_init,
    .set_color = set_color,
    .set_color_all = set_color_all,
    .flush = flush,
};
#endif
