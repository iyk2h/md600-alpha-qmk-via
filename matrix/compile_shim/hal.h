/* Minimal declaration shim for the bounded matrix translation-unit check.
 * This does not replace the real ChibiOS HAL in firmware builds.
 */
#pragma once
#include <stdint.h>
typedef struct {
    volatile uint32_t DIRCR, INER, PUR, PDR, ODR, DRVR;
    volatile uint32_t LOCKR, DINR, DOUTR, SRR, RR;
} GPIO_TypeDef;
typedef GPIO_TypeDef *ioportid_t;
#define GPIOA ((GPIO_TypeDef *)0x400B0000U)
#define GPIOB ((GPIO_TypeDef *)0x400B2000U)
#define GPIOD ((GPIO_TypeDef *)0x400B6000U)
#define PAL_MODE_INPUT (1U << 1)
#define PAL_MODE_OUTPUT_PUSHPULL (1U << 0)
#define PAL_MODE_HT32_AF(n) ((1U << 15) | ((n) << 8))
void palSetPadMode(ioportid_t port, uint32_t pad, uint16_t mode);
