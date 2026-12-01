/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef struct { uint32_t last_activity; bool idle; } alpha_idle_state_t;
bool alpha_idle_step(alpha_idle_state_t *state, uint32_t now, bool keys_down, bool changed);
void alpha_idle_init(void);
void alpha_idle_matrix(bool keys_down, bool changed);
bool alpha_idle_active(void);
