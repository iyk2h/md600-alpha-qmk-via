/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quantum.h"
#include "alpha_matrix.h"
#include "alpha_link.h"
#include "alpha_rgb.h"
#ifdef ALPHA_BUILD_LEFT
#include "alpha_idle.h"
#endif
#include <string.h>

#ifdef ALPHA_BUILD_LEFT
#define LOCAL_SIDE ALPHA_SIDE_LEFT
#define LOCAL_OFFSET 0
#else
#define LOCAL_SIDE ALPHA_SIDE_RIGHT
#define LOCAL_OFFSET 4
#endif

void matrix_init_custom(void) {
    alpha_matrix_init(LOCAL_SIDE);
    alpha_link_init();
#ifdef ALPHA_BUILD_LEFT
    alpha_idle_init();
#endif
}

bool matrix_scan_custom(matrix_row_t current_matrix[]) {
    uint8_t local[8], remote_rows[8];
    matrix_row_t next[MATRIX_ROWS] = {0};
    alpha_rgb_before_scan();
    alpha_matrix_read(LOCAL_SIDE, local, NULL);
    alpha_rgb_after_scan();
    for (uint8_t row = 0; row < alpha_matrix_row_count(LOCAL_SIDE); ++row) {
        local[row] &= alpha_matrix_populated_mask(LOCAL_SIDE, row);
        next[LOCAL_OFFSET + row] = local[row];
    }
    alpha_link_task(local);
#ifdef ALPHA_BUILD_LEFT
    alpha_link_remote(remote_rows);
    for (uint8_t row = 0; row < 8; ++row) {
        next[4 + row] = remote_rows[row];
    }
#else
    (void)remote_rows;
#endif
    bool changed = memcmp(next, current_matrix, sizeof(next)) != 0;
    if (changed) memcpy(current_matrix, next, sizeof(next));
#ifdef ALPHA_BUILD_LEFT
    bool keys_down = false;
    for (uint8_t row = 0; row < MATRIX_ROWS; ++row) keys_down |= next[row] != 0;
    alpha_idle_matrix(keys_down, changed);
#endif
    // Common QMK matrix code applies a 5 ms debounce after this scan.
    return changed;
}
