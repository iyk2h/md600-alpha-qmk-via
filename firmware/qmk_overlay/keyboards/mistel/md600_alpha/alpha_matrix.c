/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * MD600 Alpha RGB matrix GPIO driver.
 *
 * Evidence: official L V1.02.06 scan 0x509C, table 0xE0A8; official
 * R V1.02.00 scan 0x4A28, table 0xAA6C. Addresses use load base 0x3200.
 * The independent port/pin tables at L:0xE09C and R:0xAA5C agree.
 * See matrix/matrix_evidence.md and matrix/extract_matrix.py.
 *
 * This is an implementation derived from static evidence. It has not
 * been electrically validated on a keyboard. It deliberately does not
 * supply a guessed chip density, system clock, or microsecond delay.
 */

#include "alpha_matrix.h"

#include <stddef.h>
#include "hal.h"

_Static_assert(offsetof(GPIO_TypeDef, DIRCR) == 0x00, "Unexpected GPIO direction register");
_Static_assert(offsetof(GPIO_TypeDef, DINR) == 0x1C, "Unexpected GPIO input register");
_Static_assert(offsetof(GPIO_TypeDef, SRR) == 0x24, "Unexpected GPIO set register");
_Static_assert(offsetof(GPIO_TypeDef, RR) == 0x28, "Unexpected GPIO reset register");

typedef struct {
    ioportid_t port;
    uint8_t pad;
    uint8_t af;
} alpha_drive_pin_t;

/* Stock's requested GPIO function 1 is translated by L:0x9890 to actual
 * AF0 except PA12/PA13 and PB10..PB14, which retain AF1. PAL writes the
 * literal AF number, so record the final hardware value per pin here.
 */
static const alpha_drive_pin_t left_drive[ALPHA_MATRIX_LEFT_ROWS] = {
    {GPIOB, 14, 1}, {GPIOB, 7, 0}, {GPIOB, 2, 0}, {GPIOD, 2, 0},
};

static const alpha_drive_pin_t left_aux = {GPIOD, 1, 0};

static const alpha_drive_pin_t right_drive[ALPHA_MATRIX_RIGHT_ROWS] = {
    {GPIOB, 10, 1}, {GPIOB, 11, 1}, {GPIOD, 0, 0}, {GPIOA, 10, 0},
    {GPIOA, 11, 0}, {GPIOA, 8, 0}, {GPIOD, 1, 0}, {GPIOD, 2, 0},
};

static const uint8_t left_populated[ALPHA_MATRIX_LEFT_ROWS] = {
    0x7F, 0xFF, 0xFF, 0x7F,
};

static const uint8_t right_populated[ALPHA_MATRIX_RIGHT_ROWS] = {
    0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x1F, 0x1F,
};

static const alpha_drive_pin_t *drive_pins(alpha_side_t side) {
    return side == ALPHA_SIDE_LEFT ? left_drive : right_drive;
}

static uint32_t pin_mask(const alpha_drive_pin_t *pin) {
    return UINT32_C(1) << pin->pad;
}

static void set_actual_af(ioportid_t port, uint8_t pad, uint8_t af) {
    /* L:0x9890/R:0x7C24 writes a 4-bit AF field per pad. Preserve every
     * other pad's field. The AFIO register bank begins at 0x40022020.
     */
    const uintptr_t port_index = ((uintptr_t)port - UINT32_C(0x400B0000)) >> 13;
    volatile uint32_t *const reg = (volatile uint32_t *)(
        UINT32_C(0x40022020) + port_index * 8U + (pad / 8U) * 4U);
    const uint8_t shift = (pad % 8U) * 4U;
    *reg = (*reg & ~(UINT32_C(0xF) << shift)) | ((uint32_t)af << shift);
}

static uint8_t sense_shift(alpha_side_t side) {
    return side == ALPHA_SIDE_LEFT ? 1U : 0U;
}

uint8_t alpha_matrix_row_count(alpha_side_t side) {
    return side == ALPHA_SIDE_LEFT ? ALPHA_MATRIX_LEFT_ROWS : ALPHA_MATRIX_RIGHT_ROWS;
}

