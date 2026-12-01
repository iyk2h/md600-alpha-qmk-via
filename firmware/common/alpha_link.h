/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include <stdint.h>

// New protocol, only between the two experimental Alpha images. A stock
// right half does NOT speak this protocol. Bluetooth retains stock framing.
void alpha_link_init(void);
void alpha_link_task(const uint8_t local_rows[8]);
void alpha_link_remote(uint8_t remote_rows[8]);
