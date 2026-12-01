/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include "nvic.h"
#define HT32F52352_MCUCONF
// Recovered from both stock images: internal 8 MHz HSI, PLL x6.
#define HT32_CKCU_SW CKCU_GCCR_SW_PLL
#define HT32_PLL_USE_HSE FALSE
#define HT32_PLL_FBDIV 6
#define HT32_PLL_OTDIV 0
#define HT32_AHB_PRESCALER 1
#define HT32_USART_PRESCALER 1
#define HT32_USB_PRESCALER 1
#define HT32_ST_USE_HCLK TRUE
#define HT32_USB_USE_USB0 TRUE
#define HT32_USB_USB0_IRQ_PRIORITY 2
#define HT32_SERIAL_USE_USART0 TRUE
#define HT32_USART0_IRQ_PRIORITY 2
#ifdef ALPHA_BUILD_LEFT
#define HT32_SERIAL_USE_USART1 TRUE
#define HT32_USART1_IRQ_PRIORITY 2
#endif
