"""Deterministic transport tests. Never open a physical USB device."""
import importlib.util
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

SOFTWARE = Path(__file__).resolve().parents[1]/"software"
sys.path.insert(0, str(SOFTWARE))
import alpha_installer as client
import prepare_stock


def make_image(side="left", length=0x1800):
    image = bytearray((i * 17 + 31) & 255 for i in range(length))
    struct.pack_into("<II", image, 0, 0x20003FE0, 0x3CE1)
    struct.pack_into("<III", image, 0x9F8, client.PROFILES[side]["signature"], 0x34000001, 0x00020004)
    return bytes(image)


def make_version(side="left", length=480):
    data = bytearray(b"\xff" * length)
    struct.pack_into("<I", data, 0, 26)
    data[4:20] = "V1.02.06".encode("utf-16le")
    words = (0x800004, 0x20006, 0x1AA, 0xEFFFFFFF, 1, 0, client.PROFILES[side]["pid"] << 16 | 0x04D9)
    struct.pack_into("<7I", data, 0x78, *words)
    struct.pack_into("<I", data, 0xB0, 0x001C5AA5)
    return bytes(data)


def make_info(side="left"):
    data = bytearray(b"\xff" * 52)
    struct.pack_into("<IIHHI", data, 0, 4, 0, 0x04D9, client.PROFILES[side]["boot_pid"], client.PROFILES[side]["signature"])
    struct.pack_into("<HHH", data, 32, 0x200, 0x67, 0x200)
    data[38:48] = b"KB0511\0\0\0\0" if side == "left" else b"KB0512\0\0\0\0"
    return bytes(data)


class SimulatedIAP:
    def __init__(self, side="left", fault=None):
        self.side, self.fault = side, fault
        self.flash = bytearray(b"\x69" * 0x10000)
        self.flash[0x3000:0x31E0] = make_version(side)
        self.address = 0
        self.response = b""
        self.operations = []
        self.write_packets = 0
        self.resets = []

    def reply(self, command, sub, data=b"", status=0):
        self.response = (struct.pack("<BBH", command, sub, status) + data).ljust(64, b"\0")

    def write(self, packet):
        if len(packet) != 64:
            raise AssertionError("Unexpected report size")
        command, sub, reserved = struct.unpack_from("<BBH", packet)
        assert reserved == 0
        data = packet[4:]
        self.operations.append((command, sub, data))
        if command == 0x12:
            if sub == 0:
                self.reply(command, sub, make_info(self.side))
            elif sub == 2:
                self.reply(command, sub, b"\0")
            elif 0x20 <= sub <= 0x27:
                offset = 0x3000 + (sub - 0x20) * 60
                if self.fault == "short_version_probe":
                    raise client.HIDWriteError("Short HID write; update stopped.")
                if self.fault == "version_unsupported":
                    self.reply(command, sub, status=0xAAFF)
                else:
                    self.reply(command, sub, self.flash[offset:offset + 60])
            else:
                raise AssertionError("Unsupported read")
        elif command == 0x1D:
            offset, size = struct.unpack_from("<II", data)
            absolute = 0x3000 + offset
            assert absolute >= 0x3000 and absolute + size <= 0x10000
            if sub == 0:
                self.flash[absolute:absolute + size] = b"\xff" * size
                self.reply(command, sub)
                if self.fault == "erase_timeout":
                    self.response = b""
            else:
                image = bytes(self.flash[absolute:absolute + size])
                total, crc = client.encoded_checksums(image)
                value = total if sub == 1 else crc
                if self.fault == "bad_crc" and sub == 2:
                    value ^= 1
                self.reply(command, sub, struct.pack("<I", value))
        elif command == 0x1E:
            if sub == 1:
                self.address = struct.unpack_from("<I", data)[0]
            self.reply(command, sub, struct.pack("<I", self.address))
        elif command == 0x1F:
            assert 0 < sub <= 52 and sub % 4 == 0
            self.write_packets += 1
            if self.fault == "short_data_write" and self.write_packets == 2:
                raise client.HIDWriteError("Short HID write; update stopped.")
            absolute = 0x3000 + self.address
            decoded = client.xor_image(data[:sub]) if self.address >= 0x200 else data[:sub]
            assert absolute >= 0x3000 and absolute + sub <= 0x10000
            assert all((old & new) == new for old, new in zip(self.flash[absolute:absolute + sub], decoded))
            self.flash[absolute:absolute + sub] = decoded
            if self.fault == "bad_commit" and absolute == 0x30B0 and sub == 4:
                self.flash[absolute] &= 0xFE
            self.address += sub
            ack = self.address + (4 if self.fault == "bad_address" else 0)
            self.reply(0x1E, 2, struct.pack("<I", ack))
            if self.fault == "write_timeout" and self.write_packets == 3:
                self.response = b""  # data reached flash, ACK did not reach host
        elif command == 0x11:
            self.resets.append(sub)
            if self.fault == "reset_disconnect":
                # The half reboots before the host completes the report.
                raise client.HIDWriteError("Short HID write; update stopped.")
        else:
            raise AssertionError(f"Unknown command {command:#x}")

    def read(self, length, timeout):
        response, self.response = self.response, b""
        return response


