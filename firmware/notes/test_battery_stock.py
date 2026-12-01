#!/usr/bin/env python3
"""Compare actual stock ADC setup with compiled port C in inert Thumb emulation."""
from pathlib import Path
import json
import struct
import subprocess
import tempfile

from test_rgb_stock import Stock
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_PC

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "toolchain/arm-gnu-toolchain-14.3.rel1-x86_64-arm-none-eabi/bin"
HAL = r'''
#pragma once
#include <stdint.h>
typedef struct {
 volatile uint32_t DIRCR,INER,PUR,PDR,ODR,DRVR,LOCKR,DINR,DOUTR,SRR,RR;
} GPIO_TypeDef;
typedef struct {
 volatile uint32_t GCFGR,GCCR,GCSR,GCIR,RESERVED0[2],PLLCFGR,PLLCR,AHBCFGR,AHBCCR,APBCFGR,APBCCR0,APBCCR1;
} CKCU_TypeDef;
#define GPIOA ((GPIO_TypeDef *)0x400B0000u)
#define CKCU ((CKCU_TypeDef *)0x40088000u)
'''


def read32(uc, address):
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def main():
    stock = Stock("L")
    stock.call(0x33E4)
    stock_writes = list(stock.mmio)
    with tempfile.TemporaryDirectory(prefix="md600-adc-") as tmp:
        temporary = Path(tmp)
        (temporary / "hal.h").write_text(HAL)
        (temporary / "timer.h").write_text("#include <stdint.h>\nuint32_t timer_read32(void);\n")
        (temporary / "clock.c").write_text("#include <stdint.h>\nvolatile uint32_t test_time;\nuint32_t timer_read32(void){return test_time;}\n")
        elf, binary = temporary / "battery.elf", temporary / "battery.bin"
        subprocess.run([str(BIN / "arm-none-eabi-gcc"), "-mcpu=cortex-m0plus", "-mthumb", "-Os", "-std=c11",
                        "-ffreestanding", "-fno-builtin", "-nostdlib", "-Wall", "-Wextra", "-Werror",
                        "-I" + str(temporary), "-I" + str(ROOT / "firmware/common"),
                        str(ROOT / "firmware/common/alpha_battery.c"),
                        str(ROOT / "firmware/common/alpha_battery_estimate.c"), str(temporary / "clock.c"),
                        "-Wl,-Ttext=0x1000", "-Wl,--entry=alpha_battery_init", "-Wl,--section-start=.data=0x20001000",
                        "-Wl,--section-start=.bss=0x20002000", "-o", str(elf)], check=True)
        subprocess.run([str(BIN / "arm-none-eabi-objcopy"), "-O", "binary", "-j", ".text", str(elf), str(binary)], check=True)
        symbols = {}
        for line in subprocess.check_output([str(BIN / "arm-none-eabi-nm"), str(elf)], text=True).splitlines():
            parts = line.split()
            if len(parts) == 3:
                symbols[parts[2]] = int(parts[0], 16)
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(0, 0x10000)
        uc.mem_write(0x1000, binary.read_bytes())
        uc.mem_map(0x20000000, 0x4000)
        uc.mem_map(0x40000000, 0x100000)
        writes = []

        def write_hook(machine, access, address, size, value, user):
            if 0x40000000 <= address < 0x40100000:
                writes.append((address, value))
            if address == 0x4001008C:
                machine.mem_write(0x40010084, struct.pack("<I", read32(machine, 0x40010084) & ~value))

        uc.hook_add(UC_HOOK_MEM_WRITE, write_hook)

        def call(name, argument=0):
            uc.reg_write(UC_ARM_REG_SP, 0x20003F00)
            uc.reg_write(UC_ARM_REG_LR, 0x3001)
            uc.reg_write(UC_ARM_REG_R0, argument)
            writes.clear()
            uc.emu_start(symbols[name] | 1, 0x3000, count=20000)
            assert uc.reg_read(UC_ARM_REG_PC) == 0x3000
            return uc.reg_read(UC_ARM_REG_R0)

        def now(value):
            uc.mem_write(symbols["test_time"], struct.pack("<I", value & 0xFFFFFFFF))

        def completed(raw):
            uc.mem_write(0x40010030, struct.pack("<I", raw))
            uc.mem_write(0x40010084, struct.pack("<I", 4))

        call("alpha_battery_init")
        port_writes = list(writes)
        addresses = [0x400B0000, 0x400B0004, 0x400B0008, 0x400B000C, 0x40022020,
                     0x40088030, 0x40088028, 0x40010004, 0x40010000, 0x40010020, 0x40010070]
        for address in addresses:
            assert read32(uc, address) == read32(stock.u, address), hex(address)
        assert read32(stock.u, 0x40010080) == 4 and read32(uc, 0x40010080) == 0
        assert read32(uc, 0x400B0010) & 1 == 0 and read32(uc, 0x400B0014) & 3 == 0

        call("alpha_battery_task")
        assert (0x40010000, 0x82) in writes and (0x40010074, 1) in writes
        now(19)
        call("alpha_battery_task")
        assert not writes
        now(20)
        call("alpha_battery_task")
        assert read32(uc, 0x40010000) == 0
        assert call("alpha_battery_errors") == 1
        assert call("alpha_battery_percent", 0x20003E00) == 0

        now(1000)
        call("alpha_battery_task")
        completed(2300)
        now(1001)
        call("alpha_battery_task")
        assert call("alpha_battery_raw") == 2300
        assert call("alpha_battery_percent", 0x20003E00) == 1
        assert uc.mem_read(0x20003E00, 1)[0] == 52
        assert read32(uc, 0x40010084) == 0 and read32(uc, 0x40010000) == 0
        for timestamp, raw in ((2000, 0), (3000, 4095), (4000, 0)):
            now(timestamp)
            call("alpha_battery_task")
            completed(raw)
            now(timestamp + 1)
            call("alpha_battery_task")
        assert call("alpha_battery_percent", 0x20003E00) == 0
        assert call("alpha_battery_errors") == 4
        now(5000)
        call("alpha_battery_task")
        completed(2508)
        now(5001)
        call("alpha_battery_task")
        assert call("alpha_battery_percent", 0x20003E00) == 1
        assert uc.mem_read(0x20003E00, 1)[0] == 100

        # Reinitialization at the uint32 clock boundary still times out correctly.
        now(0xFFFFFFF8)
        call("alpha_battery_init")
        call("alpha_battery_task")
        now(12)
        call("alpha_battery_task")
        assert call("alpha_battery_errors") == 1
        assert read32(uc, 0x40010000) == 0

        # A cold-start result is not allowed to clobber other pins or clock fields.
        for address in (0x40088028, 0x400B0000, 0x400B0004, 0x400B0008, 0x400B000C, 0x400B0010, 0x400B0014, 0x40022020):
            uc.mem_write(address, struct.pack("<I", 0xA55AA55A))
        call("alpha_battery_init")
        for address in (0x400B0000, 0x400B0004, 0x400B0008, 0x400B000C, 0x400B0010):
            assert read32(uc, address) & ~1 == 0xA55AA55A & ~1
        assert read32(uc, 0x400B0014) & ~3 == 0xA55AA55A & ~3
        assert read32(uc, 0x40022020) & ~15 == 0xA55AA55A & ~15
        assert read32(uc, 0x40088028) & ~(7 << 16) == 0xA55AA55A & ~(7 << 16)

    report = {
        "method": "Actual stock Thumb ADC initializer versus cross-compiled production C in Unicorn; inert MMIO",
        "hardware_access": False, "stock_function": "L:0x33E4", "passed": True,
        "stock_initialization_writes": [[hex(a), hex(v)] for a, v in stock_writes],
        "port_initialization_writes": [[hex(a), hex(v)] for a, v in port_writes],
        "equivalent_register_addresses": [hex(a) for a in addresses],
        "intentional_difference": "ADCIER=0 for foreground raw-status polling; stock ADCIER=4 and NVIC IRQ8 enable",
        "additional_checks": ["start sequence", "19ms not timed out", "20ms deadline", "valid sample and estimated percent",
                              "three-invalid-sample expiry", "recovery", "uint32 time wrap", "preserve unrelated pins/clock fields"],
        "limitations": "ADC completion is injected; no analog circuit, calibration, charge/load behavior or physical sample timing is emulated",
    }
    output = ROOT / "firmware/notes/battery_stock_test_results.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": True, "report": str(output)}, indent=2))


if __name__ == "__main__":
    main()
