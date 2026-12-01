#!/usr/bin/env python3
"""Execute the extracted stock GPIO initializer against inert mapped memory.

This never opens a device. MMIO is emulated RAM. Its output establishes which
registers the stock instructions write, not how real external circuitry reacts.
Uses the already-installed Unicorn package in matrix/deps.
"""

from pathlib import Path
import hashlib
import json
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "matrix" / "deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_PC,
)

BASE = 0x3200
SOURCES = {
    "L": ("alpha_MD600_Alpha_L_V1.02.06.payload.dat", 0x3664,
          [0xE058, 0xE05F, 0xE066, 0xE06D, 0xE074, 0xE0D3]),
    "R": ("alpha_MD600_Alpha_R_V1.02.00.payload.dat", 0x3564, [0xAAAC]),
}
SEQUENCES = {
    "startup": [2],
    "run_after_startup": [2, 1],
    "disabled_after_startup": [2, 0],
    "run_after_disable": [2, 0, 1],
}


def word(uc, address):
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def execute(blob, function, record_address, modes):
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0, 0x10000)
    uc.mem_write(BASE, blob)
    uc.mem_map(0x20000000, 0x4000)
    uc.mem_map(0x40000000, 0x100000)
    uc.mem_map(0xE000E000, 0x2000)
    writes = []
    current_mode = None

    def written(machine, access, address, size, value, userdata):
        if 0x40000000 <= address < 0x40100000:
            writes.append({"mode": current_mode, "pc": hex(machine.reg_read(UC_ARM_REG_PC)),
                           "address": hex(address), "size": size, "value": hex(value)})
        # Model only GPIO latch set/reset semantics, so a preserved latch value
        # can be inspected after a sequence of configuration calls.
        for gpio in (0x400B0000, 0x400B2000, 0x400B4000, 0x400B6000):
            latch_address = gpio + 0x20
            if address == gpio + 0x24:
                latch = (word(machine, latch_address) | (value & 0xFFFF)) & ~(value >> 16)
                machine.mem_write(latch_address, struct.pack("<I", latch))
            elif address == gpio + 0x28:
                latch = word(machine, latch_address) & ~value
                machine.mem_write(latch_address, struct.pack("<I", latch))

    uc.hook_add(UC_HOOK_MEM_WRITE, written)
    for mode in modes:
        current_mode = mode
        uc.reg_write(UC_ARM_REG_SP, 0x20003F00)
        uc.reg_write(UC_ARM_REG_LR, 0x3001)
        uc.reg_write(UC_ARM_REG_R0, record_address)
        uc.reg_write(UC_ARM_REG_R1, mode)
        uc.emu_start(function | 1, 0x3000, count=20000)
        if uc.reg_read(UC_ARM_REG_PC) != 0x3000:
            raise RuntimeError("Stock GPIO routine did not return within its instruction limit")

    record = list(blob[record_address - BASE:record_address - BASE + 7])
    port, pin = record[:2]
    gpio = 0x400B0000 + port * 0x2000
    regs = struct.unpack("<11I", uc.mem_read(gpio, 44))
    af = word(uc, 0x40022020 + port * 8 + (pin // 8) * 4) >> ((pin % 8) * 4) & 15
    state = {
        "direction_output": bool((regs[0] >> pin) & 1),
        "input_enabled": bool((regs[1] >> pin) & 1),
        "pull_up": bool((regs[2] >> pin) & 1),
        "pull_down": bool((regs[3] >> pin) & 1),
        "open_drain": bool((regs[4] >> pin) & 1),
        "drive_strength_field": (regs[5] >> (pin * 2)) & 3,
        "output_latch_high": bool((regs[8] >> pin) & 1),
        "afio_function": af,
    }
    return {"record_address": hex(record_address), "record_bytes": record,
            "pin": f"P{'ABCD'[port]}{pin}", "modes": modes,
            "state": state, "register_writes": writes}


def main():
    report = {"method": "Stock Thumb code execution in Unicorn with inert emulated MMIO; no hardware test",
              "load_base": hex(BASE), "sources": {}, "observations": []}
    for side, (filename, function, records) in SOURCES.items():
        blob = (ROOT / "static" / filename).read_bytes()
        report["sources"][side] = {"file": filename, "sha256": hashlib.sha256(blob).hexdigest(),
                                    "gpio_initializer": hex(function)}
        for address in records:
            for name, modes in SEQUENCES.items():
                result = execute(blob, function, address, modes)
                result.update({"side": side, "sequence": name})
                report["observations"].append(result)
                if name == "startup":
                    print(side, result["pin"], result["state"])
    destination = Path(__file__).with_name("gpio_table_emulation.json")
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(destination)


if __name__ == "__main__":
    main()
