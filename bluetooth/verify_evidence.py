#!/usr/bin/env python3
"""Read-only extraction of the constants used in the Alpha Bluetooth port.

This does not execute vendor code, run the updater, or access a device.
Run from any directory. It prints JSON; redirect it to retain the evidence.
"""
from pathlib import Path
import binascii
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parent.parent
BT = ROOT / 'static/alpha_513_V1.02.02.payload.dat'
LEFT = ROOT / 'static/alpha_MD600_Alpha_L_V1.02.06.payload.dat'
RIGHT = ROOT / 'static/alpha_MD600_Alpha_R_V1.02.00.payload.dat'

EXPECTED = {
    BT: '966c6573c0d3af4a3f117288f829c5b340f1d8f840869744e078057762a11202',
    LEFT: '8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213',
    RIGHT: '949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717',
}
images = {}
for path, expected in EXPECTED.items():
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f'Input mismatch: {path.name}: {actual}')
    images[path] = data

bt, left, right = images[BT], images[LEFT], images[RIGHT]


def region(image, base, address, size):
    return image[address - base:address - base + size]


def frame(payload):
    covered = struct.pack('<H', 0xa800 | len(payload)) + payload
    crc = binascii.crc_hqx(covered, 0)
    return struct.pack('<HH', crc, crc ^ 0xffff) + covered


magic, size = struct.unpack_from('<II', bt, 0x2004)
fwid = struct.unpack_from('<H', bt, 0x200c)[0]
variant, version = struct.unpack_from('<II', bt, 0x2010)
assert (magic, size, fwid, variant, version) == (
    0x51b1e5db, 0x1c000, 0x125, 113, 7003000)
app_sp, app_reset = struct.unpack_from('<II', bt, 0x1b000)
assert (app_sp, app_reset) == (0x20005fe0, 0x1c115)
uart = region(bt, 0x1000, 0x21366, 8)
assert uart == bytes.fromhex('ff 7f 00 03 14 12 00 00')
left_bt = region(left, 0x3200, 0xdf00, 8)
left_split = region(left, 0x3200, 0xdef8, 8)
right_split = region(right, 0x3200, 0xa8d8, 8)
assert left_bt == bytes.fromhex('10 00 b0 01 2f 40 01 01')
assert left_split == right_split == bytes.fromhex('10 00 b0 01 20 21 00 00')
config = region(left, 0x3200, 0xde8c, 32)
assert config == bytes.fromhex(
    '00 00 10 00 b8 0b 28 00 50 46 a0 00 7f ff ff ff '
    '4d 49 53 54 45 4c 00 00 00 00 00 00 00 00 00 00')
consumer = struct.unpack('<25H', region(bt, 0x1000, 0x2121c, 50))
crc_table = struct.unpack('<16H', region(bt, 0x1000, 0x21492, 32))
assert crc_table[:4] == (0, 0x1021, 0x2042, 0x3063)

output = {
    'scope': 'Static constants verified against exact official payload hashes; no hardware verification.',
    'inputs': {p.name: {'bytes': len(images[p]), 'sha256': EXPECTED[p]} for p in EXPECTED},
    'softdevice': {
        'info_file_offset': '0x2000', 'magic': hex(magic),
        'variant': variant, 'version_raw': version, 'version': '7.3.0',
        'firmware_id': hex(fwid), 'size_field': hex(size),
        'inferred_payload_load_address': '0x1000',
        'app_vector_real_address': '0x1c000',
        'app_sp': hex(app_sp), 'app_reset': hex(app_reset),
        'exact_soc': 'unconfirmed nRF52 part; S113 variant is not a chip ID',
    },
    'uart': {
        'nordic_config_address': '0x21366', 'nordic_config_hex': uart.hex(),
        'nordic_baud_register': hex((struct.unpack_from('<H', uart)[0] + 1) << 12),
        'nominal_baud_inference': 500000,
        'nordic_tx': 'P0.20', 'nordic_rx': 'P0.18', 'config_register': uart[2],
        'main_bt_config_address': '0xdf00', 'main_bt_config_hex': left_bt.hex(),
        'main_bt_peripheral_base': '0x40040000', 'main_bt_tx': 'PB15', 'main_bt_rx': 'PC0',
        'main_split_config_address': '0xdef8', 'main_split_config_hex': left_split.hex(),
        'right_matching_split_address': '0xa8d8',
    },
    'bridge_config': {'left_address': '0xde8c', 'hex': config.hex()},
    'consumer_map': {hex(0xec + i if i < 19 else 0x1b0 + i - 19): hex(usage)
                     for i, usage in enumerate(consumer)},
    'crc_nibble_table': [hex(x) for x in crc_table],
    'golden_frames_from_python_binascii': {
        'initial_config': frame(bytes.fromhex('7c310100') + config).hex(),
        'two_events': frame(bytes.fromhex('7c3502020480e180')).hex(),
    },
}
print(json.dumps(output, indent=2))
