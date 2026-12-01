#!/usr/bin/env python3
"""Fetch and decode the exact official Alpha recovery archive as data only.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from alpha_installer import InstallerError, data_directory, sha256, validate_image, validate_version, xor_image

OFFICIAL_URL = "https://archisite.co.jp/wp-content/uploads/2024/02/MD600-Alpha-RGB-BT-FW-20240126.zip"
ARCHIVE_SHA256 = "1915f5432319bdf461ee17a18dc6eeebf1011f2c381c7ca72fa6a8f2e39eec4c"
ARCHIVE_BYTES = 2950046
SOURCE = {
    "left": {
        "member": "MD600 Alpha RGB BT FW  (20240126)/Master (L)/upg_MD600_ALPHA_511_2.06_2020111.exe",
        "exe_sha256": "a58881ab76892b1e9371a6db5b5dc9577257459f21c2b9f67aa08200c3452a11",
        "image_sha256": "8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213",
        "image_bytes": 48712, "version": "V1.02.06",
    },
    "right": {
        "member": "MD600 Alpha RGB BT FW  (20240126)/Slave (R)/upg_MD600_ALPHA_512_v1.2.00_20230627.exe",
        "exe_sha256": "4ba757a67041b8b83df9b2b60b6a6fd4d2bd6348a846113d16eb459e8aece316",
        "image_sha256": "949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717",
        "image_bytes": 35980, "version": "V1.02.00",
    },
}
# Earlier official left release. Its DIP 1 (Mac layout) swaps the left
# Windows and Alt keys. On one keyboard, V1.02.06 did not do this swap.
LEFT_V10204 = {
    "url": "https://archisite.co.jp/wp-content/uploads/2024/02/MD600-Alpha-RGB-BT-FW-20230921.zip",
    "archive_sha256": "79f51474fb4e40d27f26c5dec59f4b74f30a165b1455f1bbb7847b6e23aa6e3a",
    "archive_bytes": 1894739, "cache": "official-alpha-20230921.zip",
    "member": "L/upg_MD600_ALPHA_511_v1.2.04_20230830.exe",
    "exe_sha256": "c335af7e976c5586866a7150d9ceb723a7294eb9e15c3cf6b3019c092986d991",
    "image_sha256": "618ec2af08596d7b69e17521dd09eda9a84319def0d2e2675222aa9ea0f0cbd8",
    "image_bytes": 48700, "version": "V1.02.04",
}


def download_archive(url=OFFICIAL_URL, max_bytes=ARCHIVE_BYTES):
    """Use the system HTTPS client on macOS, independently of Python's CA setup.

    All returned bytes still pass extract()'s pinned size and SHA-256 checks.
    Never retry a certificate failure with verification disabled.
    """
    if sys.platform != "darwin":
        request = urllib.request.Request(url, headers={"User-Agent":"MD600-Alpha-Recovery/0.2.1"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read(max_bytes + 1)

    command = [
        "/usr/bin/curl", "--disable", "--fail", "--silent", "--show-error",
        "--location", "--proto", "=https", "--proto-redir", "=https",
        "--tlsv1.2", "--connect-timeout", "15", "--max-time", "45",
        "--max-redirs", "3", "--max-filesize", str(max_bytes),
        "--user-agent", "MD600-Alpha-Recovery/0.2.1", "--url", url,
    ]
    # --disable must be first: do not inherit insecure flags from ~/.curlrc.
    # Use a temporary file rather than retaining an unbounded response in RAM.
    # Older curl may not enforce max-filesize for chunked responses; the bounded
    # read and extract()'s exact size check remain mandatory on every version.
    with tempfile.TemporaryFile() as output:
        try:
            result = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=output,
                stderr=subprocess.PIPE, timeout=50, check=False, shell=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise InstallerError(
                "공식 복구 파일 다운로드 시간이 초과되었습니다. 네트워크를 확인한 뒤 3번을 다시 실행하세요. "
                "키보드에는 접근하지 않았습니다."
            ) from exc
        except OSError as exc:
            raise InstallerError("macOS 기본 다운로드 도구를 실행하지 못했습니다: "+str(exc)) from exc
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", errors="replace").strip()[-2000:]
            raise InstallerError(
                f"공식 복구 파일 다운로드 실패 (macOS curl: {result.returncode}).\n{detail}\n"
                "인증서 검증은 유지됩니다. Mac의 날짜·네트워크·프록시 인증서를 확인하거나, "
                "가이드의 공식 ZIP 직접 가져오기 절차를 사용하세요. 키보드에는 접근하지 않았습니다."
            )
        output.seek(0)
        return output.read(max_bytes + 1)


def decode_container(data):
    output = bytearray(data)
    for i in range(4, len(output), 5):
        output[i - 4], output[i] = output[i], output[i - 4]
    for i in range(1, len(output), 2):
        output[i - 1], output[i] = output[i], output[i - 1]
    return bytes(((((x - 7) << 4) + (x >> 4)) & 255) for x in output)


def extract(archive):
    if len(archive) != ARCHIVE_BYTES or sha256(archive) != ARCHIVE_SHA256:
        raise InstallerError("Official archive hash/size changed. Recovery extraction stopped; no device was opened.")
    result = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        for side, source in SOURCE.items():
            result[side] = extract_updater(bundle.read(source["member"]), side, source)
    return result


def extract_updater(executable, side, source):
    if sha256(executable) != source["exe_sha256"]:
        raise InstallerError("Official updater checksum failed.")
    metadata = decode_container(executable[-11416:])
    if metadata[-13:] != b".maaV106\0\0\0\0\0":
        raise InstallerError("Official updater container is not the reviewed Alpha format.")
    start, size = 0x1F3200, source["image_bytes"]
    image = xor_image(decode_container(executable[start:start + size]))
    validate_image(image, side, source["image_sha256"], "restore")
    version = bytearray(decode_container(executable[start + size:start + size + 180]))
    if len(version) != 180 or version[0xAE] != 0x1C or version[0xB0:0xB4] != b"\xa5\x5a\xff\x00":
        raise InstallerError("Official version template differs from the reviewed format.")
    version[0xB2], version[0xAE] = version[0xAE], 0xFF
    validate_version(bytes(version), side)
    return image, bytes(version)


def extract_left_v10204(archive):
    source = LEFT_V10204
    if len(archive) != source["archive_bytes"] or sha256(archive) != source["archive_sha256"]:
        raise InstallerError("Official 2023-09 archive hash/size changed. Recovery extraction stopped; no device was opened.")
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        return extract_updater(bundle.read(source["member"]), "left", source)


def prepare_left_v10204(destination=None, archive_path=None):
    """Prepare the earlier official left image V1.02.04 next to the default files."""
    destination = Path(destination or data_directory()/"stock-recovery")
    destination.mkdir(parents=True, exist_ok=True)
    source = LEFT_V10204
    cached = destination/source["cache"]
    if archive_path:
        archive = Path(archive_path).read_bytes()
    elif cached.exists():
        archive = cached.read_bytes()
    else:
        print("2023-09 공식 Alpha 배포본을 내려받고 SHA-256을 확인합니다. EXE는 실행하지 않습니다.", flush=True)
        archive = download_archive(source["url"], source["archive_bytes"])
    image, version = extract_left_v10204(archive)
    if archive_path or not cached.exists():
        # Write a full copy first, so that an interrupted write keeps the old cache.
        partial = cached.with_suffix(".partial")
        partial.write_bytes(archive)
        partial.replace(cached)
    item = {"image":f"stock-left-{source['version']}.bin",
            "version_page":f"stock-left-{source['version']}-version-page.bin",
            "image_sha256":sha256(image), "version_sha256":sha256(version),
            "version":source["version"], "source_url":source["url"]}
    (destination/item["image"]).write_bytes(image)
    (destination/item["version_page"]).write_bytes(version)
    print("왼쪽 V1.02.04 복구 파일 준비 완료: "+str(destination))
    return destination, item


def prepare(destination=None, archive_path=None):
    destination = Path(destination or data_directory()/"stock-recovery")
    destination.mkdir(parents=True, exist_ok=True)
    if archive_path:
        archive = Path(archive_path).read_bytes()
    else:
        cached = destination/"official-alpha-20240126.zip"
        if cached.exists():
            archive = cached.read_bytes()
        else:
            print("공식 Alpha 복구 파일을 내려받고 SHA-256을 확인합니다. EXE는 실행하지 않습니다.", flush=True)
            archive = download_archive()
    extracted = extract(archive)
    (destination/"official-alpha-20240126.zip").write_bytes(archive)
    manifest = {"format":1, "source_url":OFFICIAL_URL, "archive_sha256":ARCHIVE_SHA256,
                "executed_vendor_executable":False, "bluetooth_module_extracted":False, "images":{}}
    for side, (image, version) in extracted.items():
        image_name = f"stock-{side}-{SOURCE[side]['version']}.bin"
        version_name = f"stock-{side}-version-page.bin"
        (destination/image_name).write_bytes(image)
        (destination/version_name).write_bytes(version)
        manifest["images"][side] = {"image":image_name,"version_page":version_name,
             "image_sha256":sha256(image),"version_sha256":sha256(version),"version":SOURCE[side]["version"]}
    (destination/"recovery-manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print("공식 복구 파일 준비 완료: "+str(destination))
    return destination, manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use the exact official ZIP already downloaded")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--left-v1.02.04", dest="left_v10204", action="store_true",
                        help="Prepare the earlier official left V1.02.04 from the 2023-09 ZIP")
    args = parser.parse_args(argv)
    try:
        if args.left_v10204:
            prepare_left_v10204(args.output, args.archive)
        else:
            prepare(args.output, args.archive)
    except (InstallerError, OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        print("복구 파일 준비 실패: "+str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
