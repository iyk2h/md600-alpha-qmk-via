# MD600 Alpha stock clock evidence

## Finding

Both official Alpha halves configure the PLL from the **internal HSI** oscillator. They do not configure the PLL to use an 8 MHz external crystal. The observed feedback divider is 6 and output divider is 1, so the nominal PLL output is 48 MHz from the documented 8 MHz HSI.

The startup sequence first runs from HSI. A separate power-state routine enables and switches to the PLL when needed. This distinction matters when porting to QMK: a fixed 48 MHz configuration can use `HT32_PLL_USE_HSE FALSE`, `HT32_PLL_FBDIV 6`, `HT32_PLL_OTDIV 0`, and `HT32_CKCU_SW CKCU_GCCR_SW_PLL`. These settings describe the recovered source and ratio; they do not prove hardware operation of a newly built image.

## Exact instructions and register effects

All firmware addresses below use the application base `0x3200`.

| Effect | Left V1.02.06 | Right V1.02.00 |
|---|---|---|
| Startup calls clock initialization | `0xD080 -> 0x9BCC` | `0xA64C -> 0x7F74` |
| `GCFGR = 0x00000102` at CKCU `0x40088000` | `0x9BD8–0x9BDC` | `0x7F80–0x7F84` |
| `PLLCFGR = 0x03000000` at CKCU `+0x18` | `0x9BDE–0x9BE2` | `0x7F86–0x7F8A` |
| `GCCR |= 3`, initially selecting HSI | `0x9BE4–0x9BEA` | `0x7F8C–0x7F92` |
| Wait for clock source status low 3 bits to equal 3 | `0x9BEC–0x9BF4` | `0x7F94–0x7F9C` |
| Clock mode routine | `0x9B34` | `0x7EDC` |
| Mode 0 enables `GCCR` bit 9 (PLL) and waits for `GCSR` bit 1 | `0x9B56–0x9B60` | same sequence at `0x7EFE–0x7F08` |
| Mode 0 writes FMC wait field value 2 | `0x9B62–0x9B6A` | `0x7F0A–0x7F12` |
| Mode 0 clears GCCR low 3 bits, selects value 1 (PLL) | `0x9B6C–0x9B74` | `0x7F14–0x7F1C` |

`GCFGR` bit 8 (`PLLSRC`) is set, selecting HSI. `PLLCFGR[28:23]` is 6 and `[22:21]` is zero. The existing HT32F523xx ChibiOS implementation independently defines the same encodings: `hal_lld.c` sets `PLLSRC` when `HT32_PLL_USE_HSE` is false and writes the same two PLL fields. `hal_lld.h` defines HSI as 8 MHz. Holtek's official datasheet clock diagram also shows this internal 8 MHz source.

The stock code uses lower-clock states too. Mode 3 selects HSI and disables PLL; mode 7 selects a low-power source value. The matrix module does not reproduce the complete power-state machine.

## USB HSI trimming

The stock USB initialization enables HSI automatic trimming using USB frame pulses:

- Left `0xCB44` supplies `r0 = 0x20` and calls helper `0x3578` at `0xCB46`.
- Right `0xA44C` supplies the same value and calls helper `0x3464` at `0xA44E`.
- The helper performs `HSICR = (HSICR & ~0x30) | 0x23` at CKCU `0x40088040`. It preserves the factory coarse/fine trim fields.
- The low control bits mean USB frame reference (`REFCLKSEL = 1`), automatic mode (`TMSEL = 0`), ATC enabled, and trimming enabled.

The stock USB shutdown path instead calls left `0x3590` / right `0x347C`, which preserves the upper bits and sets the low byte to `0x11`, selecting manual trimming with the automatic controller disabled. A port that uses HSI-derived USB should account for the automatic trim behavior; changing only the PLL source is not a complete reproduction of stock USB clock handling. The proper integration point must respect USB peripheral initialization and suspend/resume behavior.

## Primary reference and saved evidence

- [Holtek HT32F52342/52 Datasheet V1.60](https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf), printed pages 16 and 21. Research input (not redistributed): 1,346,083 bytes, SHA-256 `a78c246f03abe8c62a07bcbe009ade6e093083db6853118ef755ccd65e417da9`.
- The table on printed page 16 of the linked Holtek datasheet specifies 8 KiB SRAM for HT32F52342 and 16 KiB for HT32F52352. Stock Alpha uses the latter SRAM boundary; the exact top marking remains unobserved.
- [Holtek HT32F52342/52 User Manual V1.40](https://www.holtek.com/webapi/187541/HT32F52342_52_UserManual_v140.pdf), HSICR description on printed page 111, was available in the search index. The direct file URL currently redirects to a missing-file page, so the retrieved register-description excerpt is indexed evidence, not a successfully downloaded manual. The register field meanings should be rechecked against a live manual before release.

## Scope

This is static code analysis, supported by vendor register descriptions. No crystal frequency was measured, no clock output was probed, and no USB timing was tested on hardware. The scan module intentionally contains no hardcoded microsecond delay or system-clock setup.

## QMK overlay clock review

The reviewed `firmware/make_overlay.py` now uses a three-bit source mask and waits for `(CKCU->CKST & 7) == 3` after selecting HSI, before disabling an inherited PLL configuration. It configures the PLL once through `hal_lld_init()` and waits for actual PLL clock selection in `boardInit()`. This avoids the earlier immediate PLL disable and duplicated PLL programming. The QMK startup calls `halInit()` before `chSysInit()`; `halInit()` invokes `hal_lld_init()` before PAL and `boardInit()`, so that order is consistent with the reviewed startup path. This was a source review, not execution on a clocked physical MCU.
