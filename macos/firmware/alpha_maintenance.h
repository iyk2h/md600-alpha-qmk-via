/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include <stdbool.h>
#include <stdint.h>

/* Call from housekeeping_task_kb(). Commands are read-only except an
 * explicitly keyed request to enter the original IAP bootloader. */
void alpha_maintenance_task(void);
bool alpha_maintenance_receive(uint8_t *data, uint8_t length);
