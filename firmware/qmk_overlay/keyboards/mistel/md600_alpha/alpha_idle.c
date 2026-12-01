/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_idle.h"
#include "alpha_rgb.h"
#include "timer.h"
#include "wait.h"
static alpha_idle_state_t state;
void alpha_idle_init(void) {
    state.last_activity = timer_read32();
    state.idle = false;
}
void alpha_idle_matrix(bool keys_down, bool changed) {
    bool previous = state.idle;
    alpha_idle_step(&state, timer_read32(), keys_down, changed);
    if (previous != state.idle) alpha_rgb_set_suspended(state.idle);
    /* ChibiOS sleeps the thread; its idle thread can WFI. Keep clocks and
     * UARTs running, scan at least every4ms and preserve the triggering key.
     * This is light idle, not a claim of the stock deep-sleep power budget. */
    if (state.idle) wait_ms(4);
}
bool alpha_idle_active(void) { return state.idle; }
