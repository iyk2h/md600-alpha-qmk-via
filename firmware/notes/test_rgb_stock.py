#!/usr/bin/env python3
"""Bounded independent RGB tests against actual official Thumb instructions.

The driver C is compiled natively with a pin-write recorder. Its conversion
and waveform are compared with Unicorn execution of the original payloads.
All peripheral addresses are inert emulated RAM; no device is opened.
"""
from pathlib import Path
import ctypes
import hashlib
import json
import random
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "matrix/deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_PC

SIDE = {
    "L": {
        "file": "alpha_MD600_Alpha_L_V1.02.06.payload.dat",
        "converter": 0x81D4, "colors": 0x200003F4, "channels": 0x20000514,
        "state": 0x200003EC, "bank_function": 0x834C, "command": 0xBE44,
        "pins": [(0x400B2000, 3), (0x400B4000, 15), (0x400B2000, 5)],
        "timer_function": 0x84AC, "timer_table": 0xE318, "timer_base": 0x40034000,
        "clock_gate": 1 << 28,
    },
    "R": {
        "file": "alpha_MD600_Alpha_R_V1.02.00.payload.dat",
        "converter": 0x6730, "colors": 0x20000232, "channels": 0x200002C2,
        "state": 0x2000022E, "bank_function": 0x687C, "command": 0x996C,
        "pins": [(0x400B4000, 12), (0x400B0000, 14), (0x400B0000, 15)],
        "timer_function": 0x6988, "timer_table": 0xACF0, "timer_base": 0x4006F000,
        "clock_gate": 1 << 9,
    },
}


class Stock:
    def __init__(self, side):
        self.meta = SIDE[side]
        self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        self.u.mem_map(0, 0x10000)
        self.blob = (ROOT / "static" / self.meta["file"]).read_bytes()
        self.u.mem_write(0x3200, self.blob)
        self.u.mem_map(0x20000000, 0x4000)
        self.u.mem_map(0x40000000, 0x100000)
        self.u.mem_map(0xE000E000, 0x2000)
        self.trace = []
        self.mmio = []
        self.u.hook_add(UC_HOOK_MEM_WRITE, self.written)

    def written(self, machine, access, address, size, value, userdata):
        if 0x40000000 <= address < 0x40100000:
            self.mmio.append((address, value))
        for signal, (port, pad) in enumerate(self.meta["pins"]):
            if value == 1 << pad and address in (port + 0x24, port + 0x28):
                self.trace.append((signal, int(address == port + 0x24)))

    def call(self, function, r0=0, r1=0):
        self.u.reg_write(UC_ARM_REG_SP, 0x20003F00)
        self.u.reg_write(UC_ARM_REG_LR, 0x3001)
        self.u.reg_write(UC_ARM_REG_R0, r0)
        self.u.reg_write(UC_ARM_REG_R1, r1)
        self.trace.clear()
        self.mmio.clear()
        self.u.emu_start(function | 1, 0x3000, count=60000)
        assert self.u.reg_read(UC_ARM_REG_PC) == 0x3000, "Stock function exceeded its instruction budget"


WRAPPER = r'''
#define ALPHA_RGB_HOST_TEST
#define ALPHA_BUILD_SIDE
#include "alpha_rgb.c"
static uint32_t test_now;
static uint8_t trace[4096];
static unsigned trace_used;
uint32_t alpha_rgb_test_millis(void) { return test_now; }
void alpha_rgb_test_pin(uint8_t signal, bool high) {
    if (trace_used + 2 <= sizeof(trace)) { trace[trace_used++] = signal; trace[trace_used++] = high; }
}
void host_time(uint32_t value) { test_now = value; }
void host_trace_reset(void) { trace_used = 0; }
unsigned host_trace_size(void) { return trace_used; }
const uint8_t *host_trace_data(void) { return trace; }
const uint16_t *host_channels(void) { return channel_buffer; }
bool host_light(void) { return local_light; }
void host_commit(const uint8_t *colors, bool enabled) {
    accept_local_colors(colors, enabled);
#ifdef ALPHA_BUILD_LEFT
    memcpy(pending_remote, colors + 90, sizeof(pending_remote));
    pending_enabled = enabled;
    remote_dirty = true;
#endif
}
'''


