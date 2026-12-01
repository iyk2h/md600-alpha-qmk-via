#!/usr/bin/env python3
"""MD600 Alpha USB installer for macOS. No Bluetooth-module or bootloader writes.

Transport is injectable so protocol/state tests do not open a USB device.
The stock IAP cannot read arbitrary application bytes. Verification uses both
its encoded-word sum and CRC-32; full application backup is available only
through this package's QMK maintenance endpoint.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import uuid
import zlib

ROOT = Path(__file__).resolve().parent.parent
APP_BASE = 0x3200
VERSION_BASE = 0x3000
FLASH_LIMIT = 0x10000
PAGE_SIZE = 0x200
QMK_VID = 0x4D41  # Local prototype identity; not a registered vendor allocation.
PROFILES = {
    "left": {"pid": 0x0511, "boot_pid": 0x1511, "qmk_pid": 0xA600,
             "signature": 0x04045200, "qmk_limit": 0xDC00},
    "right": {"pid": 0x0512, "boot_pid": 0x1512, "qmk_pid": 0xA601,
              "signature": 0x04046080, "qmk_limit": 0x10000},
}
STOCK_RECOVERY = {
    "left": ("stock-left-V1.02.06.bin", "8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213", "b41a20d29143db6ea0c14aca2843d8257e83aaed343688efcf0d0bb5ed732927"),
    "right": ("stock-right-V1.02.00.bin", "949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717", "89f81803c2d951e8455aa9380f0e0322fc876e27081d4569cf811d80206eb2e8"),
}
# Other official stock releases that a user can select for restoration.
# Each entry: image file, image SHA-256, version-page SHA-256, version-page file.
STOCK_ALTERNATIVES = {
    "left": {
        "V1.02.04": ("stock-left-V1.02.04.bin", "618ec2af08596d7b69e17521dd09eda9a84319def0d2e2675222aa9ea0f0cbd8",
                     "4f083f0815e11252c35783814a57cab33ddb8e1bf067eee67cedb3a4aa7bf7db", "stock-left-V1.02.04-version-page.bin"),
    },
}
XOR_KEY = struct.pack("<13I", 0xe7c29474, 0x79084b10, 0x53d54b0d,
    0xfc1e8f32, 0x48e81a9b, 0x773c808e, 0xb7483552, 0xd9cb8c76,
    0x2a8c8bc6, 0x0967ada8, 0xd4520f5c, 0xd0c3279d, 0xeac091c5)


class InstallerError(RuntimeError):
    pass


class HIDWriteError(InstallerError):
    """The output report did not reach the device completely."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def xor_image(data):
    if len(data) % 4:
        raise InstallerError("Firmware size must be a multiple of four bytes.")
    return bytes(value ^ XOR_KEY[i % 52] for i, value in enumerate(data))


def encoded_checksums(data):
    encoded = xor_image(data)
    return sum(v[0] for v in struct.iter_unpack("<I", encoded)) & 0xFFFFFFFF, zlib.crc32(encoded) & 0xFFFFFFFF


def validate_image(data, side, expected_sha256=None, purpose="qmk"):
    profile = PROFILES[side]
    limit = profile["qmk_limit"] if purpose == "qmk" else FLASH_LIMIT
    if not 0x1000 <= len(data) <= limit - APP_BASE or len(data) % 4:
        raise InstallerError("Image length/alignment is outside the selected application partition.")
    sp, reset = struct.unpack_from("<II", data)
    if not (0x20000000 < sp <= 0x20003FFC and sp % 8 == 0):
        raise InstallerError("Image has an invalid SRAM stack pointer.")
    if not (reset & 1 and APP_BASE <= (reset & ~1) < APP_BASE + len(data)):
        raise InstallerError("Image reset vector is outside its application.")
    if struct.unpack_from("<III", data, 0x9F8) != (profile["signature"], 0x34000001, 0x00020004):
        raise InstallerError("Image is not the expected MD600 Alpha half/header.")
    digest = sha256(data)
    if expected_sha256 and digest.lower() != expected_sha256.lower():
        raise InstallerError("Image SHA-256 differs from the supplied manifest.")
    return {"side": side, "bytes": len(data), "sha256": digest,
            "application_start": APP_BASE, "application_end": APP_BASE + len(data),
            "purpose": purpose}


