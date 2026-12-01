#!/usr/bin/env python3
"""Terminal menu for the Alpha macOS tool. SPDX-License-Identifier: GPL-3.0-or-later"""
from pathlib import Path
import json
import sys
import alpha_installer as client
import prepare_stock

ROOT = Path(__file__).resolve().parent.parent


def side_prompt():
    value = input("왼쪽 L / 오른쪽 R: ").strip().lower()
    if value not in ("l","r","left","right"):
        raise client.InstallerError("L 또는 R을 입력하세요.")
    return "left" if value in ("l","left") else "right"


def image_directory():
    for directory in (ROOT/"images",ROOT.parent/"firmware/experimental_binaries"):
        if (directory/"build_manifest.json").is_file():
            return directory
    raise client.InstallerError("펌웨어와 build_manifest.json을 찾지 못했습니다. ZIP 전체를 압축 해제하거나 완성된 .app을 사용하세요.")


def install_qmk():
    side = side_prompt()
    recovery, _ = prepare_stock.prepare()
    directory = image_directory()
    manifest = json.loads((directory/"build_manifest.json").read_text())
    image = directory/f"md600_alpha_{side}_EXPERIMENTAL.bin"
    digest = manifest["images"][side]["sha256"]
    print("USB로 선택한 쪽 하나만 직접 연결하세요. VIA를 닫고 다른 키보드를 준비하세요.")
    return client.main(["install","--side",side,"--firmware",str(image),"--sha256",digest,"--recovery-dir",str(recovery),"--reboot"])


def left_stock_prompt():
    print("왼쪽 순정 버전을 고르세요. 원래 버전을 모르면 기본값 1을 고르세요.")
    print("1  V1.02.06 (2024-02 공식 배포, 기본)")
    print("2  V1.02.04 (2023-09 공식 배포)")
    print("한 실기기에서 V1.02.06은 DIP 1(Mac 배열)의 왼쪽 Win·Alt 교환을 하지 않았고, V1.02.04는 했습니다.")
    value = input("> ").strip()
    if value not in ("1","2"):
        raise client.InstallerError("1 또는 2를 입력하세요.")
    return None if value == "1" else "V1.02.04"


def restore_stock():
    side = side_prompt()
    stock_version = left_stock_prompt() if side == "left" else None
    if stock_version:
        directory, item = prepare_stock.prepare_left_v10204()
    else:
        directory, manifest = prepare_stock.prepare()
        item = manifest["images"][side]
    print("공식 순정 버전으로 복구합니다: "+item["version"])
    if side == "left":
        print("왼쪽 순정 펌웨어는 QMK/VIA 저장 영역도 덮어씁니다. 기존 VIA 설정은 초기화됩니다.")
    command = ["install","--side",side,"--firmware",str(directory/item["image"]),"--sha256",item["image_sha256"],"--purpose","restore","--recovery-dir",str(directory),"--reboot"]
    if stock_version:
        command += ["--stock-version", stock_version]
    return client.main(command)


def main():
    if sys.platform != "darwin":
        print("메뉴는 macOS 전용입니다. USB 장치를 열지 않았습니다.")
        return 1
    print("\nMD600 Alpha RGB — macOS 설치·복구 도구 0.2.1")
    print("실험용 QMK 포트입니다. 실기기 사용자 보고와 검증 범위는 동봉 가이드를 확인하세요.")
    print("Nordic 블루투스 펌웨어와 원래 IAP 부트로더는 쓰기 대상에 포함하지 않습니다.")
    while True:
        print("\n1  장치 목록 (읽기만)\n2  선택한 쪽 정보/상태 (읽기만)\n3  공식 복구 파일 준비\n4  선택한 쪽 백업 (읽기만)\n5  QMK/VIA 설치\n6  공식 순정 펌웨어 복구\n7  IAP 부트로더로 재시작\n8  IAP에서 현재 앱 시작\n9  가이드 위치 보기\n0  종료")
        try:
            choice = input("> ").strip()
            if choice == "0": return 0
            elif choice == "1": client.main(["list"])
            elif choice == "2": client.main(["info","--side",side_prompt()])
            elif choice == "3": prepare_stock.prepare()
            elif choice == "4": client.main(["backup","--side",side_prompt()])
            elif choice == "5": install_qmk()
            elif choice == "6": restore_stock()
            elif choice == "7": client.main(["reboot","--side",side_prompt(),"--bootloader"])
            elif choice == "8": client.main(["reboot","--side",side_prompt()])
            elif choice == "9":
                print(ROOT/"docs/MACOS_GUIDE_KO.md")
                print("백업과 실행 환경: "+str(client.data_directory()))
            else: print("0–9 중에서 선택하세요.")
        except (client.InstallerError,OSError,ValueError,KeyError) as exc:
            print("작업 중단: "+str(exc),file=sys.stderr)
        except KeyboardInterrupt:
            print("\n작업을 중단했습니다. 쓰기 중이었다면 로그를 확인하고 순정 복구 메뉴를 사용하세요.")
        except EOFError:
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
