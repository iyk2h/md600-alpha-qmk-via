/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_idle.h"
#ifndef ALPHA_IDLE_TIMEOUT_MS
#define ALPHA_IDLE_TIMEOUT_MS 180000u
#endif
bool alpha_idle_step(alpha_idle_state_t *state, uint32_t now, bool keys_down, bool changed) {
    if (keys_down || changed) state->last_activity = now;
    state->idle = (uint32_t)(now - state->last_activity) >= ALPHA_IDLE_TIMEOUT_MS;
    return state->idle;
}