class InstallerTests(unittest.TestCase):
    def test_success_commit_last_and_preserve_bootloader_journal(self):
        transport = SimulatedIAP()
        image, version = make_image(), make_version()
        result = client.program_application(client.IAP(transport), "left", image, version)
        self.assertEqual(bytes(transport.flash[0x3200:0x3200 + len(image)]), image)
        self.assertEqual(bytes(transport.flash[0x3000:0x3000 + len(version)]), version)
        self.assertEqual(bytes(transport.flash[:0x3000]), b"\x69" * 0x3000)
        self.assertEqual(bytes(transport.flash[0xDC00:0xF000]), b"\x69" * 0x1400)
        writes = [x for x in transport.operations if x[0] == 0x1F]
        self.assertEqual(writes[-1][1:2], (4,))
        self.assertEqual(writes[-1][2][:4], version[0xB0:0xB4])
        self.assertFalse(result["application_readback_available"])
        self.assertEqual(transport.resets, [])

    def test_wrong_device_aborts_before_erase(self):
        transport = SimulatedIAP("right")
        with self.assertRaises(client.InstallerError):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        self.assertFalse(any(op[0] in (0x1D, 0x1F) for op in transport.operations))

    def test_bad_image_checks_and_checksum(self):
        image = make_image()
        for side, data, digest in (("right", image, None), ("left", b"\0" * 0x1800, None), ("left", image, "0" * 64)):
            with self.subTest(side=side, digest=digest):
                with self.assertRaises(client.InstallerError):
                    client.validate_image(data, side, digest)

    def test_crc_failure_never_commits_or_resets(self):
        transport = SimulatedIAP(fault="bad_crc")
        with self.assertRaisesRegex(client.InstallerError, "verification failed"):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        self.assertEqual(transport.flash[0x3000:0x3200], b"\xff" * 512)
        self.assertEqual(transport.resets, [])

    def test_interrupted_write_is_not_retried(self):
        transport = SimulatedIAP(fault="write_timeout")
        with self.assertRaises(client.InstallerError):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        self.assertEqual(transport.write_packets, 3)
        self.assertEqual(transport.flash[0x30B0:0x30B4], b"\xff" * 4)
        self.assertEqual(transport.resets, [])

    def test_short_data_write_still_stops_before_commit(self):
        transport = SimulatedIAP(fault="short_data_write")
        with self.assertRaises(client.HIDWriteError):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        self.assertEqual(transport.flash[0x30B0:0x30B4], b"\xff" * 4)
        self.assertEqual(transport.resets, [])

    def test_reset_disconnect_is_reported_not_raised(self):
        transport = SimulatedIAP(fault="reset_disconnect")
        self.assertFalse(client.IAP(transport).reset(True))
        self.assertEqual(transport.resets, [0])
        self.assertTrue(client.IAP(SimulatedIAP()).reset(False))

    def test_enter_iap_waits_after_reset_disconnect(self):
        transport = SimulatedIAP(fault="reset_disconnect")
        transport.close = lambda: None
        stock = {"side":"left","kind":"stock","serial_number":""}
        boot = {"side":"left","kind":"iap","serial_number":""}
        with patch.object(client,"HIDTransport",return_value=transport), \
             patch.object(client,"devices",return_value=[boot]), patch.object(client.time,"sleep"):
            self.assertEqual(client.enter_iap(stock), boot)
        self.assertEqual(transport.resets, [0])

    def test_enter_iap_fails_when_iap_never_appears(self):
        transport = SimulatedIAP(fault="reset_disconnect")
        transport.close = lambda: None
        stock = {"side":"left","kind":"stock","serial_number":""}
        with patch.object(client,"HIDTransport",return_value=transport), \
             patch.object(client,"devices",return_value=[stock]), patch.object(client.time,"sleep"):
            with self.assertRaisesRegex(client.InstallerError,"No firmware was erased"):
                client.enter_iap(stock)

    def test_reset_disconnect_never_selects_another_half_of_the_same_side(self):
        transport = SimulatedIAP(fault="reset_disconnect")
        transport.close = lambda: None
        stock = {"side":"left","kind":"stock","serial_number":""}
        other = {"side":"left","kind":"iap","serial_number":""}
        with patch.object(client,"HIDTransport",return_value=transport), \
             patch.object(client,"devices",return_value=[stock, other]), patch.object(client.time,"sleep"):
            with self.assertRaisesRegex(client.InstallerError,"only interface"):
                client.enter_iap(stock)
        with patch.object(client,"devices",return_value=[other, {"side":"left","kind":"stock"}]), patch.object(client.time,"sleep"):
            with self.assertRaisesRegex(client.InstallerError,"only interface"):
                client.wait_application("left","stock")

    def test_application_start_checks_the_serial(self):
        started = {"side":"left","kind":"stock","serial_number":"B"}
        with patch.object(client,"devices",return_value=[started]), patch.object(client.time,"sleep"):
            with self.assertRaisesRegex(client.InstallerError,"serial changed"):
                client.wait_started_application("left", {"serial_number":"A"})

    def test_short_write_on_version_probe_stops_before_erase(self):
        transport = SimulatedIAP(fault="short_version_probe")
        with self.assertRaises(client.HIDWriteError):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        self.assertFalse([x for x in transport.operations if x[0] == 0x1D and x[1] == 0])
        self.assertEqual(transport.resets, [])

    def test_application_start_is_confirmed_by_enumeration(self):
        app = {"side":"left","kind":"stock"}
        with patch.object(client,"devices",return_value=[app]), patch.object(client.time,"sleep"):
            self.assertEqual(client.wait_started_application("left"), app)
        with patch.object(client,"devices",return_value=[{"side":"left","kind":"iap"}]), patch.object(client.time,"sleep"):
            with self.assertRaisesRegex(client.InstallerError,"still be in IAP"):
                client.wait_started_application("left")

    def test_erase_timeout_stops_before_application_erase(self):
        transport = SimulatedIAP(fault="erase_timeout")
        with self.assertRaises(client.InstallerError):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        erases = [op for op in transport.operations if op[:2] == (0x1D, 0)]
        self.assertEqual(len(erases), 1)
        self.assertEqual(transport.flash[0x3200:0x3400], b"\x69" * 512)

    def test_bad_write_address_stops(self):
        transport = SimulatedIAP(fault="bad_address")
        with self.assertRaisesRegex(client.InstallerError, "acknowledgment"):
            client.program_application(client.IAP(transport), "left", make_image(), make_version())
        self.assertEqual(transport.write_packets, 1)
        self.assertEqual(transport.flash[0x30B0:0x30B4], b"\xff" * 4)

    def test_corrupt_commit_readback_stops_before_reset(self):
        transport = SimulatedIAP(fault="bad_commit")
        with self.assertRaisesRegex(client.InstallerError,"version-page readback"):
            client.program_application(client.IAP(transport),"left",make_image(),make_version())
        self.assertEqual(transport.resets,[])

    def test_unsupported_iap_version_reads_are_reported(self):
        transport = SimulatedIAP(fault="version_unsupported")
        result = client.program_application(client.IAP(transport),"left",make_image(),make_version())
        self.assertFalse(result["version_readback"]["supported"])
        self.assertEqual(result["version_readback"]["verified_bytes"],0)
        self.assertIn("post-boot",result["version_readback"]["next_check"])
        self.assertEqual(transport.resets,[])

    def test_serial_checked_only_when_present_in_both_modes(self):
        self.assertFalse(client.check_serial_if_available({"serial_number":"a"},{}))
        self.assertTrue(client.check_serial_if_available({"serial_number":"a"},{"serial_number":"a"}))
        with self.assertRaises(client.InstallerError):
            client.check_serial_if_available({"serial_number":"a"},{"serial_number":"b"})

    def test_battery_invalid_not_reported_as_zero_percent(self):
        class StatusTransport:
            def write(self, packet): self.request = packet
            def read(self,length,timeout):
                result = bytearray(32)
                result[:3] = self.request[:3]
                result[4] = 5
                result[23] = 1
                struct.pack_into("<I",result,28,3)
                return bytes(result)
        status = client.Maintenance(StatusTransport()).status()
        self.assertTrue(status["left_diagnostics_available"])
        self.assertFalse(status["battery_estimate_valid"])
        self.assertIsNone(status["battery_percent"])
        self.assertEqual(status["battery_adc_errors"],3)

    def test_no_bootloader_or_out_of_flash_address(self):
        transport = SimulatedIAP()
        iap = client.IAP(transport)
        for offset, size in ((-512,512),(0xD000,512),(1,512),(0,0)):
            with self.assertRaises(client.InstallerError):
                iap.erase(offset,size)
        for offset, data in ((-4,b"1234"),(0xCFFC,b"12345678"),(0x1FC,b"12345678"),(1,b"1234")):
            with self.assertRaises(client.InstallerError):
                iap.write(offset,data)
        self.assertEqual(transport.operations, [])

    def test_nordic_and_other_models_never_selected(self):
        items = [dict(vendor_id=0x04D9, product_id=pid, usage_page=0xFF00, usage=1) for pid in (0x1513,0x0513,0x0143,0x1511,0x1512)]
        self.assertEqual([item["product_id"] for item in client.filter_devices(items)], [0x1511,0x1512])

    def test_qmk_partition_excludes_journal(self):
        large = make_image(length=0xAC00)
        with self.assertRaises(client.InstallerError):
            client.validate_image(large,"left",purpose="qmk")
        client.validate_image(large,"left",purpose="restore")

    def test_backup_hash_and_half_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            version = make_version()
            (root/"version-page.bin").write_bytes(version)
            (root/"backup.json").write_text(json.dumps({"format":1,"side":"left","version_sha256":client.sha256(version)}))
            self.assertEqual(client.load_backup(root,"left")[0],version)
            with self.assertRaises(client.InstallerError): client.load_backup(root,"right")
            (root/"version-page.bin").write_bytes(version[:-1]+b"x")
            with self.assertRaises(client.InstallerError): client.load_backup(root,"left")

    def test_short_reply_rejected(self):
        transport = SimulatedIAP()
        iap = client.IAP(transport)
        transport.response = b"\x12\0\0\0"
        with self.assertRaises(client.InstallerError): iap.reply(0x12,0)

    def test_readback_failure_detected(self):
        class DummyTransport:
            def __init__(self, info): pass
            def close(self): pass
        class BadReadback:
            def __init__(self, transport): pass
            def info(self, side): return {}
            def read_range(self, command, base, length): return b"\0" * length
        with patch.object(client,"devices",return_value=[{"side":"left","kind":"qmk"}]), patch.object(client,"HIDTransport",DummyTransport), patch.object(client,"Maintenance",BadReadback), patch.object(client.time,"sleep"):
            with self.assertRaisesRegex(client.InstallerError,"readback differs"):
                client.verify_qmk_readback("left",make_image(),make_version())

    def test_changed_archive_rejected_without_extracting(self):
        with self.assertRaises(client.InstallerError): prepare_stock.extract(b"not the official archive")

    def test_stock_version_selects_its_own_files_and_hashes(self):
        image, version = make_image(), make_version()
        entry = ("alt.bin", client.sha256(image), client.sha256(version), "alt-version.bin")
        with tempfile.TemporaryDirectory() as temp, \
             patch.dict(client.STOCK_ALTERNATIVES, {"left": {"V1.02.04": entry}}):
            root = Path(temp)
            (root/"alt.bin").write_bytes(image)
            (root/"alt-version.bin").write_bytes(version)
            self.assertEqual(client.require_stock_recovery(root, "left", "V1.02.04"), version)
            (root/"alt-version.bin").write_bytes(version[:-1] + b"x")
            with self.assertRaisesRegex(client.InstallerError, "SHA-256"):
                client.require_stock_recovery(root, "left", "V1.02.04")
        with self.assertRaisesRegex(client.InstallerError, "No verified V1.02.04"):
            client.stock_recovery_entry("right", "V1.02.04")
        self.assertEqual(client.stock_recovery_entry("left")[3], "stock-left-version-page.bin")
        self.assertEqual(client.STOCK_ALTERNATIVES["left"]["V1.02.04"][1], prepare_stock.LEFT_V10204["image_sha256"])

    def test_restore_rejects_an_image_of_another_stock_version(self):
        image, version = make_image(), make_version()
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(client,"require_stock_recovery",return_value=version), \
             patch.object(client,"select_device",side_effect=AssertionError("USB must not open")):
            firmware = Path(temp)/"image.bin"
            firmware.write_bytes(image)
            base = ["install","--side","left","--firmware",str(firmware),"--purpose","restore"]
            self.assertEqual(client.main(base + ["--stock-version","V1.02.04"]), 1)
            self.assertEqual(client.main(base), 1)
            for value in ("V1.02.04", ""):
                qmk = ["install","--side","left","--firmware",str(firmware),"--stock-version",value]
                with patch("sys.stderr", new_callable=io.StringIO) as error:
                    self.assertEqual(client.main(qmk), 1)
                self.assertIn("only to stock restoration", error.getvalue())

    def test_missing_v10204_files_name_their_own_preparation(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(client.InstallerError, "--left-v1.02.04"):
                client.require_stock_recovery(temp, "left", "V1.02.04")

    def test_menu_v10204_does_not_need_the_default_archive(self):
        menu = importlib.import_module("menu")
        item = {"image":"stock-left-V1.02.04.bin","image_sha256":"a"*64,"version":"V1.02.04"}
        with patch("builtins.input", side_effect=["l", "2"]), patch("builtins.print"), \
             patch.object(menu.prepare_stock,"prepare",side_effect=AssertionError("2024 archive must not be needed")), \
             patch.object(menu.prepare_stock,"prepare_left_v10204",return_value=(Path("/r"), item)), \
             patch.object(menu.client,"main",return_value=0) as run:
            self.assertEqual(menu.restore_stock(), 0)
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("--stock-version") + 1], "V1.02.04")
        self.assertEqual(command[command.index("--purpose") + 1], "restore")

    def test_non_mac_physical_access_refused(self):
        with patch.object(client.sys,"platform","linux"):
            with self.assertRaises(client.InstallerError): client.HIDTransport({})
            with self.assertRaises(client.InstallerError): client.devices()


if __name__ == "__main__":
    unittest.main(verbosity=2)