def validate_version(data, side):
    if len(data) not in (180, 480, 512):
        raise InstallerError("Version-page backup must contain 180, 480 or 512 bytes.")
    magic = struct.unpack_from("<I", data, 0xB0)[0]
    count = magic >> 18
    if magic & 0x3FFFF != 0x5AA5 or not 1 <= count <= 14:
        raise InstallerError("Version-page boot-commit magic is invalid.")
    if any(struct.unpack_from("<I", data, 0x78 + 4 * i)[0] == 0xFFFFFFFF for i in range(count)):
        raise InstallerError("Version-page required metadata is erased.")
    vid, pid = struct.unpack_from("<HH", data, 0x90)
    if (vid, pid) != (0x04D9, PROFILES[side]["pid"]):
        raise InstallerError("Version-page metadata belongs to a different device/half.")
    return data


def parse_iap_info(data, side):
    if len(data) < 52:
        raise InstallerError("Short IAP information block.")
    p = PROFILES[side]
    vid, boot_pid = struct.unpack_from("<HH", data, 8)
    signature = struct.unpack_from("<I", data, 12)[0]
    offset, pages, page_size = struct.unpack_from("<HHH", data, 32)
    if (vid, boot_pid, signature) != (0x04D9, p["boot_pid"], p["signature"]):
        raise InstallerError("IAP identity/signature does not match the selected Alpha half.")
    if offset != PAGE_SIZE or page_size != PAGE_SIZE or pages * page_size < 0xCE00:
        raise InstallerError("Unrecognized IAP geometry; no write is permitted.")
    return {"vid": vid, "boot_pid": boot_pid, "signature": signature,
            "firmware_offset": offset, "firmware_pages": pages, "page_size": page_size,
            "model": data[38:48].split(b"\0", 1)[0].decode("ascii", "replace"),
            "raw_hex": data[:52].hex()}


