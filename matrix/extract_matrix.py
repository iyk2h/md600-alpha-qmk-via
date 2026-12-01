#!/usr/bin/env python3
"""Reproduce the MD600 Alpha matrix data extracted from the official payloads.

This script only reads files. It does not contact or program a keyboard.
Addresses below are absolute application addresses, using load base 0x3200.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

BASE = 0x3200
ROOT = Path(__file__).resolve().parents[1]
SPEC = {
    "left": {
        "file": "alpha_MD600_Alpha_L_V1.02.06.payload.dat",
        "sha256": "8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213",
        "size": 48712,
        "drive_table": 0xE0A8,
        "drive_count": 5,
        "pin_table": 0xE09C,
        "config_table": 0xE07C,
        "config_count": 3,
        "keymap": 0xE602,
        "keymap_size": 96,
        "active_key_rows": 4,
        "sense_shift": 1,
        "expected_rows": ["PB14", "PB7", "PB2", "PD2", "PD1"],
        "drive_actual_af": [1, 0, 0, 0, 0],
        "scan_function": 0x509C,
        "sample_function": 0xA670,
        "init_function": 0xA688,
        "debounce_function": 0xA60C,
        "dispatch_function": 0xA51C,
        "key_event_function": 0x52FC,
        "populated_masks": [0x7F, 0xFF, 0xFF, 0x7F],
    },
    "right": {
        "file": "alpha_MD600_Alpha_R_V1.02.00.payload.dat",
        "sha256": "949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717",
        "size": 35980,
        "drive_table": 0xAA6C,
        "drive_count": 8,
        "pin_table": 0xAA5C,
        "config_table": 0xAA40,
        "config_count": 2,
        "keymap": 0xB0B2,
        "keymap_size": 64,
        "active_key_rows": 8,
        "sense_shift": 0,
        "expected_rows": ["PB10", "PB11", "PD0", "PA10", "PA11", "PA8", "PD1", "PD2"],
        "drive_actual_af": [1, 1, 0, 0, 0, 0, 0, 0],
        "scan_function": 0x4A28,
        "sample_function": 0x4A56,
        "init_function": 0x8700,
        "debounce_function": 0x869C,
        "dispatch_function": 0x861C,
        "key_event_function": 0x4CE8,
        "populated_masks": [0x0F] * 6 + [0x1F] * 2,
    },
}

HID = {
    **{i + 4: chr(ord("A") + i) for i in range(26)},
    **{i + 0x1E: str((i + 1) % 10) for i in range(10)},
    0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab",
    0x2C: "Space", 0x2D: "Minus", 0x2E: "Equal", 0x2F: "Left bracket",
    0x30: "Right bracket", 0x31: "Backslash", 0x33: "Semicolon",
    0x34: "Quote", 0x36: "Comma", 0x37: "Period", 0x38: "Slash",
    0x39: "Caps Lock", 0xE0: "Left Ctrl", 0xE1: "Left Shift",
    0xE2: "Left Alt", 0xE3: "Left GUI", 0xE4: "Right Ctrl",
    0xE5: "Right Shift", 0xE6: "Right Alt", 0xE7: "Right GUI / Pn",
    0xD8: "Fn", 0xD9: "Pn", 0: "Unused",
}


def read_at(blob: bytes, address: int, length: int) -> bytes:
    start = address - BASE
    assert 0 <= start <= len(blob) - length, (address, length, len(blob))
    return blob[start:start + length]


def gpio_pin(set_register: int, bit_mask: int) -> tuple[str, int, int]:
    port_offset = set_register - 0x400B0024
    assert port_offset >= 0 and port_offset % 0x2000 == 0
    port = port_offset // 0x2000
    assert 0 <= port < 4
    assert bit_mask > 0 and bit_mask & (bit_mask - 1) == 0
    pin = bit_mask.bit_length() - 1
    assert pin < 16
    return f"P{chr(ord('A') + port)}{pin}", port, pin


def extract(static_dir: Path) -> dict:
    result = {
        "load_base": BASE,
        "status": "Static firmware extraction; no hardware execution or continuity measurement",
        "logical_matrix_rows": 12,
        "logical_matrix_columns": 8,
        "left_logical_row_offset": 0,
        "right_logical_row_offset": 4,
        "mcu": {
            "family_evidence": "Holtek HT32F5xxxx / Cortex-M0+ compatible peripheral and vector layout",
            "initial_sp": 0x20003FE0,
            "exact_part": None,
            "likely_compatible_part": "HT32F52352 or OEM-marked compatible variant",
            "caution": "Register layout is shared, but stock SP and SRAM use require 16 KiB. Holtek specifies only 8 KiB for HT32F52342, excluding that standard part. Exact top marking and silicon ID were not read.",
        },
        "scan": {
            "selected_drive_level": 1,
            "unselected_drive_level": 0,
            "pressed_sense_level": 1,
            "stock_debounced_pressed_bit": 0,
            "driver_return_pressed_bit": 1,
            "internal_pull_up": False,
            "internal_pull_down": False,
            "sense_idle": "Push-pull output low; input enabled",
            "sense_sample": "Input during the selected row high pulse",
            "settling": "Three explicit NOP instructions; total instruction timing and clock are not claimed",
            "stock_debounce": "Eight consecutive identical samples per matrix position",
            "diode_direction": "No physical continuity or diode-orientation measurement performed",
            "sense_actual_af": 0,
            "stock_gpio_function_translation": "Requested GPIO function 1 is actual AF0, except PA12/PA13 and PB10..PB14 use actual AF1; L helper0x9890",
        },
        "halves": {},
    }
    for side, spec in SPEC.items():
        blob = (static_dir / spec["file"]).read_bytes()
        digest = hashlib.sha256(blob).hexdigest()
        assert digest == spec["sha256"], f"Unexpected {side} firmware hash"
        assert len(blob) == spec["size"]
        assert struct.unpack_from("<I", blob)[0] == 0x20003FE0
        assert struct.unpack_from("<I", blob, 4)[0] == 0x32C1
        rows = []
        for i in range(spec["drive_count"]):
            address = spec["drive_table"] + i * 8
            reg, mask = struct.unpack("<II", read_at(blob, address, 8))
            name, port, pin = gpio_pin(reg, mask)
            assert name == spec["expected_rows"][i]
            assert read_at(blob, spec["pin_table"] + 2 * i, 2) == bytes([port, pin])
            rows.append({"row": i, "pin": name, "set_register": reg,
                         "reset_register": reg + 4, "mask": mask,
                         "actual_af": spec["drive_actual_af"][i],
                         "table_address": address,
                         "role": "keys" if i < spec["active_key_rows"] else "auxiliary/config"})
        keymap = list(read_at(blob, spec["keymap"], spec["keymap_size"]))
        physical_keymap = keymap[:spec["active_key_rows"] * 8]
        entries = []
        for i, code in enumerate(physical_keymap):
            row, col = divmod(i, 8)
            populated = bool(spec["populated_masks"][row] & (1 << col))
            label = HID.get(code, f"Vendor 0x{code:02X}")
            note = None
            if side == "left" and code == 0x72:
                label = "Left Space"
                note = "Vendor 0x72 translates to HID Space 0x2C at 0x5DCC (also 0x5C42)"
            if side == "left" and code == 0x73:
                label = "Unassigned / no corresponding physical key identified"
                note = "Stored placeholder 0x73 is retained as evidence; excluded from physical-key mask"
            entries.append({"local_index": i, "local_row": row, "column": col,
                            "logical_row": row + (4 if side == "right" else 0),
                            "drive_pin": rows[row]["pin"],
                            "sense_pin": f"PA{col + spec['sense_shift']}",
                            "stock_code": code, "label": label,
                            "physical_key_identified": populated, "note": note})
        result["halves"][side] = {
            "source_file": spec["file"], "sha256": digest, "size": len(blob),
            "end_address_exclusive": BASE + len(blob),
            "drive_table_address": spec["drive_table"],
            "pin_table_address": spec["pin_table"],
            "keymap_address": spec["keymap"],
            "keymap_bytes": keymap,
            "config_table_address": spec["config_table"],
            "config_bytes": list(read_at(blob, spec["config_table"], spec["config_count"] * 5)),
            "sense_pins": [f"PA{i + spec['sense_shift']}" for i in range(8)],
            "sense_actual_af": 0,
            "sense_mask": 0xFF << spec["sense_shift"],
            "sense_shift": spec["sense_shift"],
            "sense_register": 0x400B001C,
            "active_key_rows": spec["active_key_rows"],
            "drive_rows": rows,
            "populated_masks": spec["populated_masks"],
            "physical_key_count": sum(m.bit_count() for m in spec["populated_masks"]),
            "entries": entries,
            "functions": {k: v for k, v in spec.items() if k.endswith("_function")},
        }
    left_right_map = result["halves"]["left"]["keymap_bytes"][32:96]
    right_map = result["halves"]["right"]["keymap_bytes"]
    differences = [(i, a, b) for i, (a, b) in enumerate(zip(left_right_map, right_map)) if a != b]
    assert differences == [(51, 0x71, 0x05), (58, 0xD9, 0xE7), (60, 0x70, 0xD8)]
    result["right_keymap_context_differences"] = [
        {"local_index": i, "left_master_code": a, "right_local_code": b}
        for i, a, b in differences
    ]
    assert sum(h["physical_key_count"] for h in result["halves"].values()) == 64
    return result


def write_markdown(data: dict, output: Path) -> None:
    lines = [
        "# MD600 Alpha RGB matrix: evidence from the official firmware", "",
        "## Scope and confidence", "",
        "These pin mappings were recovered from the actual MD600 Alpha left and right update payloads, not from the original wired MD600. The GPIO drive table, separate pin-configuration table, scan routine, and key dispatch agree. No keyboard was flashed or probed. Absolute addresses use the inferred application load base `0x3200`.", "",
        "The register layout and initial stack pointer match the Holtek HT32F5xxxx Cortex-M0+ family with a 16 KiB SRAM boundary. Holtek's HT32F52342/52 datasheet Table 1 specifies 8 KiB SRAM for HT32F52342 and 16 KiB for HT32F52352. The stock stack at `0x20003FE0` and actual access to SRAM above `0x20002000` therefore rule out a standard HT32F52342 and support HT32F52352 or an OEM-marked compatible variant. The exact chip marking and silicon ID were not read. Both images fit below `0x10000`; image size alone does not prove 128 KiB flash.", "",
        "## Matrix pins", "",
        "| Half | Drive pins in firmware order | Sense pins | Key rows | Auxiliary row |",
        "|---|---|---|---:|---|",
        "| Left | PB14, PB7, PB2, PD2 | PA1–PA8 | 4 | PD1, scanned separately |",
        "| Right | PB10, PB11, PD0, PA10, PA11, PA8, PD1, PD2 | PA0–PA7 | 8 | None in this scan |", "",
        "The left PD1 result is a separate fifth byte, outside the 32 left key positions. Its exact bit-to-DIP assignment is not established here. It must not be added as eight normal QMK keys.", "",
        "### Actual pin multiplexer values", "",
        "The stock symbolic GPIO function value `1` is **not** a literal AF1 on every pin. The helper at left `0x9890` changes it to AF0 except for PA12/PA13 and PB10–PB14. ChibiOS PAL writes a literal AF field and does not perform this translation. Accordingly, all matrix sense pins use AF0; left PB14 and right PB10/PB11 use AF1; all other matrix drive pins, including left auxiliary PD1, use AF0. These values were independently checked by emulating the stock full matrix initializer and inspecting its AFIO writes.", "",
        "The stock initialization also uses two bits per pin in `DRVR` (left `0x37B6–0x37D8`). The supplied matrix driver sets those fields directly, preserving other pins. It does not use the older PAL implementation's one-bit drive-current mask. Initialization leaves sense pins as inputs until all drive pins are low, then enables the low-output discharge phase.", "",
        "## Physical key mapping", "",
        "Rows below are electrical scan rows. They are not horizontal keycap rows. Global logical rows 0–3 are left; rows 4–11 are right. Stock vendor codes are retained in the JSON. The key count is 30 left plus 34 right.", "",
    ]
    for side, half in data["halves"].items():
        lines.extend([f"### {side.title()}", "",
                      "| Local row | Drive | " + " | ".join(half["sense_pins"]) + " |",
                      "|---:|---|" + "---|" * 8])
        for row in range(half["active_key_rows"]):
            labels = [e["label"] if e["physical_key_identified"] else "—" for e in half["entries"][row * 8:(row + 1) * 8]]
            lines.append(f"| {row} | {half['drive_rows'][row]['pin']} | " + " | ".join(labels) + " |")
        lines.append("")
    lines.extend([
        "Left row 0 / PA7 stores vendor code `0x72`; the translation at `0x5DCC` replaces it with HID Space `0x2C`. Left row 3 / PA8 stores `0x73`, but no corresponding physical key appears in the Alpha layout. Keep that position disabled unless a board revision demonstrates otherwise. The master uses context-specific codes at three right positions: B (`0x71`), Pn (`0xD9`), and Fn (`0x70`); the right local map stores B (`0x05`), right GUI (`0xE7`), and Fn (`0xD8`).", "",
        "## Electrical scan sequence", "",
        "1. Keep unselected drive pins low. Keep the sense output latch low, with the sense pins acting as push-pull outputs between samples.",
        "2. Clear the sense bits in GPIOA `DIRCR`, changing them to inputs.",
        "3. Write the selected drive mask to the appropriate GPIO `SRR`, driving that pin high.",
        "4. Execute the settling instructions and read GPIOA `DINR`.",
        "5. Write the selected drive mask to `RR`, driving it low.",
        "6. Set the sense bits in `DIRCR`, returning them to output low.", "",
        "The stock code has three explicit NOP instructions before the input read. The left path also contains a function call and literal load, so this is not a measured fixed delay. No 1 µs timing or CPU clock is asserted. Sense inputs have neither internal pull-ups nor internal pull-downs enabled. The repeated low-output phase discharges the sense lines. A conventional pull-up, active-low QMK matrix scanner does not reproduce this sequence.", "",
        "The stock RGB interrupt also uses these PA lines to select LED banks between keyboard scans. The supplied module requires exclusive ownership of the matrix pins; an RGB implementation must coordinate the two uses. It must not run an independent LED interrupt that changes the same PA lines during a scan.", "",
        "A high sense bit means a pressed key. The stock code inverts the sample, debounces eight consecutive samples, and dispatches a cleared stable bit as pressed. The supplied `alpha_matrix.c` returns the normal QMK sense, where a set bit means pressed, and leaves debouncing to the caller. Physical diode polarity has not been measured.", "",
        "## Evidence locations", "",
        "| Item | Left absolute address | Right absolute address |",
        "|---|---:|---:|",
        "| Main scan | `0x509C` | `0x4A28` |",
        "| Drive register and mask table | `0xE0A8` (5 entries) | `0xAA6C` (8 entries) |",
        "| Independent port/pin list | `0xE09C` | `0xAA5C` |",
        "| GPIO configuration bytes | `0xE07C` | `0xAA40` |",
        "| Matrix GPIO initialization | `0xA688` | `0x8700` |",
        "| Debounce | `0xA60C` | `0x869C` |",
        "| Changed-bit dispatch | `0xA51C` | `0x861C` |",
        "| Key event / map lookup | `0x52FC` | `0x4CE8` |",
        "| Default keymap | `0xE602` (96 bytes, both halves) | `0xB0B2` (64 bytes) |", "",
        "GPIO A/B/C/D bases are `0x400B0000`, `0x400B2000`, `0x400B4000`, `0x400B6000`. Relevant offsets are `DIRCR +0x00`, `INER +0x04`, `PUR +0x08`, `PDR +0x0C`, `DINR +0x1C`, `SRR +0x24`, `RR +0x28`. The left generic configuration routine at `0x36C8` calls the pull helper at `0x98D8`; configuration byte `0x04` clears both pull-enable bits.", "",
        "## Source integrity", "",
        "| Payload | Bytes | SHA-256 |", "|---|---:|---|",
    ])
    for half in data["halves"].values():
        lines.append(f"| `{half['source_file']}` | {half['size']} | `{half['sha256']}` |")
    lines.extend([
        "", "Run `python matrix/extract_matrix.py` from the project root to validate these hashes and extract the tables again. The script independently cross-checks each drive register/mask against the separate port/pin list and checks the three known differences between the two right-key maps.", "",
        "## Bounded code checks", "",
        "`check_stock_scan.py` executes the original ARM scan functions in Unicorn with three synthetic input patterns per half and eight passes per pattern. It checks drive order, sense extraction, the complete input/high/sample/low/discharge sequence, unrelated GPIOA direction bits, and debounce transition timing. Results are in `stock_scan_validation.json`.", "",
        "`check_stock_init.py` executes both original full matrix initializers. It checks all 29 actual AF fields, low output latches, input-buffer enables, disabled pulls, and unrelated AF fields. Results are in `stock_init_validation.json`.", "",
        "`check_driver.py` compiles the production `alpha_matrix.c` for Cortex-M0+ with Arm GNU 14.3 and executes its initialization and scanning in Unicorn. A declaration-only HAL shim provides the register types; the GPIO code is the actual module. Nonzero sentinel fields verify that unrelated GPIO, AF, and drive-current fields are preserved. Both halves' raw bitmaps and signal sequences are checked. Results are in `driver_validation.json`. Its generated ELF/binary is an emulator fixture without firmware startup vectors, not a keyboard firmware image.", "",
        "These checks exercise real original or compiled instructions with synthetic peripheral behavior. They do not establish real electrical operation, diode direction, input settling time, USB/Bluetooth behavior, or safe flashing.", "",
        "## External references", "",
        "- [Holtek application note AN0473](https://www.holtek.com/webapi/116745/an0473en110.pdf): HT32 GPIO register-address reference.",
        "- [Holtek HT32-IDE quick-start guide](https://www.holtek.com/webapi/106680/32-Bit_MCU_Development_Tool_HT32-IDE_Quick_Start_Guide_v110--20250403.pdf): GPIO port base-address table.",
        "- [Holtek copyrighted CMSIS header in RT-Thread](https://github.com/RT-Thread/rt-thread/blob/332ac026959dab0c489ab7d8ac305f78f5559398/bsp/ht32/libraries/HT32_STD_5xxxx_FWLib/library/Device/Holtek/HT32F5xxxx/Include/ht32f5xxxx_01.h): device-family register and interrupt declarations; shared by several parts.",
        "- [Holtek HT32F52342/52 datasheet V1.60](https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf), Table 1, printed page 16: HT32F52342 has 8 KiB SRAM and HT32F52352 has 16 KiB SRAM.",
        "- [MD600 Alpha physical key-layout transcription](https://github.com/h3ct0rjs/mistel-lights/blob/58c6908eb71bbe01cc2e17e7f449e27a06f035db/Sources/BaroccoCore/MD600Alpha.swift): corroborates the 30/34 keycap count and duplicate B/Space keys; electrical mappings above come from firmware.",
        "- [Firsthand Alpha repair photographs](https://allcomputer.tistory.com/125): right board markings CYKB546_6_V02 / MIT-501BNS-RIGHT. MCU marking is not legible in the retrieved photo.", "",
        "## Remaining limits", "",
        "The exact MCU marking and flash density, board-to-package pin numbers, physical diode direction, auxiliary/DIP bit assignment, and real electrical timing remain unverified. The scan module covers matrix GPIO only. It does not establish Bluetooth, split transport, RGB, power management, or flash safety. These require their own verified implementation and hardware validation.", "",
    ])
    output.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static-dir", type=Path, default=ROOT / "static")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    data = extract(args.static_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "matrix_evidence.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    write_markdown(data, args.output_dir / "matrix_evidence.md")
    print("Validated both firmware hashes, 13 drive-table entries, 13 independent pin entries, and 64 physical key mappings.")


if __name__ == "__main__":
    main()
