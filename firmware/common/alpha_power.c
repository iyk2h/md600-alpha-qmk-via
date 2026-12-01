/* MD600 Alpha RGB left auxiliary GPIO setup.
 *
 * Source: official L V1.02.06 image, load base 0x3200.
 * Pin records: PB11 0xE058, PB13 0xE05F, PA11 0xE066,
 * PA15 0xE06D, PC1 0xE074. GPIO interpreter: 0x3664/0x36C8.
 * Per-pin GPIO function translation: 0x9890 (not uniformly AF1).
 * Exact stock GPIO interpreter execution was logged in
 * notes/gpio_table_emulation.json; this was emulation, not a hardware test.
 *
 * These names deliberately do not claim that a pin is Nordic power/reset.
 * There is no verified schematic or continuity measurement for that claim.
 */

#include "alpha_power.h"
#include "hal.h"

static uint32_t stock_gpio_af(ioportid_t port, unsigned pad) {
    if ((port == GPIOA && (pad == 12u || pad == 13u)) ||
        (port == GPIOB && pad >= 10u && pad <= 14u)) {
        return 1u;
    }
    return 0u;
}

static void stock_gpio_mode(ioportid_t port, unsigned pad, iomode_t mode) {
    const uint32_t drive_before = port->DRVR;
    palSetPadMode(port, pad, mode | PAL_MODE_HT32_AF(stock_gpio_af(port, pad)));
    /* The stock records select drive strength 0. DRVR is two bits per pad. */
    // The older PAL implementation uses a one-bit mask; restore other fields.
    port->DRVR = drive_before & ~(3u << (2u * pad));
}

void alpha_stock_aux_init(void) {
    /* E058: active and startup level is HIGH, not LOW. */
    GPIOB->SRR = 1u << 11;
    stock_gpio_mode(GPIOB, 11u, PAL_MODE_OUTPUT_PUSHPULL);

    /* E05F/E066: input enabled, internal pull-up, no pull-down. */
    stock_gpio_mode(GPIOB, 13u, PAL_MODE_INPUT_PULLUP);
    stock_gpio_mode(GPIOA, 11u, PAL_MODE_INPUT_PULLUP);

    /* E06D establishes an open-drain low latch with input and pull-up.
     * 0x628A/0x62A6 later release PA15 by clearing DIRCR bit15 only.
     * Start in that observed released run-state; do not hold an unverified
     * request/reset input LOW for an invented duration.
     */
    GPIOA->DIRCR &= ~(1u << 15);
    GPIOA->RR = 1u << 15;
    stock_gpio_mode(GPIOA, 15u, PAL_MODE_INPUT_PULLUP | PAL_HT32_MODE_OD);

    /* E074: active and startup level is HIGH. */
    GPIOC->SRR = 1u << 1;
    stock_gpio_mode(GPIOC, 1u, PAL_MODE_OUTPUT_PUSHPULL);
}

void alpha_stock_aux_request_set(bool asserted) {
    if (asserted) {
        GPIOA->DIRCR |= 1u << 15;
    } else {
        GPIOA->DIRCR &= ~(1u << 15);
    }
}

bool alpha_stock_aux_request_is_low(void) {
    return (GPIOA->DINR & (1u << 15)) == 0u;
}