class IAP:
    def __init__(self, transport):
        self.transport = transport

    def send(self, command, sub=0, payload=b""):
        if len(payload) > 60:
            raise InstallerError("Oversized IAP request.")
        packet = (struct.pack("<BBH", command, sub, 0) + payload).ljust(64, b"\0")
        self.transport.write(packet)

    def reply(self, command, sub, timeout_ms=3000):
        packet = self.transport.read(64, timeout_ms)
        if len(packet) != 64:
            raise InstallerError("Timed out or received a short IAP reply; update stopped.")
        actual, actual_sub, status = struct.unpack_from("<BBH", packet)
        if (actual, actual_sub, status) != (command, sub, 0):
            raise InstallerError(f"Unexpected IAP reply {actual:02x}/{actual_sub:02x}, status {status:04x}.")
        return packet[4:]

    def request(self, command, sub=0, payload=b"", timeout_ms=3000):
        self.send(command, sub, payload)
        return self.reply(command, sub, timeout_ms)

    def info(self, side):
        return parse_iap_info(self.request(0x12, 0), side)

    def mode(self):
        result = self.request(0x12, 2)[0]
        if result not in (0, 1):
            raise InstallerError("Unrecognized firmware mode.")
        return result

    def version(self, side):
        return validate_version(self.version_bytes(), side)

    def version_bytes(self):
        # Proved in the Alpha stock app. IAP capability must be probed before
        # relying on this command; some CYKB IAP revisions may not implement it.
        return b"".join(self.request(0x12, 0x20 + n) for n in range(8))

    def reset(self, bootloader):
        """Send a reset. Return False when the half dropped USB first.

        The half can reboot before macOS completes the output report. Then
        hidapi reports a short write. The caller must confirm the new mode by
        USB enumeration and must not assume that the reset occurred.
        """
        try:
            self.send(0x11, 0 if bootloader else 1)
        except HIDWriteError:
            return False
        return True

    def erase(self, offset, size):
        # Offsets are relative to 0x3000. This client never addresses IAP code.
        if offset < 0 or offset % PAGE_SIZE or size <= 0 or size % PAGE_SIZE or offset + size > 0xD000:
            raise InstallerError("Erase range is outside the allowed application/version region.")
        self.request(0x1D, 0, struct.pack("<II", offset, size), timeout_ms=20000)

    def write(self, offset, data):
        if offset < 0 or offset % 4 or len(data) % 4 or offset + len(data) > 0xD000:
            raise InstallerError("Write range is outside the allowed region.")
        if offset < 0x200 and offset + len(data) > 0x200:
            raise InstallerError("A write cannot cross the unencrypted version-page boundary.")
        self.request(0x1E, 1, struct.pack("<I", offset))
        actual = struct.unpack_from("<I", self.request(0x1E, 0, b"\xff" * 4))[0]
        if actual != offset:
            raise InstallerError("IAP address selection did not match.")
        for index in range(0, len(data), 52):
            block = data[index:index + 52]
            # Application writes use a fresh 52-byte RC4-derived stream per packet.
            encoded = xor_image(block) if offset >= 0x200 else block
            self.send(0x1F, len(block), encoded)
            actual = struct.unpack_from("<I", self.reply(0x1E, 2))[0]
            if actual != offset + index + len(block):
                raise InstallerError("IAP write address acknowledgment did not match; do not retry this packet.")

    def verify(self, image):
        expected_sum, expected_crc = encoded_checksums(image)
        payload = struct.pack("<II", 0x200, len(image))
        actual_sum = struct.unpack_from("<I", self.request(0x1D, 1, payload))[0]
        actual_crc = struct.unpack_from("<I", self.request(0x1D, 2, payload))[0]
        if (actual_sum, actual_crc) != (expected_sum, expected_crc):
            raise InstallerError("Device-side application sum/CRC verification failed. Version page remains erased.")
        return {"method": "device-side encoded word sum and CRC-32",
                "sum": f"{actual_sum:08x}", "crc32": f"{actual_crc:08x}"}


class Maintenance:
    def __init__(self, transport):
        self.transport = transport
        self.sequence = 0

    def request(self, command, argument=0, count=0):
        self.sequence = (self.sequence + 1) & 255
        packet = bytearray(32)
        packet[:3] = bytes((0xFE, command, self.sequence))
        struct.pack_into("<I", packet, 4, argument)
        packet[8] = count
        self.transport.write(bytes(packet))
        response = self.transport.read(32, 3000)
        if len(response) != 32 or response[:3] != packet[:3] or response[3] != 0:
            raise InstallerError("QMK maintenance response failed. Close VIA and retry a read-only check.")
        return response[4:]

    def info(self, side):
        data = self.request(1)
        if data[:4] != b"ALPH" or data[4] != 1 or data[5] != (0 if side == "left" else 1) or data[6] != 32:
            raise InstallerError("This is not a compatible Alpha maintenance interface.")
        signature, base, limit, version, ids = struct.unpack_from("<5I", data, 8)
        if signature != PROFILES[side]["signature"] or base != APP_BASE or ids != (PROFILES[side]["boot_pid"] << 16 | 0x04D9):
            raise InstallerError("QMK maintenance identity mismatch.")
        return {"protocol": 1, "side": side, "signature": signature, "application_limit": limit, "package_generation": version}

    def read_range(self, command, address, length):
        return b"".join(self.request(command, address + n, min(28, length - n))[:min(28, length - n)]
                        for n in range(0, length, 28))

    def version(self, side):
        return validate_version(self.read_range(2, 0, 512), side)

    def iap_info(self, side):
        return parse_iap_info(self.read_range(5, 0, 52), side)

    def reboot(self):
        self.request(4, 0xB00710AD)

    def status(self):
        data = self.request(6)
        flags = data[0]
        return {"eeprom_flags":flags, "eeprom_ready":bool(flags & 1),
                "eeprom_dirty":bool(flags & 2), "eeprom_valid_snapshot":bool(flags & 4),
                "eeprom_error_flag":bool(flags & 0x80), "eeprom_error_code":data[1],
                "reboot_pending":bool(data[2]), "maintenance_error":data[3],
                "journal_start":struct.unpack_from("<I",data,4)[0],
                "journal_end_exclusive":struct.unpack_from("<I",data,8)[0],
                "journal_commits":struct.unpack_from("<I",data,12)[0],
                "left_diagnostics_available":data[19] == 1,
                "battery_estimate_valid":bool(data[16]) if data[19] == 1 else None,
                "battery_percent":data[17] if data[19] == 1 and data[16] else None,
                "idle_active":bool(data[18]) if data[19] == 1 else None,
                "battery_adc_raw":struct.unpack_from("<I",data,20)[0] if data[19] == 1 else None,
                "battery_adc_errors":struct.unpack_from("<I",data,24)[0] if data[19] == 1 else None}


