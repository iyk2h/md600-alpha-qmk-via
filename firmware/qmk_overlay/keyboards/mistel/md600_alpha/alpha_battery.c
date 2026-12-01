/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_battery.h"
#include "hal.h"
#include "timer.h"
#include <stddef.h>

/* Stock L ADC init0x33E4, single input list0xEFD8=PA0, AF2 template0xEFE0.
 * Sample0x40010030; raw completion0x84; clear0x8C; start CR=0x82/TSR=1.
 * Poll the raw completion flag with a deadline instead of installing IRQ8.
 * See notes/BATTERY_IDLE_EVIDENCE.md. No external circuit was measured. */
#define ADC_REG(offset) (*(volatile uint32_t *)(UINT32_C(0x40010000) + (offset)))
static bool pending, valid;
static uint32_t started, last_sample, filtered;
static uint16_t raw_value, errors;
static uint8_t percent_value, consecutive_errors;

static void failed(void) {
    if (errors != UINT16_MAX) ++errors;
    if (consecutive_errors < 3) ++consecutive_errors;
    if (consecutive_errors >= 3) valid = false;
}

void alpha_battery_init(void) {
    pending = valid = false;
    filtered = 0;
    errors = raw_value = 0;
    consecutive_errors = percent_value = 0;
    last_sample = timer_read32() - 1000u;
    CKCU->APBCCR1 |= 1u << 24;
    CKCU->APBCFGR = (CKCU->APBCFGR & ~(7u << 16)) | (6u << 16);
    GPIOA->DIRCR &= ~1u;
    GPIOA->INER |= 1u;
    GPIOA->PUR &= ~1u;
    GPIOA->PDR &= ~1u;
    GPIOA->ODR &= ~1u;
    GPIOA->DRVR &= ~3u;
    volatile uint32_t *const af = (volatile uint32_t *)UINT32_C(0x40022020);
    *af = (*af & ~15u) | 2u;
    ADC_REG(0x00) = 0;
    ADC_REG(0x04) = 0;
    ADC_REG(0x20) = 0x10;
    ADC_REG(0x70) = 1;
    ADC_REG(0x80) = 0; /* no ADC interrupt; IRAW is independent of IER */
    ADC_REG(0x8C) = ADC_REG(0x84);
}

void alpha_battery_task(void) {
    uint32_t now = timer_read32();
    if (pending) {
        if (ADC_REG(0x84) & 4u) {
            raw_value = (uint16_t)(ADC_REG(0x30) & 0xFFFu);
            ADC_REG(0x8C) = ADC_REG(0x84);
            ADC_REG(0x00) = 0;
            pending = false;
            uint8_t estimate;
            if (alpha_battery_estimate(raw_value, &estimate)) {
                if (!valid) filtered = (uint32_t)raw_value << 4;
                else filtered = filtered - (filtered >> 4) + raw_value;
                (void)alpha_battery_estimate((uint16_t)(filtered >> 4), &percent_value);
                valid = true;
                consecutive_errors = 0;
            } else failed();
        } else if ((uint32_t)(now - started) >= 20u) {
            ADC_REG(0x00) = 0;
            pending = false;
            failed();
        }
        return;
    }
    if ((uint32_t)(now - last_sample) < 1000u) return;
    last_sample = started = now;
    ADC_REG(0x8C) = ADC_REG(0x84);
    ADC_REG(0x00) = 0x82;
    ADC_REG(0x74) = 1;
    pending = true;
}

bool alpha_battery_percent(uint8_t *percent) {
    if (!valid || percent == NULL) return false;
    *percent = percent_value;
    return true;
}
uint16_t alpha_battery_raw(void) { return raw_value; }
uint16_t alpha_battery_errors(void) { return errors; }