def native(directory, side):
    c = directory / f"rgb_{side}.c"
    so = directory / f"rgb_{side}.so"
    c.write_text(WRAPPER.replace("ALPHA_BUILD_SIDE", "ALPHA_BUILD_LEFT" if side == "L" else "ALPHA_BUILD_RIGHT"))
    subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Wno-unused-variable", "-Wno-unused-function",
                    "-shared", "-fPIC", "-I", str(ROOT / "firmware/common"), str(c), "-o", str(so)], check=True)
    lib = ctypes.CDLL(str(so))
    U8P = ctypes.POINTER(ctypes.c_uint8)
    U16P = ctypes.POINTER(ctypes.c_uint16)
    lib.alpha_rgb_pack_channels.argtypes = [ctypes.c_bool, U8P, U16P]
    lib.alpha_rgb_serial_bank.argtypes = [U16P, U8P]
    lib.alpha_rgb_serial_command.argtypes = [ctypes.c_uint8]
    lib.host_trace_data.restype = U8P
    lib.host_trace_size.restype = ctypes.c_uint
    lib.host_channels.restype = U16P
    lib.host_light.restype = ctypes.c_bool
    lib.host_commit.argtypes = [U8P, ctypes.c_bool]
    lib.host_time.argtypes = [ctypes.c_uint32]
    lib.alpha_rgb_next_remote_packet.argtypes = [U8P]
    lib.alpha_rgb_next_remote_packet.restype = ctypes.c_uint8
    lib.alpha_rgb_receive_remote_packet.argtypes = [U8P, ctypes.c_uint8]
    lib.alpha_rgb_receive_remote_packet.restype = ctypes.c_bool
    return lib


def u8(data):
    return (ctypes.c_uint8 * len(data))(*data)


def recorded(lib):
    data = bytes(lib.host_trace_data()[:lib.host_trace_size()])
    return list(zip(data[::2], data[1::2]))


