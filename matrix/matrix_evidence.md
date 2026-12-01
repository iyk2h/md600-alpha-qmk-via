# MD600 Alpha RGB matrix: evidence from the official firmware

## Scope and confidence

These pin mappings were recovered from the actual MD600 Alpha left and right update payloads, not from the original wired MD600. The GPIO drive table, separate pin-configuration table, scan routine, and key dispatch agree. No keyboard was flashed or probed. Absolute addresses use the inferred application load base `0x3200`.

The register layout and initial stack pointer match the Holtek HT32F5xxxx Cortex-M0+ family with a 16 KiB SRAM boundary. Holtek's HT32F52342/52 datasheet Table 1 specifies 8 KiB SRAM for HT32F52342 and 16 KiB for HT32F52352. The stock stack at `0x20003FE0` and actual access to SRAM above `0x20002000` therefore rule out a standard HT32F52342 and support HT32F52352 or an OEM-marked compatible variant. The exact chip marking and silicon ID were not read. Both images fit below `0x10000`; image size alone does not prove 128 KiB flash.

## Matrix pins

| Half | Drive pins in firmware order | Sense pins | Key rows | Auxiliary row |
|---|---|---|---:|---|
| Left | PB14, PB7, PB2, PD2 | PA1–PA8 | 4 | PD1, scanned separately |
| Right | PB10, PB11, PD0, PA10, PA11, PA8, PD1, PD2 | PA0–PA7 | 8 | None in this scan |

The left PD1 result is a separate fifth byte, outside the 32 left key positions. Its exact bit-to-DIP assignment is not established here. It must not be added as eight normal QMK keys.

### Actual pin multiplexer values

The stock symbolic GPIO function value `1` is **not** a literal AF1 on every pin. The helper at left `0x9890` changes it to AF0 except for PA12/PA13 and PB10–PB14. ChibiOS PAL writes a literal AF field and does not perform this translation. Accordingly, all matrix sense pins use AF0; left PB14 and right PB10/PB11 use AF1; all other matrix drive pins, including left auxiliary PD1, use AF0. These values were independently checked by emulating the stock full matrix initializer and inspecting its AFIO writes.

The stock initialization also uses two bits per pin in `DRVR` (left `0x37B6–0x37D8`). The supplied matrix driver sets those fields directly, preserving other pins. It does not use the older PAL implementation's one-bit drive-current mask. Initialization leaves sense pins as inputs until all drive pins are low, then enables the low-output discharge phase.

## Physical key mapping

Rows below are electrical scan rows. They are not horizontal keycap rows. Global logical rows 0–3 are left; rows 4–11 are right. Stock vendor codes are retained in the JSON. The key count is 30 left plus 34 right.

### Left

| Local row | Drive | PA1 | PA2 | PA3 | PA4 | PA5 | PA6 | PA7 | PA8 |
|---:|---|---|---|---|---|---|---|---|---|
| 0 | PB14 | 6 | T | A | S | X | Z | Left Space | — |
| 1 | PB7 | 4 | 5 | Tab | Caps Lock | V | C | Left GUI | Left Alt |
| 2 | PB2 | 2 | 3 | W | Q | G | B | Fn | Left Ctrl |
| 3 | PD2 | Esc | 1 | R | E | D | F | Left Shift | — |

### Right

| Local row | Drive | PA0 | PA1 | PA2 | PA3 | PA4 | PA5 | PA6 | PA7 |
|---:|---|---|---|---|---|---|---|---|---|
| 0 | PB10 | 8 | 7 | K | J | — | — | — | — |
| 1 | PB11 | 0 | 9 | Semicolon | L | — | — | — | — |
| 2 | PD0 | Equal | Minus | Enter | Quote | — | — | — | — |
| 3 | PA10 | Backslash | Backspace | Slash | Right Shift | — | — | — | — |
| 4 | PA11 | Left bracket | Right bracket | Comma | Period | — | — | — | — |
| 5 | PA8 | O | P | N | M | — | — | — | — |
| 6 | PD1 | U | I | Space | B | Right Ctrl | — | — | — |
| 7 | PD2 | H | Y | Right GUI / Pn | Right Alt | Fn | — | — | — |

Left row 0 / PA7 stores vendor code `0x72`; the translation at `0x5DCC` replaces it with HID Space `0x2C`. Left row 3 / PA8 stores `0x73`, but no corresponding physical key appears in the Alpha layout. Keep that position disabled unless a board revision demonstrates otherwise. The master uses context-specific codes at three right positions: B (`0x71`), Pn (`0xD9`), and Fn (`0x70`); the right local map stores B (`0x05`), right GUI (`0xE7`), and Fn (`0xD8`).

## Electrical scan sequence

1. Keep unselected drive pins low. Keep the sense output latch low, with the sense pins acting as push-pull outputs between samples.
2. Clear the sense bits in GPIOA `DIRCR`, changing them to inputs.
3. Write the selected drive mask to the appropriate GPIO `SRR`, driving that pin high.
4. Execute the settling instructions and read GPIOA `DINR`.
5. Write the selected drive mask to `RR`, driving it low.
6. Set the sense bits in `DIRCR`, returning them to output low.

The stock code has three explicit NOP instructions before the input read. The left path also contains a function call and literal load, so this is not a measured fixed delay. No 1 µs timing or CPU clock is asserted. Sense inputs have neither internal pull-ups nor internal pull-downs enabled. The repeated low-output phase discharges the sense lines. A conventional pull-up, active-low QMK matrix scanner does not reproduce this sequence.

