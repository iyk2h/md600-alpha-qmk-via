#!/usr/bin/env python3
"""Execute both original stock matrix initializers with mapped MMIO.

Checks the actual AFIO nibble, direction, input enable, and pulls for all
matrix pins. Synthetic MMIO execution does not validate a physical board.
"""
from pathlib import Path
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_ARM_REG_LR
from extract_matrix import extract


def check(side, half):
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    u.mem_map(0, 0x20000)
    u.mem_write(0x3200, (HERE.parent / "static" / half["source_file"]).read_bytes())
    u.mem_map(0x20000000, 0x4000)
    u.mem_map(0x40000000, 0x100000)
    u.reg_write(UC_ARM_REG_SP, 0x20003F80)
    u.reg_write(UC_ARM_REG_LR, 0x1001)
    u.reg_write(UC_ARM_REG_R0, 1)
    # Seed actual AF nibbles with a nonzero sentinel to prove writes occur.
    u.mem_write(0x40022020, bytes([0xAA]) * 32)
    writes = []

    def write(uc, access, address, size, value, user):
        writes.append({"address": address, "value": value})
        # Set/reset registers affect the output latch in real GPIO hardware.
        if 0x400B0000 <= address < 0x400B8000:
            offset = (address - 0x400B0000) % 0x2000
            if offset in (0x24, 0x28):
                latch = address - offset + 0x20
                old = struct.unpack("<I", u.mem_read(latch, 4))[0]
                new = old | value if offset == 0x24 else old & ~value
                u.mem_write(latch, struct.pack("<I", new & 0xFFFFFFFF))

    u.hook_add(UC_HOOK_MEM_WRITE, write, begin=0x40000000, end=0x400FFFFF)
    u.emu_start(half["functions"]["init_function"] | 1, 0x1000, count=20000)
    checked = []
    touched_nibbles = set()

    def word(address):
        return struct.unpack("<I", u.mem_read(address, 4))[0]

    pins = [{"pin": p, "actual_af": 0, "role": "sense"} for p in half["sense_pins"]]
    pins += [{"pin": p["pin"], "actual_af": p["actual_af"], "role": p["role"]} for p in half["drive_rows"]]
    for record in pins:
        pin = record["pin"]
        port, pad = ord(pin[1]) - ord("A"), int(pin[2:])
        base, bit = 0x400B0000 + port * 0x2000, 1 << pad
        af_register, shift = 0x40022020 + port * 8 + (pad // 8) * 4, (pad % 8) * 4
        af = (word(af_register) >> shift) & 0xF
        assert af == record["actual_af"], (side, pin, af, record["actual_af"])
        assert word(base) & bit, (side, pin, "not output at end of initialization")
        assert bool(word(base + 4) & bit) == (record["role"] == "sense")
        assert not (word(base + 8) & bit), (side, pin, "unexpected pullup")
        assert not (word(base + 0xC) & bit), (side, pin, "unexpected pulldown")
        assert not (word(base + 0x20) & bit), (side, pin, "unexpected high latch")
        touched_nibbles.add((af_register, shift))
        checked.append({**record, "observed_af": af, "output_low": True,
                        "input_enabled": bool(word(base + 4) & bit),
                        "pull_up": False, "pull_down": False})
    for reg in range(0x40022020, 0x40022040, 4):
        for shift in range(0, 32, 4):
            if (reg, shift) not in touched_nibbles:
                assert (word(reg) >> shift) & 0xF == 0xA, (side, "unrelated AF changed")
    return {"side": side, "init_function": half["functions"]["init_function"],
            "pins": checked, "unrelated_AF_nibbles_preserved": True,
            "mmio_writes": writes}


def main():
    evidence = extract(HERE.parent / "static")
    results = [check(side, half) for side, half in evidence["halves"].items()]
    out = {"method": "Original ARM matrix initializer in Unicorn with synthetic MMIO",
           "limits": "Actual AFIO writes are checked; no physical chip or circuit was executed",
           "results": results}
    (HERE / "stock_init_validation.json").write_text(json.dumps(out, indent=2) + "\n")
    print("PASS: Both original matrix initializers;29 actual AF nibbles, output-low state, input enables, disabled pulls, and untouched AF nibbles checked.")


if __name__ == "__main__":
    main()
