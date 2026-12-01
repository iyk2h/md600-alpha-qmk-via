#!/usr/bin/env python3
"""Check generated application bytes and Intel HEX placement; no device I/O."""
from pathlib import Path
import hashlib
import json
from build import verify_application

ROOT = Path(__file__).resolve().parent

def main():
    folder = ROOT/"experimental_binaries"
    manifest = json.loads((folder/"build_manifest.json").read_text())
    checks = {"physical_hardware_test":False, "images":{}}
    for side in ("left", "right"):
        binary = folder/f"md600_alpha_{side}_EXPERIMENTAL.bin"
        actual = verify_application(binary, side)
        assert actual == manifest["images"][side], (side,"manifest mismatch")
        data = binary.read_bytes()
        hexfile = folder/f"md600_alpha_{side}_EXPERIMENTAL.hex"
        base, eof, count = 0, False, 0
        for line in hexfile.read_text().splitlines():
            assert not eof, "HEX has records after EOF"
            assert line.startswith(":")
            record = bytes.fromhex(line[1:])
            assert len(record) == record[0]+5 and sum(record)%256 == 0
            size, address, kind = record[0], int.from_bytes(record[1:3],"big"), record[3]
            payload = record[4:-1]
            if kind == 0:
                address += base
                assert 0x3200 <= address and address+size <= 0x3200+len(data)
                assert data[address-0x3200:address-0x3200+size] == payload
                count += size
            elif kind == 1:
                assert size == 0
                eof = True
            elif kind == 2:
                assert size == 2
                base = int.from_bytes(payload,"big") << 4
            elif kind == 4:
                assert size == 2
                base = int.from_bytes(payload,"big") << 16
            elif kind == 3:
                assert size == 4
                start = (int.from_bytes(payload[:2],"big") << 4) + int.from_bytes(payload[2:],"big")
                assert 0x3200 <= (start & ~1) < 0x10000
            elif kind == 5:
                assert size == 4
                assert 0x3200 <= (int.from_bytes(payload,"big") & ~1) < 0x10000
            else:
                raise AssertionError(f"unsupported HEX record type {kind}")
        assert eof
        checks["images"][side] = {"passed":True,"binary_sha256":actual["sha256"],
            "hex_sha256":hashlib.sha256(hexfile.read_bytes()).hexdigest(),
            "hex_data_bytes":count,"bin_bytes_including_gaps":len(data),
            "no_data_below_application":True,"no_data_above_64k":True}
    (ROOT/"artifact_validation.json").write_text(json.dumps(checks,indent=2)+"\n")
    print(json.dumps(checks,indent=2))

if __name__ == "__main__":
    main()
