#!/usr/bin/env python3
"""Bounded ARM emulation of the real stock matrix routines with injected GPIO.

This checks code behavior under a synthetic GPIO model. It is not a keyboard
test, circuit simulation, or proof of real electrical settling time.
Requires Unicorn (installed in matrix/deps for this analysis).
"""
from pathlib import Path
import hashlib
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR

from extract_matrix import extract

STOP = 0x1000
GPIO = 0x400B0000


def check_side(side, half, pattern):
    blob = (HERE.parent / "static" / half["source_file"]).read_bytes()
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    u.mem_map(0, 0x20000)
    u.mem_write(0x3200, blob)
    u.mem_map(0x20000000, 0x4000)
    u.mem_map(GPIO, 0x8000)
    u.reg_write(UC_ARM_REG_SP, 0x20003F80)
    u.reg_write(UC_ARM_REG_LR, STOP | 1)

    scan_rows = half["drive_rows"]
    row_count = len(scan_rows)
    assert len(pattern) == row_count
    history = 0x200003BE if side == "left" else 0x200001E5
    stable = 0x200003E6 if side == "left" else 0x20000225
    u.mem_write(history, bytes([0xFF]) * (row_count * 8))
    u.mem_write(stable, bytes([0xFF]) * row_count)

    sense_mask = half["sense_mask"]
    # Preserve arbitrary non-sense GPIOA direction bits through the scan.
    initial_direction = 0xC000 | sense_mask
    u.mem_write(GPIO, struct.pack("<I", initial_direction))
    active = set()
    events = []
    sampled = []
    unrelated_direction = initial_direction & ~sense_mask

    def word(address):
        return struct.unpack("<I", u.mem_read(address, 4))[0]

    def write_hook(uc, access, address, size, value, user):
        if address == GPIO:
            assert value & ~sense_mask == unrelated_direction
            phase = value & sense_mask
            assert phase in (0, sense_mask)
            events.append(("input" if phase == 0 else "discharge", None))
            if phase == sense_mask:
                assert not active, "Sense outputs enabled before row driven low"
        for row in scan_rows:
            i = row["row"]
            if address == row["set_register"] and value & row["mask"]:
                assert (word(GPIO) & sense_mask) == 0
                assert not active, "More than one drive row selected"
                active.add(i)
                events.append(("high", i))
            if address == row["reset_register"] and value & row["mask"]:
                assert i in active
                active.remove(i)
                events.append(("low", i))

    def read_hook(uc, access, address, size, value, user):
        if address != GPIO + 0x1C:
            return
        assert (word(GPIO) & sense_mask) == 0
        assert len(active) == 1
        row = next(iter(active))
        sample = (pattern[row] << half["sense_shift"]) | (0xA5A5 & ~sense_mask)
        u.mem_write(address, struct.pack("<I", sample))
        sampled.append(row)
        events.append(("sample", row))

    u.hook_add(UC_HOOK_MEM_WRITE, write_hook, begin=GPIO, end=GPIO + 0x7FFF)
    u.hook_add(UC_HOOK_MEM_READ, read_hook, begin=GPIO, end=GPIO + 0x7FFF)
    for iteration in range(8):
        events.clear()
        sampled.clear()
        u.reg_write(UC_ARM_REG_LR, STOP | 1)
        u.emu_start(half["functions"]["scan_function"] | 1, STOP, count=20000)
        assert sampled == list(range(row_count)), sampled
        assert not active
        assert word(GPIO) == initial_direction
        expected_events = []
        for row in range(row_count):
            expected_events.extend([("input", None), ("high", row), ("sample", row),
                                    ("low", row), ("discharge", None)])
        assert events == expected_events
        expected = bytes([0xFF] * row_count) if iteration < 7 else bytes(x ^ 0xFF for x in pattern)
        actual = bytes(u.mem_read(stable, row_count))
        assert actual == expected, (side, iteration, actual.hex(), expected.hex())
    return {
        "side": side,
        "injected_pressed_rows": pattern,
        "result_stock_stable_bytes": list(actual),
        "passes": 8,
        "sampled_rows_per_pass": row_count,
        "gpio_sequence": "input -> selected high -> DINR sample -> selected low -> output-low discharge",
        "other_GPIOA_direction_bits_preserved": True,
        "debounce_transition_on_eighth_pass": True,
    }


def main():
    data = extract(HERE.parent / "static")
    cases = []
    for side, half in data["halves"].items():
        n = len(half["drive_rows"])
        patterns = [[0] * n, [0xFF] * n, [0x81, 0x42, 0x24, 0x18, 0x55, 0xAA, 0x7E, 0xE7][:n]]
        for pattern in patterns:
            cases.append(check_side(side, half, pattern))
    result = {
        "method": "Unicorn ARM Thumb/MCLASS execution of original firmware scan functions",
        "limits": "Synthetic GPIO inputs and register semantics; no real board execution, diode test, or electrical timing validation",
        "cases": cases,
        "source_hashes_verified_by_extractor": True,
    }
    (HERE / "stock_scan_validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"PASS: {len(cases)} bounded cases, original L/R scan code, 8 passes each; row order, sense shift, GPIO sequence, untouched direction bits, and debounce verified.")


if __name__ == "__main__":
    main()