def program_application(iap, side, image, version, progress=lambda event: None):
    """Destructive phase, called only after identity, image, backup and confirmation.

    No packet is blindly retried after an ambiguous failure. Invalidate the
    version page first; commit it last. Never reset into unverified code.
    """
    validate_image(image, side, purpose="restore")
    validate_version(version, side)
    identity = iap.info(side)
    if iap.mode() != 0:
        raise InstallerError("Programming is allowed only in confirmed IAP mode.")
    try:
        iap.version_bytes()
        version_readback_supported = True
        version_readback_unavailable_reason = None
    except HIDWriteError:
        raise
    except InstallerError as exc:
        version_readback_supported = False
        version_readback_unavailable_reason = str(exc)
    # A late/unknown reply after the read-only probe must not be mistaken for
    # an erase response. Require a fresh, correctly framed mode response.
    if iap.mode() != 0:
        raise InstallerError("IAP mode could not be re-confirmed after the version-read probe.")
    span = (len(image) + PAGE_SIZE - 1) // PAGE_SIZE * PAGE_SIZE
    if span + 0x200 > min(identity["firmware_pages"] * PAGE_SIZE + 0x200, 0xD000):
        raise InstallerError("Image does not fit the device-reported geometry.")
    progress("invalidating_version_page")
    iap.erase(0, PAGE_SIZE)
    progress("erasing_application")
    iap.erase(0x200, span)
    progress("writing_application")
    iap.write(0x200, image)
    progress("verifying_application")
    result = iap.verify(image)
    progress("committing_version_page")
    # Make the four-byte boot-commit word the final write, including when a
    # 480/512-byte snapshot contains extra metadata after the known template.
    iap.write(0, version[:0xB0])
    if len(version) > 0xB4:
        iap.write(0xB4, version[0xB4:])
    iap.write(0xB0, version[0xB0:0xB4])
    result["version_commit"] = "all write addresses acknowledged"
    if version_readback_supported:
        progress("verifying_version_page")
        actual = iap.version_bytes()
        verified_bytes = min(len(version), len(actual))
        if actual[:verified_bytes] != version[:verified_bytes]:
            raise InstallerError("IAP version-page readback differs after commit; application start was not requested.")
        result["version_readback"] = {"supported":True,"verified_bytes":verified_bytes,
                                      "unread_tail_bytes":max(0,len(version)-verified_bytes)}
    else:
        result["version_readback"] = {"supported":False,"verified_bytes":0,
                                      "reason":version_readback_unavailable_reason,
                                      "next_check":"post-boot app version read required before complete"}
    result["application_readback_available"] = False
    progress("application_verified_in_iap")
    return result


class HIDTransport:
    def __init__(self, info):
        if sys.platform != "darwin":
            raise InstallerError("Physical USB access is supported only on macOS; tests use a simulated transport.")
        try:
            import hid
        except ImportError as exc:
            raise InstallerError("Run Install Dependencies.command first (Python 3.9–3.14 required).") from exc
        self.device = hid.device()
        try:
            self.device.open_path(info["path"])
        except Exception as exc:
            raise InstallerError("Cannot open the selected HID interface. Close VIA/vendor software; check macOS Input Monitoring permission if access was denied.") from exc

    def write(self, packet):
        written = self.device.write(b"\0" + packet)
        if written not in (len(packet), len(packet) + 1):
            raise HIDWriteError("Short HID write; update stopped.")

    def read(self, length, timeout_ms):
        return bytes(self.device.read(length, timeout_ms))

    def close(self):
        self.device.close()


