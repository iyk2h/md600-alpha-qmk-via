/* SPDX-License-Identifier: Apache-2.0 */
#pragma once
#define BOARD_NAME "MD600 Alpha RGB experimental"
#define HT32F52352
#define HT32_LSECLK 32768
#define HT32_HSECLK 0
#ifdef ALPHA_BUILD_LEFT
#define FLASH_SIZE (0xDC00 - 0x3200)
#else
#define FLASH_SIZE (0x10000 - 0x3200)
#endif
#if !defined(_FROM_ASM_)
void boardInit(void);
#endif
