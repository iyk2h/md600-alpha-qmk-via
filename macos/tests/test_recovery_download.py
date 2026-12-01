"""Recovery download regression tests; no real network or USB is accessed."""
import io
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"software"))
import alpha_installer as client
import prepare_stock


class RecoveryDownloadTests(unittest.TestCase):
    def setUp(self):
        self.usb = patch.object(client, "HIDTransport", side_effect=AssertionError("USB must not open"))
        self.usb.start()
        self.addCleanup(self.usb.stop)

    @staticmethod
    def completed(body=b"archive", code=0, error=b""):
        def run(command, **kwargs):
            kwargs["stdout"].write(body)
            return subprocess.CompletedProcess(command, code, stderr=error)
        return run

    def test_mac_does_not_depend_on_python_certificate_setup(self):
        error = urllib.error.URLError(ssl.SSLCertVerificationError(1, "unable to get local issuer certificate"))
        with patch.object(prepare_stock.sys, "platform", "darwin"), \
             patch.object(prepare_stock.urllib.request, "urlopen", side_effect=error) as urlopen, \
             patch.object(prepare_stock.subprocess, "run", side_effect=self.completed()) as run:
            self.assertEqual(prepare_stock.download_archive(), b"archive")
        urlopen.assert_not_called()
        command = run.call_args.args[0]
        options = run.call_args.kwargs
        self.assertEqual(command[:2], ["/usr/bin/curl", "--disable"])
        self.assertEqual(command[command.index("--proto") + 1], "=https")
        self.assertEqual(command[command.index("--proto-redir") + 1], "=https")
        self.assertEqual(command[command.index("--url") + 1], prepare_stock.OFFICIAL_URL)
        self.assertTrue({"--fail", "--max-time", "--connect-timeout", "--max-redirs"}.issubset(command))
        self.assertFalse({"-k", "--insecure", "--proxy-insecure"}.intersection(command))
        self.assertFalse(options["shell"])
        self.assertLessEqual(options["timeout"], 60)

    def test_curl_certificate_failure_preserves_existing_recovery_files(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp)
            (destination/"recovery-manifest.json").write_bytes(b"previous manifest")
            (destination/"stock-left.bin").write_bytes(b"previous image")
            before = {p.name:p.read_bytes() for p in destination.iterdir()}
            with patch.object(prepare_stock.sys, "platform", "darwin"), \
                 patch.object(prepare_stock.subprocess, "run", side_effect=self.completed(b"partial", 60, b"SSL certificate problem")):
                with self.assertRaisesRegex(client.InstallerError, "macOS curl: 60"):
                    prepare_stock.prepare(destination)
            self.assertEqual({p.name:p.read_bytes() for p in destination.iterdir()}, before)

    def test_timeout_leaves_no_recovery_cache_or_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(prepare_stock.sys, "platform", "darwin"), \
                 patch.object(prepare_stock.subprocess, "run", side_effect=subprocess.TimeoutExpired("curl", 50)):
                with self.assertRaisesRegex(client.InstallerError, "시간이 초과"):
                    prepare_stock.prepare(Path(temp))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_same_length_wrong_hash_is_not_cached(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(prepare_stock.sys, "platform", "darwin"), \
                 patch.object(prepare_stock.subprocess, "run", side_effect=self.completed(b"x" * prepare_stock.ARCHIVE_BYTES)):
                with self.assertRaisesRegex(client.InstallerError, "hash/size"):
                    prepare_stock.prepare(Path(temp))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_oversize_response_is_bounded_and_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(prepare_stock.sys, "platform", "darwin"), \
                 patch.object(prepare_stock.subprocess, "run", side_effect=self.completed(b"x" * (prepare_stock.ARCHIVE_BYTES + 64))):
                self.assertEqual(len(prepare_stock.download_archive()), prepare_stock.ARCHIVE_BYTES + 1)
                with self.assertRaisesRegex(client.InstallerError, "hash/size"):
                    prepare_stock.prepare(Path(temp))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_local_archive_and_cached_archive_avoid_network_and_revalidate(self):
        # Extraction is mocked only in this routing test. The hash rejection
        # tests above/below use the real extractor; the official ZIP is also
        # validated separately with the integration command in the test report.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root/"official.zip"
            archive.write_bytes(b"local archive")
            output = root/"output"
            with patch.object(prepare_stock, "download_archive", side_effect=AssertionError("network must not run")), \
                 patch.object(prepare_stock, "extract", return_value={}) as extract:
                prepare_stock.prepare(output, archive)
                prepare_stock.prepare(output)
            self.assertEqual([call.args[0] for call in extract.call_args_list], [b"local archive", b"local archive"])
            self.assertTrue((output/"recovery-manifest.json").exists())

    def test_corrupt_cache_is_rejected_without_network_or_file_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp)
            cached = destination/"official-alpha-20240126.zip"
            cached.write_bytes(b"wrong ZIP")
            with patch.object(prepare_stock, "download_archive", side_effect=AssertionError("network must not run")):
                with self.assertRaisesRegex(client.InstallerError, "hash/size"):
                    prepare_stock.prepare(destination)
            self.assertEqual(cached.read_bytes(), b"wrong ZIP")
            self.assertFalse((destination/"recovery-manifest.json").exists())

    def test_corrupt_local_archive_is_rejected_without_network(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root/"wrong.zip"
            archive.write_bytes(b"not the official ZIP")
            with patch.object(prepare_stock, "download_archive", side_effect=AssertionError("network must not run")):
                with self.assertRaisesRegex(client.InstallerError, "hash/size"):
                    prepare_stock.prepare(root/"output", archive)
            self.assertEqual(list((root/"output").iterdir()), [])

    def test_missing_system_curl_reports_execution_error(self):
        with patch.object(prepare_stock.sys, "platform", "darwin"), \
             patch.object(prepare_stock.subprocess, "run", side_effect=FileNotFoundError("/usr/bin/curl")):
            with self.assertRaisesRegex(client.InstallerError, "실행하지 못했습니다"):
                prepare_stock.download_archive()

    def test_non_macos_retains_default_verified_urllib(self):
        with patch.object(prepare_stock.sys, "platform", "linux"), \
             patch.object(prepare_stock.urllib.request, "urlopen", return_value=io.BytesIO(b"archive")) as urlopen, \
             patch.object(prepare_stock.subprocess, "run", side_effect=AssertionError("no curl on this branch")):
            self.assertEqual(prepare_stock.download_archive(), b"archive")
        self.assertNotIn("context", urlopen.call_args.kwargs)

    def test_left_v10204_download_uses_its_own_url_and_size_limit(self):
        source = prepare_stock.LEFT_V10204
        with patch.object(prepare_stock.sys, "platform", "darwin"), \
             patch.object(prepare_stock.subprocess, "run", side_effect=self.completed(b"other")) as run:
            self.assertEqual(prepare_stock.download_archive(source["url"], source["archive_bytes"]), b"other")
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("--url") + 1], source["url"])
        self.assertEqual(command[command.index("--max-filesize") + 1], str(source["archive_bytes"]))
        self.assertTrue(source["url"].startswith("https://archisite.co.jp/"))

    def test_left_v10204_valid_cache_is_not_rewritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cached = root/prepare_stock.LEFT_V10204["cache"]
            cached.write_bytes(b"cached archive")
            with patch.object(prepare_stock,"extract_left_v10204",return_value=(b"image", b"version")), \
                 patch.object(prepare_stock,"download_archive",side_effect=AssertionError("no network")), \
                 patch.object(Path,"write_bytes",autospec=True,side_effect=Path.write_bytes) as write:
                prepare_stock.prepare_left_v10204(root)
            written = [call.args[0].name for call in write.call_args_list]
            self.assertNotIn(cached.name, written)
            self.assertFalse(any(name.endswith(".partial") for name in written))
            self.assertEqual(cached.read_bytes(), b"cached archive")

    def test_left_v10204_changed_archive_is_not_cached(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"local.zip").write_bytes(b"x" * prepare_stock.LEFT_V10204["archive_bytes"])
            with self.assertRaisesRegex(client.InstallerError, "2023-09 archive"):
                prepare_stock.prepare_left_v10204(root/"output", root/"local.zip")
            self.assertEqual(list((root/"output").iterdir()), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