def filter_devices(items):
    """Pure descriptor filter. Never match the Nordic module (PID1513)."""
    output = []
    for item in items:
        vid, pid = item.get("vendor_id"), item.get("product_id")
        for side, profile in PROFILES.items():
            if vid == 0x04D9 and pid in (profile["pid"], profile["boot_pid"]) and item.get("usage_page") == 0xFF00 and item.get("usage") in (1, 2):
                output.append({**item, "side": side, "kind": "iap" if pid == profile["boot_pid"] else "stock"})
            elif vid == QMK_VID and pid == profile["qmk_pid"] and item.get("usage_page") == 0xFF60 and item.get("usage") == 0x61:
                output.append({**item, "side": side, "kind": "qmk"})
    return output


def devices():
    if sys.platform != "darwin":
        raise InstallerError("Device discovery runs on macOS. No USB device was opened.")
    try:
        import hid
    except ImportError as exc:
        raise InstallerError("Run Install Dependencies.command first.") from exc
    return filter_devices(hid.enumerate())


def select_device(side, wanted_kind=None):
    candidates = [x for x in devices() if x["side"] == side and (wanted_kind is None or x["kind"] == wanted_kind)]
    if len(candidates) != 1:
        raise InstallerError(f"Expected exactly one {side} Alpha interface, found {len(candidates)}. Connect only the selected half directly by USB.")
    return candidates[0]


def serializable_device(info):
    return {k: (v.hex() if isinstance(v, bytes) else v) for k, v in info.items()}


def check_serial_if_available(previous, current):
    old = previous.get("serial_number")
    new = current.get("serial_number")
    if old and new and old != new:
        raise InstallerError("USB serial changed after re-enumeration. No write is permitted.")
    return bool(old and new)


def data_directory():
    return Path.home()/"Library/Application Support/MD600 Alpha"


def stock_recovery_entry(side, stock_version=None):
    if stock_version is None:
        return (*STOCK_RECOVERY[side], f"stock-{side}-version-page.bin")
    try:
        return STOCK_ALTERNATIVES[side][stock_version]
    except KeyError as exc:
        raise InstallerError(f"No verified {stock_version} stock image exists for the {side} half.") from exc


def prepare_hint(stock_version):
    if stock_version == "V1.02.04":
        return "run prepare_stock.py --left-v1.02.04 or select V1.02.04 in menu item 6."
    return "run prepare_stock.py or choose menu item 3."


def require_stock_recovery(directory, side, stock_version=None):
    directory = Path(directory or data_directory()/"stock-recovery")
    name, image_digest, version_digest, version_name = stock_recovery_entry(side, stock_version)
    try:
        image = (directory/name).read_bytes()
        version = (directory/version_name).read_bytes()
    except OSError as exc:
        raise InstallerError("Prepare the official recovery files first: " + prepare_hint(stock_version)) from exc
    if sha256(image) != image_digest or sha256(version) != version_digest:
        raise InstallerError("Official recovery files failed SHA-256 validation. Prepare them again: " + prepare_hint(stock_version))
    validate_image(image, side, image_digest, "restore")
    validate_version(version, side)
    return version


