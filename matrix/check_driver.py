#!/usr/bin/env python3
"""Compile the matrix C module for Cortex-M0+ and check it in Unicorn.

The HAL shim supplies only the real register structure declarations. GPIO
initialization and scanning are the production C code. All inputs are
synthetic; this is not hardware validation or a flashable firmware build.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP, UC_ARM_REG_LR
from extract_matrix import extract


def compile_driver(toolchain):
    elf = HERE / "alpha_matrix.emulation.elf"
    binary = HERE / "alpha_matrix.emulation.bin"
    source = ROOT / "firmware/common/alpha_matrix.c"
    cmd = [str(toolchain / "arm-none-eabi-gcc"), "-std=gnu11", "-Wall", "-Wextra", "-Werror",
           "-Os", "-ffreestanding", "-mcpu=cortex-m0plus", "-mthumb", "-I", str(HERE / "compile_shim"),
           "-nostdlib", "-Wl,-Ttext=0x10000", "-Wl,--entry=alpha_matrix_init", str(source), "-o", str(elf)]
    subprocess.run(cmd, check=True)
    subprocess.run([str(toolchain / "arm-none-eabi-objcopy"), "-O", "binary", str(elf), str(binary)], check=True)
    nm = subprocess.check_output([str(toolchain / "arm-none-eabi-nm"), "-n", str(elf)], text=True)
    symbols = {}
    for line in nm.splitlines():
        parts = line.split()
        if len(parts) == 3:
            symbols[parts[2]] = int(parts[0], 16)
    return binary.read_bytes(), symbols, hashlib.sha256(source.read_bytes()).hexdigest()


def check(side, half, binary, symbols):
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    u.mem_map(0, 0x30000)
    u.mem_write(0x10000, binary)
    u.mem_map(0x20000000, 0x4000)
    u.mem_map(0x40000000, 0x100000)
    u.reg_write(UC_ARM_REG_SP, 0x20003F80)
    u.reg_write(UC_ARM_REG_LR, 0x1001)
    u.reg_write(UC_ARM_REG_R0, 0 if side == "left" else 1)
    u.mem_write(0x40022020, bytes([0xAA]) * 32)
    seeds = {0x00: 0xA5A5, 0x04: 0x5A5A, 0x08: 0xAAAA,
             0x0C: 0x5555, 0x10: 0xAAAA, 0x14: 0xA5A5A5A5, 0x20: 0xCAFE}
    for port in range(4):
        for offset, value in seeds.items():
            u.mem_write(0x400B0000 + port * 0x2000 + offset, struct.pack("<I", value))

    def word(address):
        return struct.unpack("<I", u.mem_read(address, 4))[0]

    phase = "init"
    active = set()
    events = []
    senses = half["sense_mask"]
    pattern = [0x81, 0x42, 0x24, 0x18, 0x55, 0xAA, 0x7E, 0xE7][:len(half["drive_rows"])]
    scan_direction = None

    def write(uc, access, address, size, value, user):
        if 0x400B0000 <= address < 0x400B8000:
            offset = (address - 0x400B0000) % 0x2000
            if offset in (0x24, 0x28):
                latch = address - offset + 0x20
                old = word(latch)
                new = old | value if offset == 0x24 else old & ~value
                u.mem_write(latch, struct.pack("<I", new & 0xFFFFFFFF))
        if phase != "scan":
            return
        if address == 0x400B0000:
            assert value & ~senses == scan_direction & ~senses
            events.append(("input" if value & senses == 0 else "discharge", None))
            if value & senses:
                assert not active
        for row in half["drive_rows"]:
            i = row["row"]
            if address == row["set_register"] and value & row["mask"]:
                assert not active
                assert word(0x400B0000) & senses == 0
                active.add(i)
                events.append(("high", i))
            if address == row["reset_register"] and value & row["mask"]:
                assert i in active
                active.remove(i)
                events.append(("low", i))

    def read(uc, access, address, size, value, user):
        if phase != "scan" or address != 0x400B001C:
            return
        assert len(active) == 1
        row = next(iter(active))
        assert word(0x400B0000) & senses == 0
        sample = (pattern[row] << half["sense_shift"]) | (0xA5A5 & ~senses)
        u.mem_write(address, struct.pack("<I", sample))
        events.append(("sample", row))

    u.hook_add(UC_HOOK_MEM_WRITE, write, begin=0x40000000, end=0x400FFFFF)
    u.hook_add(UC_HOOK_MEM_READ, read, begin=0x40000000, end=0x400FFFFF)
    u.emu_start(symbols["alpha_matrix_init"] | 1, 0x1000, count=20000)

    masks = [0] * 4
    drive_fields = [0] * 4
    touched_af = set()
    pins = [{"pin": p, "actual_af": 0, "role": "sense"} for p in half["sense_pins"]]
    pins += [{"pin": p["pin"], "actual_af": p["actual_af"], "role": p["role"]} for p in half["drive_rows"]]
    observed = []
    for record in pins:
        port, pad = ord(record["pin"][1]) - ord("A"), int(record["pin"][2:])
        base, bit = 0x400B0000 + port * 0x2000, 1 << pad
        reg, shift = 0x40022020 + port * 8 + pad // 8 * 4, pad % 8 * 4
        actual_af = word(reg) >> shift & 0xF
        assert actual_af == record["actual_af"]
        assert word(base) & bit
        assert bool(word(base + 4) & bit) == (record["role"] == "sense")
        for offset in (0x08, 0x0C, 0x10, 0x20):
            assert not (word(base + offset) & bit)
        masks[port] |= bit
        if record["role"] != "sense":
            drive_fields[port] |= 3 << (pad * 2)
            assert (word(base + 0x14) >> (pad * 2)) & 3 == 0
        touched_af.add((reg, shift))
        observed.append({**record, "observed_af": actual_af})
    for port in range(4):
        for offset, seed in seeds.items():
            mask = drive_fields[port] if offset == 0x14 else masks[port]
            assert word(0x400B0000 + port * 0x2000 + offset) & ~mask == seed & ~mask, (side, port, offset)
    for reg in range(0x40022020, 0x40022040, 4):
        for shift in range(0, 32, 4):
            if (reg, shift) not in touched_af:
                assert (word(reg) >> shift) & 0xF == 0xA

    phase = "scan"
    scan_direction = word(0x400B0000)
    u.reg_write(UC_ARM_REG_R0, 0 if side == "left" else 1)
    u.reg_write(UC_ARM_REG_R1, 0x20000C00)
    u.reg_write(UC_ARM_REG_R2, 0x20000C08)
    u.reg_write(UC_ARM_REG_LR, 0x1001)
    u.emu_start(symbols["alpha_matrix_read"] | 1, 0x1000, count=20000)
    expected = bytes(pattern[:half["active_key_rows"]] + [0] * (8 - half["active_key_rows"]))
    assert bytes(u.mem_read(0x20000C00, 8)) == expected
    assert bytes(u.mem_read(0x20000C08, 1)) == bytes([pattern[4] if side == "left" else 0])
    expected_events = []
    for row in range(len(half["drive_rows"])):
        expected_events.extend([("input", None), ("high", row), ("sample", row),
                                ("low", row), ("discharge", None)])
    assert events == expected_events
    assert word(0x400B0000) == scan_direction
    return {"side": side, "pins": observed,
            "unrelated_GPIO_and_AF_fields_preserved": True,
            "scan_input_pattern": pattern,
            "raw_pressed_rows": list(expected),
            "aux_pressed": pattern[4] if side == "left" else 0,
            "scan_sequence_matches_original": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, default=ROOT / "toolchain/arm-gnu-toolchain-14.3.rel1-x86_64-arm-none-eabi/bin")
    args = parser.parse_args()
    binary, symbols, digest = compile_driver(args.toolchain)
    data = extract(ROOT / "static")
    results = [check(side, half, binary, symbols) for side, half in data["halves"].items()]
    out = {"method": "Cortex-M0+ compilation and Unicorn execution of production alpha_matrix.c with a register-declaration-only HAL shim",
           "source_sha256": digest, "results": results,
           "limits": "Synthetic MMIO and GPIO input; no real board execution or electrical timing validation. This test binary has no startup vectors and is not a firmware image."}
    (HERE / "driver_validation.json").write_text(json.dumps(out, indent=2) + "\n")
    print("PASS: corrected C driver initialized all29 pins with expected actual AF; preserved unrelated GPIO/AF fields; both half scans matched original GPIO sequence and raw bitmaps.")


if __name__ == "__main__":
    main()
