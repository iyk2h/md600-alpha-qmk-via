#!/usr/bin/env python3
"""Check actual linked USB descriptors, not only generator JSON settings."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parent.parent

def inspect(elf, prefix, side, expected_pid):
    data = elf.read_bytes()
    assert data[:7] == b'\x7fELF\x01\x01\x01', 'requires ELF32 little-endian'
    assert struct.unpack_from('<H', data, 18)[0] == 40, 'requires Arm ELF'
    nm = subprocess.check_output([prefix + 'nm', '-S', str(elf)], text=True)
    symbols = {}
    for line in nm.splitlines():
        fields = line.split()
        if len(fields) == 4:
            symbols[fields[3]] = (int(fields[0], 16), int(fields[1], 16))
    phoff = struct.unpack_from('<I', data, 28)[0]
    phsize, phcount = struct.unpack_from('<HH', data, 42)

    def read_symbol(name):
        address, length = symbols[name]
        for i in range(phcount):
            kind, offset, vaddr, _, filesz, _, _, _ = struct.unpack_from('<8I', data, phoff + i * phsize)
            if kind == 1 and vaddr <= address and address + length <= vaddr + filesz:
                result = data[offset + address - vaddr:offset + address - vaddr + length]
                assert len(result) == length
                return address, result
        raise AssertionError(f'{name} is not contained in an ELF load segment')

    descriptor_address, descriptor = read_symbol('DeviceDescriptor')
    assert len(descriptor) == 18 and descriptor[:2] == b'\x12\x01', 'invalid USB device descriptor'
    vid, pid, release = struct.unpack_from('<HHH', descriptor, 8)
    _, product_bytes = read_symbol('ProductString')
    assert product_bytes[1] == 3
    product = product_bytes[2:product_bytes[0]].decode('utf-16-le')
    _, raw = read_symbol('RawReport')
    raw_page = raw[:3] == b'\x06\x60\xff'
    raw_usage = raw[3:5] == b'\x09\x61'
    raw_count_32 = raw.count(b'\x95\x20') == 2
    checks = {
        'vid_is_4d41': vid == 0x4D41,
        'pid_matches_side': pid == expected_pid,
        'product_name_matches_side': side in product.lower(),
        'raw_usage_page_ff60': raw_page,
        'raw_usage_id_61': raw_usage,
        'raw_input_output_32_bytes': raw_count_32,
    }
    return {
        'side': side, 'passed': all(checks.values()), 'checks': checks,
        'elf_sha256': hashlib.sha256(data).hexdigest(),
        'device_descriptor_address': hex(descriptor_address),
        'device_descriptor_hex': descriptor.hex(),
        'vid': f'{vid:04X}', 'pid': f'{pid:04X}', 'device_release_bcd': f'{release:04X}',
        'product_string': product, 'raw_report_descriptor_hex': raw.hex(),
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--left-elf', required=True, type=Path)
    parser.add_argument('--right-elf', required=True, type=Path)
    parser.add_argument('--tool-prefix', default='arm-none-eabi-')
    parser.add_argument('--result', type=Path, default=ROOT / 'usb_descriptor_validation.json')
    args = parser.parse_args()
    halves = [inspect(args.left_elf, args.tool_prefix, 'left', 0xA600),
              inspect(args.right_elf, args.tool_prefix, 'right', 0xA601)]
    report = {'passed': all(h['passed'] for h in halves), 'hardware_access': False,
              'method': 'DeviceDescriptor, ProductString and RawReport bytes from linked ELF load segments',
              'halves': halves, 'not_tested': ['USB enumeration on physical hardware']}
    args.result.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['passed'] else 1)

if __name__ == '__main__':
    main()