def create_backup(info, directory=None):
    side = info["side"]
    directory = directory or data_directory()/"backups"/(dt.datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+side+"-"+uuid.uuid4().hex[:6])
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    transport = HIDTransport(info)
    try:
        if info["kind"] == "qmk":
            qmk = Maintenance(transport)
            qmk_info = qmk.info(side)
            identity = qmk.iap_info(side)
            version = qmk.version(side)
            application = qmk.read_range(3, APP_BASE, FLASH_LIMIT - APP_BASE)
            (directory/"application-region.bin").write_bytes(application)
            app_digest = sha256(application)
        else:
            iap = IAP(transport)
            identity = iap.info(side)
            version = iap.version(side)
            app_digest, qmk_info = None, None
        (directory/"version-page.bin").write_bytes(version)
        record = {"format": 1, "side": side, "device": serializable_device(info), "identity": identity,
                  "version_bytes": len(version), "version_sha256": sha256(version),
                  "application_region_sha256": app_digest, "qmk": qmk_info,
                  "bootloader_binary_backed_up": False,
                  "original_version_backed_up": True,
                  "application_region_backup_available": info["kind"] == "qmk"}
        (directory/"backup.json").write_text(json.dumps(record, indent=2, ensure_ascii=False)+"\n")
        return directory, record
    except BaseException:
        (directory/"INCOMPLETE.txt").write_text("Backup did not complete. Do not use this directory as a recovery source.\n")
        raise
    finally:
        transport.close()


def load_backup(directory, side, current_identity=None):
    directory = Path(directory)
    if (directory/"INCOMPLETE.txt").exists():
        raise InstallerError("Selected backup is incomplete.")
    record = json.loads((directory/"backup.json").read_text())
    version = (directory/"version-page.bin").read_bytes()
    if record.get("format") != 1 or record.get("side") != side or sha256(version) != record.get("version_sha256"):
        raise InstallerError("Backup identity or version checksum is invalid.")
    if current_identity and record["identity"]["raw_hex"] != current_identity["raw_hex"]:
        raise InstallerError("Backup IAP information differs from this device.")
    return validate_version(version, side), record


def recovery_record(info, version):
    """An IAP with erased metadata can use the verified vendor template.

    This is a recovery record, not a claim that original metadata was backed up.
    """
    side = info["side"]
    directory = data_directory()/"backups"/(dt.datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+side+"-recovery-"+uuid.uuid4().hex[:6])
    transport = HIDTransport(info)
    try:
        iap = IAP(transport)
        identity = iap.info(side)
        if iap.mode() != 0:
            raise InstallerError("Recovery record requires confirmed IAP mode.")
    finally:
        transport.close()
    directory.mkdir(parents=True, exist_ok=False)
    (directory/"version-page.bin").write_bytes(version)
    record = {"format":1,"side":side,"device":serializable_device(info),"identity":identity,
              "version_bytes":len(version),"version_sha256":sha256(version),
              "version_source":"verified official recovery template",
              "original_version_backed_up":False,"bootloader_binary_backed_up":False,
              "application_region_backup_available":False,"application_region_sha256":None,"qmk":None}
    (directory/"backup.json").write_text(json.dumps(record,indent=2)+"\n")
    return directory, record


def enter_iap(info):
    side = info["side"]
    if info["kind"] == "iap":
        return info
    transport = HIDTransport(info)
    try:
        if info["kind"] == "qmk":
            qmk = Maintenance(transport)
            qmk.info(side)
            qmk.reboot()
        else:
            iap = IAP(transport)
            iap.info(side)
            if not iap.reset(True):
                print("The reset reply did not complete. Waiting for IAP mode.", flush=True)
    finally:
        transport.close()
    # Bounded reconnect wait; no erase/write is attempted if enumeration fails.
    return wait_single_interface(side, ("iap",), info,
        "IAP did not appear as the only interface of this half. No firmware was erased. Keep the saved backup and inspect the device state.")


