/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include <stdbool.h>
#include <stdint.h>

/* ADC-derived estimate; not a calibrated fuel gauge or a voltage reading. */
bool alpha_battery_estimate(uint16_t raw, uint8_t *percent);
void alpha_battery_init(void);
void alpha_battery_task(void);
bool alpha_battery_percent(uint8_t *percent);
uint16_t alpha_battery_raw(void);
uint16_t alpha_battery_errors(void);
