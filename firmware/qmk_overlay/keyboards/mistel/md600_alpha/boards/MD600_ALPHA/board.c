/* SPDX-License-Identifier: Apache-2.0 */
#include "hal.h"
#ifdef ALPHA_BUILD_LEFT
#include "alpha_power.h"
#endif

// Configure only recovered signals after HAL startup. Other pins start as
// inputs with no pulls. Exact power-control roles remain a bench-test item.
const PALConfig pal_default_config = {0};

void __early_init(void) {
    // Leave any previous PLL selection before changing its parameters.
    CKCU->GCCR |= CKCU_GCCR_HSIEN;
    while ((CKCU->GCSR & CKCU_GCSR_HSIRDY) == 0) {}
    CKCU->GCCR = (CKCU->GCCR & ~7u) | CKCU_GCCR_SW_HSI;
    while ((CKCU->CKST & 7u) != CKCU_GCCR_SW_HSI) {}
    CKCU->GCCR &= ~CKCU_GCCR_PLLEN;
    // hal_lld_init() calls ht32_clock_init() once during halInit(). Do not
    // program the PLL twice, or reprogram it after it has become active.
}

void boardInit(void) {
    // Wait for the actual clock selection status, not only request bits.
    while ((CKCU->CKST & 7u) != CKCU_GCCR_SW_PLL) {}
    // Stock USB init: use SOF as the reference for automatic HSI trimming.
    CKCU->HSICR = (CKCU->HSICR & ~0x30u) | 0x23u;
    // Keep RGB blanked until its foreground driver owns the sense banks.
#ifdef ALPHA_BUILD_LEFT
    alpha_stock_aux_init();
    GPIOB->SRR = 1u << 4;
    palSetPadMode(GPIOB, 4, PAL_MODE_OUTPUT_PUSHPULL | PAL_MODE_HT32_AF(0));
#else
    GPIOC->SRR = 1u << 11;
    palSetPadMode(GPIOC, 11, PAL_MODE_OUTPUT_PUSHPULL | PAL_MODE_HT32_AF(0));
#endif
}