def install(args):
    image = args.firmware.read_bytes()
    details = validate_image(image, args.side, args.sha256, args.purpose)
    if args.stock_version is not None and args.purpose != "restore":
        raise InstallerError("--stock-version applies only to stock restoration.")
    stock_version = args.stock_version if args.purpose == "restore" else None
    official_version = require_stock_recovery(args.recovery_dir, args.side, stock_version)
    if args.purpose == "restore" and details["sha256"] != stock_recovery_entry(args.side, stock_version)[1]:
        raise InstallerError("Stock restoration accepts only the verified official Alpha application.")
    info = select_device(args.side)
    if args.backup:
        version, record = load_backup(args.backup, args.side)
        backup_dir = args.backup
    elif args.purpose == "restore" and info["kind"] == "iap":
        backup_dir, record = recovery_record(info, official_version)
        version = official_version
    else:
        backup_dir, record = create_backup(info)
        version, _ = load_backup(backup_dir, args.side)
    if args.purpose == "restore":
        version = official_version
    if args.version_page:
        version = validate_version(args.version_page.read_bytes(), args.side)
        if args.purpose == "restore" and version != official_version:
            raise InstallerError("Official stock restoration requires its matching verified version template.")
    phrase = "INSTALL "+args.side.upper()+" "+details["sha256"][:8]
    print(json.dumps({"image": details, "device": serializable_device(info), "backup": str(backup_dir)}, indent=2, ensure_ascii=False))
    print("Bootloader (<0x3000) and Nordic1513 are excluded. Application + version page will change.")
    response = args.confirm if args.confirm is not None else input(f"계속하려면 정확히 입력하세요: {phrase}\n> ")
    if response != phrase:
        raise InstallerError("Confirmation did not match; nothing was erased.")
    boot = enter_iap(info)
    transport = HIDTransport(boot)
    log_path = Path(backup_dir)/("install-"+dt.datetime.now().strftime("%H%M%S")+".json")
    log = {"image": details, "events": [], "complete": False, "backup": str(backup_dir)}
    def progress(event):
        print(event, flush=True)
        log["events"].append(event)
        log_path.write_text(json.dumps(log, indent=2)+"\n")
    try:
        iap = IAP(transport)
        identity = iap.info(args.side)
        # Match the model/profile information captured before changing mode.
        # This flash block is not known to be unit-unique. Serial is compared
        # when both modes expose one; the user must connect only one half.
        if identity["raw_hex"] != record["identity"]["raw_hex"]:
            raise InstallerError("IAP identity changed after reboot; nothing was erased.")
        log["serial_compared"] = check_serial_if_available(record["device"], boot)
        log["verification"] = program_application(iap, args.side, image, version, progress)
        if args.reboot:
            log["application_start_requested"] = True
            log["application_start_write_complete"] = iap.reset(False)
            if args.purpose == "qmk":
                transport.close()
                transport = None
                log["readback"] = verify_qmk_readback(args.side, image, version, boot)
                print("QMK application readback matches. Confirm physical key input and Bluetooth on the keyboard.")
            else:
                transport.close()
                transport = None
                log["readback"] = verify_stock_version(args.side, version, boot)
                print("Stock version metadata readback matches. Stock firmware has no full application-readback command.")
            log["complete"] = True
        else:
            log["complete"] = log["verification"]["version_readback"]["supported"]
            print("App checksums passed; device remains in IAP. Version readback: "+("verified" if log["complete"] else "unavailable in IAP; post-boot verification still pending"))
        log_path.write_text(json.dumps(log, indent=2)+"\n")
    except BaseException as exc:
        log["error"] = str(exc)
        log_path.write_text(json.dumps(log, indent=2)+"\n")
        print(f"Stopped. Do not assume the application is usable. Recovery record: {log_path}", file=sys.stderr)
        raise
    finally:
        if transport is not None:
            transport.close()


def wait_single_interface(side, kinds, previous, message):
    """Wait until this half shows exactly one interface, in one of kinds.

    A reset reply can be lost. Then only enumeration shows the new mode.
    The old interface must be gone, so that a second connected half of the
    same side cannot be taken for the selected one.
    """
    for _ in range(40):
        time.sleep(0.25)
        same_side = [x for x in devices() if x["side"] == side]
        if len(same_side) == 1 and same_side[0]["kind"] in kinds:
            if previous:
                check_serial_if_available(previous, same_side[0])
            return same_side[0]
    raise InstallerError(message)


def wait_started_application(side, previous=None):
    """Wait until the half leaves IAP and shows a stock or QMK application."""
    return wait_single_interface(side, ("stock", "qmk"), previous,
        "The application did not appear as the only interface of this half. The half can still be in IAP mode.")