The stock RGB interrupt also uses these PA lines to select LED banks between keyboard scans. The supplied module requires exclusive ownership of the matrix pins; an RGB implementation must coordinate the two uses. It must not run an independent LED interrupt that changes the same PA lines during a scan.

A high sense bit means a pressed key. The stock code inverts the sample, debounces eight consecutive samples, and dispatches a cleared stable bit as pressed. The supplied `alpha_matrix.c` returns the normal QMK sense, where a set bit means pressed, and leaves debouncing to the caller. Physical diode polarity has not been measured.

## Evidence locations

| Item | Left absolute address | Right absolute address |
|---|---:|---:|
| Main scan | `0x509C` | `0x4A28` |
| Drive register and mask table | `0xE0A8` (5 entries) | `0xAA6C` (8 entries) |
| Independent port/pin list | `0xE09C` | `0xAA5C` |
| GPIO configuration bytes | `0xE07C` | `0xAA40` |
| Matrix GPIO initialization | `0xA688` | `0x8700` |
| Debounce | `0xA60C` | `0x869C` |
| Changed-bit dispatch | `0xA51C` | `0x861C` |
| Key event / map lookup | `0x52FC` | `0x4CE8` |
| Default keymap | `0xE602` (96 bytes, both halves) | `0xB0B2` (64 bytes) |

GPIO A/B/C/D bases are `0x400B0000`, `0x400B2000`, `0x400B4000`, `0x400B6000`. Relevant offsets are `DIRCR +0x00`, `INER +0x04`, `PUR +0x08`, `PDR +0x0C`, `DINR +0x1C`, `SRR +0x24`, `RR +0x28`. The left generic configuration routine at `0x36C8` calls the pull helper at `0x98D8`; configuration byte `0x04` clears both pull-enable bits.

## Source integrity

| Payload | Bytes | SHA-256 |
|---|---:|---|
| `alpha_MD600_Alpha_L_V1.02.06.payload.dat` | 48712 | `8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213` |
| `alpha_MD600_Alpha_R_V1.02.00.payload.dat` | 35980 | `949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717` |

Run `python matrix/extract_matrix.py` from the project root to validate these hashes and extract the tables again. The script independently cross-checks each drive register/mask against the separate port/pin list and checks the three known differences between the two right-key maps.

## Bounded code checks

`check_stock_scan.py` executes the original ARM scan functions in Unicorn with three synthetic input patterns per half and eight passes per pattern. It checks drive order, sense extraction, the complete input/high/sample/low/discharge sequence, unrelated GPIOA direction bits, and debounce transition timing. Results are in `stock_scan_validation.json`.

`check_stock_init.py` executes both original full matrix initializers. It checks all 29 actual AF fields, low output latches, input-buffer enables, disabled pulls, and unrelated AF fields. Results are in `stock_init_validation.json`.

`check_driver.py` compiles the production `alpha_matrix.c` for Cortex-M0+ with Arm GNU 14.3 and executes its initialization and scanning in Unicorn. A declaration-only HAL shim provides the register types; the GPIO code is the actual module. Nonzero sentinel fields verify that unrelated GPIO, AF, and drive-current fields are preserved. Both halves' raw bitmaps and signal sequences are checked. Results are in `driver_validation.json`. Its generated ELF/binary is an emulator fixture without firmware startup vectors, not a keyboard firmware image.

These checks exercise real original or compiled instructions with synthetic peripheral behavior. They do not establish real electrical operation, diode direction, input settling time, USB/Bluetooth behavior, or safe flashing.

## External references

- [Holtek application note AN0473](https://www.holtek.com/webapi/116745/an0473en110.pdf): HT32 GPIO register-address reference.
- [Holtek HT32-IDE quick-start guide](https://www.holtek.com/webapi/106680/32-Bit_MCU_Development_Tool_HT32-IDE_Quick_Start_Guide_v110--20250403.pdf): GPIO port base-address table.
- [Holtek copyrighted CMSIS header in RT-Thread](https://github.com/RT-Thread/rt-thread/blob/332ac026959dab0c489ab7d8ac305f78f5559398/bsp/ht32/libraries/HT32_STD_5xxxx_FWLib/library/Device/Holtek/HT32F5xxxx/Include/ht32f5xxxx_01.h): device-family register and interrupt declarations; shared by several parts.
- [Holtek HT32F52342/52 datasheet V1.60](https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf), Table 1, printed page 16: HT32F52342 has 8 KiB SRAM and HT32F52352 has 16 KiB SRAM.
- [MD600 Alpha physical key-layout transcription](https://github.com/h3ct0rjs/mistel-lights/blob/58c6908eb71bbe01cc2e17e7f449e27a06f035db/Sources/BaroccoCore/MD600Alpha.swift): corroborates the 30/34 keycap count and duplicate B/Space keys; electrical mappings above come from firmware.
- [Firsthand Alpha repair photographs](https://allcomputer.tistory.com/125): right board markings CYKB546_6_V02 / MIT-501BNS-RIGHT. MCU marking is not legible in the retrieved photo.

## Remaining limits

The exact MCU marking and flash density, board-to-package pin numbers, physical diode direction, auxiliary/DIP bit assignment, and real electrical timing remain unverified. The scan module covers matrix GPIO only. It does not establish Bluetooth, split transport, RGB, power management, or flash safety. These require their own verified implementation and hardware validation.
