#!/usr/bin/env python3
"""Materialize the MD600 Alpha research port; no device access or flashing."""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parent
KB = ROOT / "qmk_overlay/keyboards/mistel/md600_alpha"
KB.mkdir(parents=True, exist_ok=True)

def put(path, data):
    p = KB / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data.strip() + "\n", encoding="utf-8")

put("rules.mk", r'''
# Experimental port. Density is not established from a legible chip marking.
# The HT32F52352-compatible register map / 16 KiB SRAM come from stock code.
# Left code ends before its reserved settings journal at0xDC00.
MCU = cortex-m0plus
ARMV = 6
USE_FPU = no
MCU_FAMILY = HT32
MCU_SERIES = HT32F523xx
MCU_LDSCRIPT = HT32_MD600_ALPHA
MCU_STARTUP = ht32f523xx
BOARD = MD600_ALPHA
BOOTLOADER = custom
CUSTOM_MATRIX = lite
DEBOUNCE_TYPE = sym_defer_g
EXTRALDFLAGS = -Wl,--defsym=__vectors_align__=512
OPT_DEFS += -DCRT0_VTOR_INIT=TRUE
SRC += alpha_matrix.c alpha_frame.c alpha_uart.c alpha_link.c matrix.c
SRC += alpha_rgb.c alpha_maintenance.c
RGB_MATRIX_ENABLE = yes
RGB_MATRIX_DRIVER = custom
RAW_ENABLE = yes
''')
put("left/rules.mk", '''
OPT_DEFS += -DALPHA_BUILD_LEFT
BLUETOOTH_ENABLE = yes
BLUETOOTH_DRIVER = custom
VIA_ENABLE = yes
EXTRALDFLAGS += -Wl,--defsym=__alpha_application_limit__=0xDC00
SRC += alpha_bt.c alpha_bluetooth.c alpha_power.c
SRC += alpha_battery.c alpha_battery_estimate.c alpha_idle.c alpha_idle_policy.c
SRC += alpha_eeprom.c alpha_eeprom_journal.c
''')
put("right/rules.mk", '''
OPT_DEFS += -DALPHA_BUILD_RIGHT
BLUETOOTH_ENABLE = no
EXTRALDFLAGS += -Wl,--defsym=__alpha_application_limit__=0x10000
# The right half must transmit its matrix even when USB is absent.
NO_USB_STARTUP_CHECK = yes
''')
put("config.h", r'''
/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#define MATRIX_ROWS 12
#define MATRIX_COLS 8
#define DEBOUNCE 5
#define IAP_MAGIC_LOCATION 0x20003FFC
#define IAP_MAGIC_VALUE 0x55AAFAF5
#define SERIAL_BUFFERS_SIZE 128
#define ALPHA_SPLIT_PERIOD_MS 2
#define ALPHA_SPLIT_TIMEOUT_MS 100
#define RGB_MATRIX_LED_COUNT 64
#define RGB_MATRIX_MAXIMUM_BRIGHTNESS 255
#define RGB_MATRIX_DEFAULT_VAL 96
#define RGB_MATRIX_DEFAULT_MODE RGB_MATRIX_SOLID_COLOR
#define RGB_MATRIX_LED_FLUSH_LIMIT 20
#define ENABLE_RGB_MATRIX_BREATHING
#define ENABLE_RGB_MATRIX_CYCLE_ALL
#define ENABLE_RGB_MATRIX_CYCLE_LEFT_RIGHT
#ifdef ALPHA_BUILD_LEFT
#define EEPROM_SIZE 2048
#define DYNAMIC_KEYMAP_LAYER_COUNT 4
#define DYNAMIC_KEYMAP_MACRO_COUNT 8
#define ALPHA_IDLE_TIMEOUT_MS 180000u
#endif
''')
put("halconf.h", '''
/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#define HAL_USE_SERIAL TRUE
#include_next <halconf.h>
''')
put("chconf.h", '''
/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
// The HT32 system-timer port supports periodic tick mode only.
#define CH_CFG_ST_FREQUENCY 1000
#define CH_CFG_ST_TIMEDELTA 0
#define CH_CFG_TIME_QUANTUM 20
#include_next <chconf.h>
''')
put("mcuconf.h", '''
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
''')
put("boards/MD600_ALPHA/board.h", '''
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
''')
put("boards/MD600_ALPHA/board.mk", '''
BOARDSRC = $(BOARD_PATH)/boards/MD600_ALPHA/board.c
BOARDINC = $(BOARD_PATH)/boards/MD600_ALPHA
ALLCSRC += $(BOARDSRC)
ALLINC += $(BOARDINC)
''')
put("boards/MD600_ALPHA/board.c", '''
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
''')

# The reviewed linker source is included so overlay regeneration does not
# depend on a sibling QMK checkout. Its upstream license remains in the file.
put("ld/HT32_MD600_ALPHA.ld", (ROOT / "linker/HT32_MD600_ALPHA.ld").read_text())

evidence = json.loads((ROOT.parent / "matrix/matrix_evidence.json").read_text())
entries = [e for half in evidence["halves"].values() for e in half["entries"] if e["physical_key_identified"]]
# Electrical layout: exact matrix identifiers, deliberately no invented case geometry.
layout = [{"label": e["label"], "matrix": [e["logical_row"], e["column"]],
           "x": e["column"], "y": e["logical_row"]} for e in entries]
info = {
    "manufacturer": "Mistel (unofficial research port)",
    "maintainer": "yangbooom",
    "url": "https://github.com/yangbooom/md600-alpha-qmk-via",
    "build": {"lto": True},
    "bootmagic": {"matrix": [3, 0]},
    "features": {"bootmagic": True, "extrakey": True, "mousekey": False, "nkro": False},
    "usb": {"device_version": "0.2.0", "vid": "0x4D41"},
    "layouts": {"LAYOUT_electrical": {"layout": layout}}
}
put("info.json", json.dumps(info, indent=2, ensure_ascii=False))
(KB / "keyboard.json").unlink(missing_ok=True)
put("right/keyboard.json", json.dumps({"keyboard_name": "MD600 Alpha RGB right experimental", "usb":{"pid":"0xA601"}, "eeprom":{"driver":"transient"}}, indent=2))
put("left/keyboard.json", json.dumps({"keyboard_name": "MD600 Alpha RGB left experimental", "usb":{"pid":"0xA600"}, "eeprom":{"driver":"custom"}}, indent=2))

for p in (ROOT / "common").glob("*.[ch]"):
    shutil.copyfile(p, KB / p.name)
keymap = KB / "keymaps/default/keymap.c"
keymap.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(ROOT / "keymap.c", keymap)
print(KB)