def wait_application(side, kind, previous=None):
    return wait_single_interface(side, (kind,), previous,
        "IAP checksum passed, but the application did not appear as the only interface of this half. Keep the recovery record; hardware operation is not confirmed.")


def verify_qmk_readback(side, image, version, previous=None):
    selected = wait_application(side, "qmk", previous)
    transport = HIDTransport(selected)
    try:
        qmk = Maintenance(transport)
        qmk.info(side)
        actual = qmk.read_range(3, APP_BASE, len(image))
        if actual != image:
            raise InstallerError("QMK application readback differs from the installed image.")
        actual_version = qmk.version(side)
        if actual_version[:len(version)] != version:
            raise InstallerError("QMK version metadata readback differs from the committed version page.")
        return {"method":"QMK maintenance exact byte comparison and SHA-256", "bytes":len(actual),"sha256":sha256(actual),"version_match":True}
    finally:
        transport.close()


def verify_stock_version(side, version, previous=None):
    selected = wait_application(side,"stock",previous)
    transport = HIDTransport(selected)
    try:
        stock = IAP(transport)
        stock.info(side)
        if stock.mode() != 1:
            raise InstallerError("Stock application mode was not confirmed after reboot.")
        actual = stock.version(side)
        count = min(len(version),len(actual))
        if actual[:count] != version[:count]:
            raise InstallerError("Stock version-page readback differs after reboot.")
        return {"method":"stock application version metadata byte comparison", "version_verified_bytes":count,
                "application_readback_available":False}
    finally:
        transport.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="Read-only enumeration of supported Alpha interfaces")
    for command in ("info", "backup", "reboot"):
        p = sub.add_parser(command)
        p.add_argument("--side", choices=PROFILES, required=True)
        if command == "backup": p.add_argument("--output", type=Path)
        if command == "reboot": p.add_argument("--bootloader", action="store_true")
    p = sub.add_parser("install", help="Backup, enter IAP, write and checksum-verify an application")
    p.add_argument("--side", choices=PROFILES, required=True)
    p.add_argument("--firmware", type=Path, required=True)
    p.add_argument("--sha256")
    p.add_argument("--purpose", choices=("qmk", "restore"), default="qmk")
    p.add_argument("--backup", type=Path, help="Existing completed backup, required if version metadata is already erased")
    p.add_argument("--recovery-dir", type=Path, help="Directory prepared by prepare_stock.py")
    p.add_argument("--stock-version", help="Restore another verified stock release, for example V1.02.04 on the left half")
    p.add_argument("--version-page", type=Path, help="Validated matching vendor template for stock restoration")
    p.add_argument("--confirm", help="Exact printed INSTALL SIDE hash-prefix phrase; otherwise asks interactively")
    p.add_argument("--reboot", action="store_true", help="Request app boot only after verified installation")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            print(json.dumps([serializable_device(x) for x in devices()], indent=2, ensure_ascii=False))
        elif args.command == "install":
            install(args)
        elif args.command == "backup":
            path, record = create_backup(select_device(args.side), args.output)
            print(json.dumps({"path":str(path), "backup":record}, indent=2, ensure_ascii=False))
        elif args.command == "reboot":
            info = select_device(args.side)
            if args.bootloader: enter_iap(info)
            else:
                if info["kind"] != "iap": raise InstallerError("Application-start command requires IAP mode.")
                t = HIDTransport(info)
                try:
                    iap = IAP(t); iap.info(args.side); iap.reset(False)
                finally: t.close()
                started = wait_started_application(args.side, info)
                print(json.dumps(serializable_device(started), indent=2, ensure_ascii=False))
        elif args.command == "info":
            info = select_device(args.side); t = HIDTransport(info)
            try:
                if info["kind"] == "qmk":
                    qmk = Maintenance(t)
                    result = {"qmk":qmk.info(args.side),"iap":qmk.iap_info(args.side),"status":qmk.status()}
                else:
                    iap = IAP(t); result = {"iap":iap.info(args.side),"mode":iap.mode()}
                print(json.dumps(result, indent=2))
            finally: t.close()
    except (InstallerError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print("오류: "+str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
