#!/usr/bin/env python3
"""Assemble a macOS Terminal-launcher app with source, wheels and release images.

This does not embed Python, sign/notarize code, or claim a Mac runtime test.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import json
from pathlib import Path
import plistlib
import shutil
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"software"))
from alpha_installer import validate_image


def build(images):
    images = Path(images).resolve()
    manifest = json.loads((images/"build_manifest.json").read_text())
    for side in ("left","right"):
        image = images/f"md600_alpha_{side}_EXPERIMENTAL.bin"
        validate_image(image.read_bytes(),side,manifest["images"][side]["sha256"])
    app = ROOT/"MD600_Alpha_Installer.app"
    contents = app/"Contents"
    resources = contents/"Resources"
    (contents/"MacOS").mkdir(parents=True,exist_ok=True)
    resources.mkdir(parents=True,exist_ok=True)
    for name in ("software","wheels","docs","licenses"):
        shutil.copytree(ROOT/name,resources/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for name in ("Launch.command","Install_Dependencies.command","requirements-macos.txt","README_KO.md"):
        shutil.copy2(ROOT/name,resources/name)
    (resources/"images").mkdir(exist_ok=True)
    for name in ("build_manifest.json","md600_alpha_left_EXPERIMENTAL.bin","md600_alpha_right_EXPERIMENTAL.bin"):
        shutil.copy2(images/name,resources/"images"/name)
    launcher = contents/"MacOS/AlphaLauncher"
    launcher.write_text('#!/bin/bash\nset -eu\nCONTENTS="$(cd "$(dirname "$0")/.." && pwd)"\nexec /usr/bin/open -a Terminal "$CONTENTS/Resources/Launch.command"\n')
    launcher.chmod(0o755)
    for path in (ROOT/"Launch.command",ROOT/"Install_Dependencies.command",resources/"Launch.command",resources/"Install_Dependencies.command"):
        path.chmod(0o755)
    plist = {"CFBundleName":"MD600 Alpha Installer","CFBundleDisplayName":"MD600 Alpha Installer",
        "CFBundleIdentifier":"local.md600alpha.installer","CFBundleVersion":"0.2.1",
        "CFBundleShortVersionString":"0.2.1","CFBundlePackageType":"APPL",
        "CFBundleExecutable":"AlphaLauncher","CFBundleInfoDictionaryVersion":"6.0",
        "LSMinimumSystemVersion":"10.15","LSUIElement":True,
        "NSHumanReadableCopyright":"2026. GPL-3.0-or-later. Experimental; see the project hardware test report."}
    (contents/"Info.plist").write_bytes(plistlib.dumps(plist))
    print(app)
    return app


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images",type=Path,default=ROOT.parent/"firmware/experimental_binaries")
    build(parser.parse_args().images)