def main():
    rng = random.Random(6002026)
    mapping = json.loads((ROOT / "firmware/notes/rgb_mapping_evidence.json").read_text())
    report = {"method": "Native production C protocol/conversion versus official Thumb code in Unicorn; inert MMIO, no keyboard",
              "instruction_budget_per_stock_call": 60000, "seed": 6002026, "sources": {}, "checks": []}
    with tempfile.TemporaryDirectory(prefix="md600-rgb-") as tmp:
        libs = {side: native(Path(tmp), side) for side in SIDE}
        for side in SIDE:
            stock = Stock(side)
            lib = libs[side]
            meta = stock.meta
            report["sources"][side] = {"file": meta["file"], "sha256": hashlib.sha256(stock.blob).hexdigest()}
            ids = mapping["left_compact_to_stock_led" if side == "L" else "right_compact_to_stock_led"]
            frames = [bytes([level] * len(ids) * 3) for level in (0, 1, 6, 96, 255)]
            frames += [bytes(rng.randrange(256) for _ in range(len(ids) * 3)) for _ in range(24)]
            for colors in frames:
                source = bytearray(288 if side == "L" else 144)
                for index, stock_id in enumerate(ids):
                    source[stock_id * 3:stock_id * 3 + 3] = colors[index * 3:index * 3 + 3]
                stock.u.mem_write(meta["colors"], bytes(source))
                stock.u.mem_write(meta["channels"], bytes(256))
                stock.call(meta["converter"])
                expected = bytes(stock.u.mem_read(meta["channels"], 256))
                actual = (ctypes.c_uint16 * 128)()
                lib.alpha_rgb_pack_channels(side == "R", u8(colors), actual)
                assert bytes(actual) == expected, f"{side} gamma/channel conversion mismatch"
            report["checks"].append({"side": side, "test": "all 128 channel words versus stock converter", "cases": len(frames), "passed": True})

            wave_cases = []
            for countdown in (0, 1, 5, 9, 13, 254, 255):
                words = [rng.randrange(65536) for _ in range(16)]
                stock.u.mem_write(meta["channels"] + 3 * 32, struct.pack("<16H", *words))
                stock.u.mem_write(meta["state"] + 2, bytes([3, countdown]))
                stock.call(meta["bank_function"])
                lib.host_trace_reset()
                native_count = ctypes.c_uint8(countdown)
                lib.alpha_rgb_serial_bank((ctypes.c_uint16 * 16)(*words), ctypes.byref(native_count))
                assert recorded(lib) == stock.trace, f"{side} waveform differs, countdown={countdown}"
                assert native_count.value == stock.u.mem_read(meta["state"] + 3, 1)[0]
                wave_cases.append({"countdown": countdown, "writes": len(stock.trace),
                                   "trace_sha256": hashlib.sha256(bytes(x for pair in stock.trace for x in pair)).hexdigest()})
            report["checks"].append({"side": side, "test": "every serial GPIO write versus stock bank function", "cases": wave_cases, "passed": True})
            for command in (0, 2, 18):
                stock.call(meta["command"], command)
                lib.host_trace_reset()
                lib.alpha_rgb_serial_command(command)
                assert recorded(lib) == stock.trace
            report["checks"].append({"side": side, "test": "command qualifier/clock writes", "commands": [0, 2, 18], "passed": True})

            stock.call(meta["timer_function"], meta["timer_table"], 0xB)
            base = meta["timer_base"]
            expected_timer = [(0x40088030, meta["clock_gate"])] + [(base + offset, value) for offset, value in
                [(0x10, 0), (0x40, 7), (0x74, 0), (0x50, 1), (0x88, 2), (0x84, 0), (0x80, 0)]]
            assert stock.mmio == expected_timer
            report["checks"].append({"side": side, "test": "stock timer initialization writes", "writes": [[hex(a), hex(v)] for a, v in stock.mmio], "passed": True})

        left, right = libs["L"], libs["R"]
        original = bytes(rng.randrange(256) for _ in range(192))
        replacement = bytes(rng.randrange(256) for _ in range(192))
        left.host_commit(u8(original), True)
        packet0, packet1 = (ctypes.c_uint8 * 64)(), (ctypes.c_uint8 * 64)()
        left.host_time(19)
        assert left.alpha_rgb_next_remote_packet(packet0) == 0
        left.host_time(20)
        assert left.alpha_rgb_next_remote_packet(packet0) == 57
        left.host_commit(u8(replacement), True)
        assert left.alpha_rgb_next_remote_packet(packet1) == 57
        assert bytes(packet0[6:57]) + bytes(packet1[6:57]) == original[90:]
        assert not right.alpha_rgb_receive_remote_packet(packet1, 57)
        before = bytes(ctypes.string_at(right.host_channels(), 256))
        assert right.alpha_rgb_receive_remote_packet(packet0, 57)
        assert bytes(ctypes.string_at(right.host_channels(), 256)) == before
        corrupted = (ctypes.c_uint8 * 64)(*packet1)
        corrupted[3] ^= 1
        assert not right.alpha_rgb_receive_remote_packet(corrupted, 57)
        corrupted[3] ^= 1
        corrupted[5] = 2
        assert not right.alpha_rgb_receive_remote_packet(corrupted, 57)
        assert not right.alpha_rgb_receive_remote_packet(packet1, 56)
        assert right.alpha_rgb_receive_remote_packet(packet1, 57)
        expected_channels = (ctypes.c_uint16 * 128)()
        right.alpha_rgb_pack_channels(True, u8(original[90:]), expected_channels)
        assert ctypes.string_at(right.host_channels(), 256) == bytes(expected_channels)
        assert right.host_light()
        assert not right.alpha_rgb_receive_remote_packet(packet1, 57)
        left.host_time(40)
        assert left.alpha_rgb_next_remote_packet(packet0) == 57
        assert left.alpha_rgb_next_remote_packet(packet1) == 57
        assert bytes(packet0[6:57]) + bytes(packet1[6:57]) == replacement[90:]
        left.host_time(239)
        assert left.alpha_rgb_next_remote_packet(packet0) == 0
        left.host_time(240)
        assert left.alpha_rgb_next_remote_packet(packet0) == 57
        assert left.alpha_rgb_next_remote_packet(packet1) == 57
        left.host_commit(u8(replacement), False)
        left.host_time(260)
        assert left.alpha_rgb_next_remote_packet(packet0) == 57
        assert left.alpha_rgb_next_remote_packet(packet1) == 57
        assert right.alpha_rgb_receive_remote_packet(packet0, 57)
        assert right.alpha_rgb_receive_remote_packet(packet1, 57)
        assert not right.host_light()
        for timestamp in range(280, 280 + 260 * 20, 20):
            left.host_time(timestamp)
            left.host_commit(u8(original), True)
            assert left.alpha_rgb_next_remote_packet(packet0) == 57
            assert left.alpha_rgb_next_remote_packet(packet1) == 57
            assert right.alpha_rgb_receive_remote_packet(packet0, 57)
            assert right.alpha_rgb_receive_remote_packet(packet1, 57)
        report["checks"].append({"test": "split RGB immutable snapshots, ordered atomic commit, rate limit, heartbeat, malformed packets, disable, sequence wrap", "passed": True})
    report["passed"] = True
    output = ROOT / "firmware/notes/rgb_stock_test_results.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "channel_conversion_cases": 58, "bank_waveform_cases": 14,
                      "command_cases": 6, "timer_cases": 2, "remote_sequence_wrap_frames": 260,
                      "report": str(output)}, indent=2))


if __name__ == "__main__":
    main()