uint8_t alpha_matrix_populated_mask(alpha_side_t side, uint8_t row) {
    if (row >= alpha_matrix_row_count(side)) {
        return 0;
    }
    return side == ALPHA_SIDE_LEFT ? left_populated[row] : right_populated[row];
}

static void init_drive(const alpha_drive_pin_t *pin) {
    const uint32_t mask = pin_mask(pin);
    /* Preload the low latch before enabling the push-pull output. */
    pin->port->RR = mask;
    pin->port->ODR &= ~mask;
    pin->port->PUR &= ~mask;
    pin->port->PDR &= ~mask;
    pin->port->INER &= ~mask;
    /* The stock configuration loop at L:0x37B6 uses two DRVR bits per
     * pad. Do not use a one-bit PAL mask, which could change another pad.
     */
    pin->port->DRVR &= ~(UINT32_C(3) << (pin->pad * 2U));
    pin->port->DIRCR |= mask;
    set_actual_af(pin->port, pin->pad, pin->af);
}

void alpha_matrix_init(alpha_side_t side) {
    const uint8_t shift = sense_shift(side);
    const uint32_t senses = UINT32_C(0xFF) << shift;
    const alpha_drive_pin_t *pins = drive_pins(side);

    /* Stock leaves the input buffer enabled while sense pins discharge
     * as outputs. Both pull-enable bits remain clear. Sense pins use AF0.
     * Configure only this side's sense mask, preserving all other pads.
     */
    GPIOA->DIRCR &= ~senses;
    GPIOA->INER |= senses;
    GPIOA->PUR &= ~senses;
    GPIOA->PDR &= ~senses;
    GPIOA->ODR &= ~senses;
    for (uint8_t column = 0; column < ALPHA_MATRIX_COLUMNS; ++column) {
        set_actual_af(GPIOA, column + shift, 0);
    }

    for (uint8_t row = 0; row < alpha_matrix_row_count(side); ++row) {
        init_drive(&pins[row]);
    }
    if (side == ALPHA_SIDE_LEFT) {
        init_drive(&left_aux);
    }
    /* Match stock initialization order: first drive all rows low, then
     * make the sense pins low outputs. This also avoids a low sense
     * output opposing any drive pin left high by earlier firmware.
     */
    GPIOA->RR = senses;
    GPIOA->DIRCR |= senses;
}

static uint8_t read_row(const alpha_drive_pin_t *pin,
                        uint32_t senses, uint8_t shift) {
    GPIOA->DIRCR &= ~senses;
    pin->port->SRR = pin_mask(pin);

    /* Three explicit NOPs occur in both original sample paths. This
     * preserves their minimum explicit settling sequence; C overhead,
     * bus timing, and clock determine the actual high-pulse duration.
     */
    __asm__ volatile("nop\nnop\nnop" ::: "memory");
    const uint32_t sample = GPIOA->DINR;

    pin->port->RR = pin_mask(pin);
    GPIOA->DIRCR |= senses;
    return (uint8_t)(sample >> shift);
}

void alpha_matrix_read(alpha_side_t side,
                       uint8_t rows[ALPHA_MATRIX_MAX_LOCAL_ROWS],
                       uint8_t *aux_pressed) {
    const uint8_t shift = sense_shift(side);
    const uint32_t senses = UINT32_C(0xFF) << shift;
    const uint8_t count = alpha_matrix_row_count(side);
    const alpha_drive_pin_t *pins = drive_pins(side);

    for (uint8_t row = 0; row < count; ++row) {
        rows[row] = read_row(&pins[row], senses, shift);
    }
    for (uint8_t row = count; row < ALPHA_MATRIX_MAX_LOCAL_ROWS; ++row) {
        rows[row] = 0;
    }
    if (aux_pressed != NULL) {
        *aux_pressed = side == ALPHA_SIDE_LEFT
            ? read_row(&left_aux, senses, shift)
            : 0;
    }
}
