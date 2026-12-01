#!/usr/bin/env python3
"""Build a self-contained release from this checkout. No firmware build/device I/O.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
import zipfile

ROOT = Path(__file__).resolve().parent
VERSION, FIRMWARE_VERSION = "0.2.1", "0.2.0"
PACKAGE_NAME = "md600_alpha_via_macos"
DIRECTORIES = ("firmware", "macos", "matrix", "static", "bluetooth", "photos", "licenses", "docs")
ROOT_FILES = ("README.md", "README_KO.md", "START_HERE.html", "HARDWARE_KO.md", "VALIDATION_KO.md",
              "LICENSE", "LICENSES.md", "CONTRIBUTING.md", "CHANGELOG.md", "SECURITY.md",
              "package_release.py", ".gitignore", ".gitattributes")
SKIP_PARTS = {".git", "__pycache__", "node_modules", "references", "stock_fixture", "MD600_Alpha_Installer.app"}
SKIP_NAMES = {".DS_Store", "repair_image_urls.txt", "bt_app_disasm.txt", "bt_app_literals.json",
              "HT32_memory_table_page16.txt", "tls_baseline.json"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_sources(destination):
    for name in ROOT_FILES:
        if (ROOT/name).is_file():
            shutil.copy2(ROOT/name, destination/name)
    for name in DIRECTORIES:
        for source in sorted((ROOT/name).rglob("*")):
            if not source.is_file():
                continue
            relative = source.relative_to(ROOT)
            if SKIP_PARTS.intersection(relative.parts) or source.name in SKIP_NAMES:
                continue
            if source.suffix.lower() in (".pyc", ".o", ".so", ".exe", ".jpg", ".jpeg", ".png"):
                continue
            if source.is_symlink():
                raise RuntimeError(f"Refusing symlink in release: {relative}")
            if source.suffix.lower() in (".bin", ".hex", ".elf") and not (
                relative.parent == Path("firmware/experimental_binaries")
                and source.stem in {"md600_alpha_left_EXPERIMENTAL", "md600_alpha_right_EXPERIMENTAL"}
            ):
                raise RuntimeError(f"Unexpected firmware payload: {relative}")
            target = destination/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def verify_inputs():
    images = ROOT/"firmware/experimental_binaries"
    manifest = json.loads((images/"build_manifest.json").read_text())
    spec = importlib.util.spec_from_file_location("alpha_firmware_build", ROOT/"firmware/build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for side in ("left", "right"):
        image = images/f"md600_alpha_{side}_EXPERIMENTAL.bin"
        if module.verify_application(image, side) != manifest["images"][side]:
            raise RuntimeError(f"{side} image differs from manifest")
    overlay = ROOT/"firmware/qmk_overlay/keyboards/mistel/md600_alpha"
    pairs = [(p, overlay/p.name) for p in (ROOT/"firmware/common").glob("*.[ch]")]
    pairs += [(ROOT/"firmware/keymap.c", overlay/"keymaps/default/keymap.c"),
              (ROOT/"firmware/linker/HT32_MD600_ALPHA.ld", overlay/"ld/HT32_MD600_ALPHA.ld")]
    for source, generated in pairs:
        if source.read_bytes() != generated.read_bytes():
            raise RuntimeError(f"Overlay differs: {source.relative_to(ROOT)}")
    return manifest


def verify_package(folder, manifest):
    app = folder/"macos/MD600_Alpha_Installer.app/Contents"
    if plistlib.loads((app/"Info.plist").read_bytes())["CFBundleShortVersionString"] != VERSION:
        raise RuntimeError("App and package versions differ")
    resources = app/"Resources"
    for name in ("software", "docs", "licenses", "wheels"):
        for source in (folder/"macos"/name).rglob("*"):
            if source.is_file() and "__pycache__" not in source.parts and source.read_bytes() != (resources/name/source.relative_to(folder/"macos"/name)).read_bytes():
                raise RuntimeError(f"App resource differs: {source.relative_to(folder)}")
    for side in ("left", "right"):
        if digest(resources/f"images/md600_alpha_{side}_EXPERIMENTAL.bin") != manifest["images"][side]["sha256"]:
            raise RuntimeError(f"App image hash mismatch: {side}")
    for package in (folder/"macos", resources):
        for item in json.loads((package/"wheels/manifest.json").read_text())["files"]:
            if digest(package/"wheels"/item["filename"]) != item["sha256"]:
                raise RuntimeError(f"Wheel hash mismatch: {item['filename']}")

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.links.extend(v for k, v in attrs if k == "href")

    links = Links()
    links.feed((folder/"START_HERE.html").read_text())
    for link in links.links:
        parsed = urlsplit(link)
        if not parsed.scheme and parsed.path and not (folder/unquote(parsed.path)).is_file():
            raise RuntimeError(f"Missing local start-guide link: {link}")
    for relative in ("macos/Launch.command", "macos/Install_Dependencies.command",
                     "macos/MD600_Alpha_Installer.app/Contents/MacOS/AlphaLauncher",
                     "macos/MD600_Alpha_Installer.app/Contents/Resources/Launch.command",
                     "macos/MD600_Alpha_Installer.app/Contents/Resources/Install_Dependencies.command"):
        (folder/relative).chmod(0o755)
    report = {"package_version": VERSION, "firmware_version": FIRMWARE_VERSION, "passed": True,
              "scope": "release assembly and byte checks; no device access",
              "hardware_flashing_performed_by_packager": False, "macos_runtime_tested_by_packager": False,
              "canonical_overlay_sources_match": True, "app_images_and_sources_match_release": True,
              "wheel_sha256_verified": True, "local_html_links_exist": True,
              "original_vendor_executables_included": False,
              "image_sha256": {s: manifest["images"][s]["sha256"] for s in ("left", "right")}}
    (folder/"validation").mkdir(exist_ok=True)
    (folder/"validation/package_validation.json").write_text(json.dumps(report, indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT/"dist")
    output = parser.parse_args().output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = verify_inputs()
    archive = output/f"{PACKAGE_NAME}-v{VERSION}.zip"
    with tempfile.TemporaryDirectory(prefix=".alpha-stage-", dir=output) as temporary:
        folder = Path(temporary)/PACKAGE_NAME
        folder.mkdir()
        copy_sources(folder)
        subprocess.run([sys.executable, "-B", str(folder/"macos/build_app.py")], check=True, stdout=subprocess.DEVNULL)
        verify_package(folder, manifest)
        files = sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        (folder/"SHA256SUMS.txt").write_text("".join(digest(p)+"  "+p.relative_to(folder).as_posix()+"\n" for p in files))
        files.append(folder/"SHA256SUMS.txt")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
            for path in sorted(files):
                zipped.write(path, Path(PACKAGE_NAME)/path.relative_to(folder))
    with zipfile.ZipFile(archive) as zipped:
        if zipped.testzip() is not None:
            raise RuntimeError("ZIP CRC validation failed")
        for line in zipped.read(PACKAGE_NAME+"/SHA256SUMS.txt").decode().splitlines():
            expected, name = line.split("  ", 1)
            if hashlib.sha256(zipped.read(PACKAGE_NAME+"/"+name)).hexdigest() != expected:
                raise RuntimeError(f"Archived checksum mismatch: {name}")
        for name in ("macos/Launch.command", "macos/MD600_Alpha_Installer.app/Contents/MacOS/AlphaLauncher"):
            if not ((zipped.getinfo(PACKAGE_NAME+"/"+name).external_attr >> 16) & stat.S_IXUSR):
                raise RuntimeError(f"Executable mode was lost: {name}")
        count = len(zipped.infolist())
    checksum = digest(archive)
    (output/(archive.name+".sha256")).write_text(checksum+"  "+archive.name+"\n")
    report = {"archive": archive.name, "bytes": archive.stat().st_size, "files": count,
              "sha256": checksum, "all_archived_file_hashes_verified": True}
    (output/"release-validation.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
