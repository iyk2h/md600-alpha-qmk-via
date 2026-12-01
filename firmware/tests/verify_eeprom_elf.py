#!/usr/bin/env python3
"""Verify the linked flash command routine and reserved-area boundary."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent.parent

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--tool-prefix', default='arm-none-eabi-')
    parser.add_argument('--result', type=Path, default=ROOT / 'eeprom_elf_validation.json')
    args = parser.parse_args()
    nm = subprocess.check_output([args.tool_prefix + 'nm', '-S', '-n', str(args.elf)], text=True)
    symbols = {}
    sizes = {}
    for line in nm.splitlines():
        fields = line.split()
        if len(fields) in (3, 4):
            symbols[fields[-1]] = int(fields[0], 16)
            if len(fields) == 4:
                sizes[fields[-1]] = int(fields[1], 16)
    address = symbols['flash_operation']
    size = sizes['flash_operation']
    assert symbols['__data_base__'] <= address < address + size <= symbols['__data_end__']
    assert 0x20000000 <= address < address + size <= 0x20003FFC
    assert symbols['__ram0_init_text__'] < 0xDC00, 'loaded image collides with EEPROM bank'
    disassembly = subprocess.check_output([args.tool_prefix + 'objdump', '-d', '--disassemble=flash_operation', str(args.elf)], text=True)
    assert not re.search(r'\t(?:bl|blx)\s', disassembly), 'RAM loop calls outside its self-contained body'
    literal_targets = [int(x, 16) for x in re.findall(r'@\s*\(([0-9a-f]+)\s', disassembly)]
    assert literal_targets and all(address <= x < address + size for x in literal_targets), 'literal pool escaped RAM body'
    branch_targets = [int(x, 16) for x in re.findall(r'\tb(?:eq|ne|cs|cc|mi|pl|vs|vc|hi|ls|ge|lt|gt|le)?(?:\.n)?\s+([0-9a-f]+)', disassembly)]
    assert all(address <= x < address + size for x in branch_targets), 'branch escaped RAM routine'
    assert 'cpsid' in disassembly and 'PRIMASK' in disassembly and 'dsb' in disassembly and 'isb' in disassembly
    report = {
        'passed': True, 'hardware_access': False,
        'elf_sha256': hashlib.sha256(args.elf.read_bytes()).hexdigest(),
        'flash_operation_sram_address': hex(address), 'flash_operation_bytes': size,
        'contained_in_initialized_data': True, 'external_function_calls': 0,
        'literal_pool_within_ram_function': True, 'branches_within_ram_function': True,
        'flash_image_end_exclusive': hex(symbols['__ram0_init_text__']),
        'journal_start': '0xdc00',
        'remaining_flash_before_journal_bytes': 0xDC00 - symbols['__ram0_init_text__'],
        'journal_ram_bytes': sizes.get('journal'),
        'allocated_stack_bytes': symbols['__main_stack_size__'] + symbols['__process_stack_size__'],
        'bss_end': hex(symbols['__bss_end__']),
        'heap_region_bytes': symbols['__heap_end__'] - symbols['__heap_base__'],
        'not_tested': ['hardware execution of the FMC', 'runtime worst-case stack use'],
    }
    args.result.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
