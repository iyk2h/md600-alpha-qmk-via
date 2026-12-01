#!/usr/bin/env python3
"""Build the experimental Alpha overlay in a pinned QMK checkout. No flashing."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import struct
import subprocess

QMK_COMMIT = "8ce2bbd33b9399e1beeb46a03ad27d022ce2416e"
SUBMODULES = {
    "lib/chibios": "6170ddf92d55be54c89b708d1882eea229edeb2c",
    "lib/chibios-contrib": "5a9ad82b6ba4f649cdb800e8c2bbc9be2d3ce767",
}
ROOT = Path(__file__).resolve().parent

def git_head(path):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()

def verify_application(path, side):
    data = path.read_bytes()
    limit = 0xDC00 if side == "left" else 0x10000
    if not 0xA04 <= len(data) <= limit - 0x3200:
        raise RuntimeError(f"{side}: application length outside reserved flash allocation")
    sp, reset = struct.unpack_from("<II", data)
    if not (0x20000000 < sp <= 0x20003FFC and sp % 8 == 0):
        raise RuntimeError(f"{side}: invalid initial SRAM stack pointer")
    if not (reset & 1 and 0x3200 <= (reset & ~1) < 0x3200 + len(data)):
        raise RuntimeError(f"{side}: reset vector is outside the application")
    expected = (0x04045200 if side == "left" else 0x04046080, 0x34000001, 0x00020004)
    actual = struct.unpack_from("<III", data, 0x9F8)
    if actual != expected:
        raise RuntimeError(f"{side}: stock application header mismatch")
    return {"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest(),
            "application_address":"0x3200", "end_exclusive":hex(0x3200+len(data)),
            "initial_sp":hex(sp), "reset_vector":hex(reset),
            "header_address":"0x3BF8", "header_words":[hex(x) for x in actual]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qmk_dir", type=Path, help="QMK checkout at the documented pinned commit")
    parser.add_argument("--output", type=Path, default=ROOT/"experimental_binaries")
    args = parser.parse_args()
    qmk = args.qmk_dir.resolve()
    if git_head(qmk) != QMK_COMMIT:
        parser.error("QMK revision differs from the reviewed commit. See README_KO.md.")
    for relative, commit in SUBMODULES.items():
        if git_head(qmk/relative) != commit:
            parser.error(f"{relative} revision differs from the reviewed commit")

    source = ROOT/"qmk_overlay/keyboards/mistel/md600_alpha"
    destination = qmk/"keyboards/mistel/md600_alpha"
    if destination.exists():
        # Do not silently overwrite an existing user's port or custom keymap.
        for existing in destination.rglob("*"):
            if existing.is_file():
                corresponding = source/existing.relative_to(destination)
                if not corresponding.is_file() or existing.read_bytes() != corresponding.read_bytes():
                    parser.error(f"Different existing file: {existing}. Use a clean checkout.")
    shutil.copytree(source, destination, dirs_exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {"status":"experimental; hardware observations are documented separately", "package_version":"0.2.0", "qmk_commit":QMK_COMMIT,
                "submodules":SUBMODULES, "bluetooth_module":"keep original firmware unchanged",
                "physical_flash_performed":False, "left_via_layers":4,
                "left_settings_journal":["0xDC00","0xF000"], "images":{}}
    for side in ("left", "right"):
        subprocess.run(["make", f"mistel/md600_alpha/{side}:default"], cwd=qmk, check=True)
        name = f"mistel_md600_alpha_{side}_default"
        info = verify_application(qmk/f"{name}.bin", side)
        for suffix in ("bin", "hex", "elf"):
            shutil.copyfile(qmk/".build"/f"{name}.{suffix}", args.output/f"md600_alpha_{side}_EXPERIMENTAL.{suffix}")
        manifest["images"][side] = info
    (args.output/"build_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("Both experimental images built. No keyboard was accessed or flashed.")

if __name__ == "__main__":
    main()
