/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include "hal.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

void alpha_uart_split_init(void);
void alpha_uart_bt_init(void);
size_t alpha_uart_write(SerialDriver *driver, const uint8_t *bytes, size_t length);
bool alpha_uart_read(SerialDriver *driver, uint8_t *byte);
