/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_battery.h"
#include <stddef.h>

bool alpha_battery_estimate(uint16_t raw, uint8_t *percent) {
    if (percent == NULL || raw < 0x600u || raw >= 0xFFFu) return false;
    /* Stock L:0x5FDA accumulates raw readings with an 8192-sample IIR.
     * L:0x5EEA converts that accumulator with shifts 15,19,21 and +34,
     * storing its low byte. On the normal discharge branch this is
     * approximately raw*(1/4-1/64-1/256)-478. Use a monotonic rounded
     * equivalent, saturate instead of wrapping, and reject invalid rails.
     * No guessed voltage divider, charging polarity or RGB load correction.
     * Cell calibration and charge/load compensation remain bench work. */
    int32_t value = ((int32_t)raw * 59 + 128) / 256 - 478;
    *percent = value < 0 ? 0 : value > 100 ? 100 : (uint8_t)value;
    return true;
}
