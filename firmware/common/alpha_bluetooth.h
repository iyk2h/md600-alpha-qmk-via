/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#ifdef ALPHA_BUILD_LEFT
bool alpha_bluetooth_request(uint8_t command);
#else
static inline bool alpha_bluetooth_request(uint8_t command) {
    (void)command;
    return false;
}
#endif
