/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once

#include <stdint.h>

enum {
    ALPHA_MATRIX_COLUMNS = 8,
    ALPHA_MATRIX_LEFT_ROWS = 4,
    ALPHA_MATRIX_RIGHT_ROWS = 8,
    ALPHA_MATRIX_MAX_LOCAL_ROWS = 8,
    ALPHA_MATRIX_LOGICAL_ROWS = 12,
    ALPHA_MATRIX_RIGHT_ROW_OFFSET = 4,
};

typedef enum {
    ALPHA_SIDE_LEFT = 0,
    ALPHA_SIDE_RIGHT = 1,
} alpha_side_t;

/* Call after halInit()/PAL initialization has enabled GPIO and AFIO clocks.
 * The board must select the correct side before calling this function.
 * This module does not configure the system clock or change flash settings.
 * Uses actual AF0 for ordinary GPIO, actual AF1 for PB10..PB14; the stock
 * symbolic function value 1 is not the literal mux value for every pin.
 */
void alpha_matrix_init(alpha_side_t side);

/* Return 4 for the left half, 8 for the right half. */
uint8_t alpha_matrix_row_count(alpha_side_t side);

/* Returns the key positions identified in the MD600 Alpha layout.
 * Left row 3 bit 7 stores an unexplained 0x73 placeholder in stock firmware;
 * it has no identified physical key and is excluded from this mask.
 */
uint8_t alpha_matrix_populated_mask(alpha_side_t side, uint8_t row);

/* Read the raw local matrix. A set bit means the sense input was high.
 * Bits 0..7 correspond to PA1..PA8 (left) or PA0..PA7 (right).
 * All 8 output bytes are written; unused left row slots become zero.
 * Apply populated masks and debounce at the caller, before QMK key dispatch.
 *
 * If aux_pressed is non-NULL, the left extra drive row PD1 is sampled into
 * it using the same PA1..PA8 columns. It is outside the normal key matrix.
 * The right half writes zero to aux_pressed. Its bit-to-DIP assignment has
 * not been established. Passing NULL skips that auxiliary scan.
 *
 * The function changes only the configured matrix pins. It must not run
 * concurrently with another owner of these pins or GPIOA direction bits.
 * Stock RGB multiplexing reuses the PA sense lines as LED bank outputs;
 * an RGB driver must coordinate with this scan instead of changing them
 * from an independent interrupt.
 */
void alpha_matrix_read(alpha_side_t side,
                       uint8_t rows[ALPHA_MATRIX_MAX_LOCAL_ROWS],
                       uint8_t *aux_pressed);
