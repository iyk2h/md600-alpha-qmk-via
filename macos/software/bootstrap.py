#!/usr/bin/env python3
"""Prepare a user-local macOS Python environment from bundled, pinned wheels.
SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import hashlib
import json
import os
import platform
import subprocess
import sys
import sysconfig
import venv

ROOT = Path(__file__).resolve().parent.parent


def main():
    if sys.platform != "darwin":
        print("이 실행기는 macOS 전용입니다. 이 환경에서 USB 장치를 열지 않았습니다.")
        return 1
    if not ((3, 9) <= sys.version_info[:2] <= (3, 14)) or sysconfig.get_config_var("Py_GIL_DISABLED"):
        print("일반 CPython 3.9–3.14가 필요합니다. python.org의 일반 CPython 3.14 macOS universal2 설치 파일을 사용하세요.")
        return 1
    architecture = platform.machine()
    if architecture not in ("arm64", "x86_64"):
        print("지원하지 않는 Python 아키텍처: "+architecture)
        return 1
    manifest = json.loads((ROOT/"wheels/manifest.json").read_text())
    for entry in manifest["files"]:
        wheel = ROOT/"wheels"/entry["filename"]
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != entry["sha256"]:
            raise RuntimeError("동봉한 HID 라이브러리 파일의 SHA-256이 다릅니다: "+wheel.name)
    tag = f"py{sys.version_info.major}{sys.version_info.minor}-{architecture}-hidapi0150"
    runtime = Path.home()/"Library/Application Support/MD600 Alpha/runtime"/tag
    python = runtime/"bin/python3"
    if not python.exists():
        print("사용자 전용 Python 실행 환경을 만듭니다: "+str(runtime), flush=True)
        venv.EnvBuilder(with_pip=True).create(runtime)
    ready = subprocess.run([str(python),"-c","import hid, importlib.metadata; assert importlib.metadata.version('hidapi') == '0.15.0'"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if not ready:
        print("동봉한 macOS HID 라이브러리를 오프라인으로 설치합니다.", flush=True)
        subprocess.run([str(python),"-m","pip","install","--disable-pip-version-check","--no-index","--only-binary=:all:","--require-hashes","--find-links",str(ROOT/"wheels"),"-r",str(ROOT/"requirements-macos.txt")],check=True)
    if "--setup-only" in sys.argv:
        print("준비 완료: "+str(python))
        return 0
    return subprocess.run([str(python),str(ROOT/"software/menu.py")]).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("실행 환경 준비 실패: "+str(exc), file=sys.stderr)
        raise SystemExit(1)
