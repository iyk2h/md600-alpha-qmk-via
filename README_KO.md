# MD600 Alpha RGB · QMK + VIA

[English](README.md) · [배포 파일](https://github.com/yangbooom/md600-alpha-qmk-via/releases) · [실기기 보고](docs/HARDWARE_TESTING.md)

패키지·Mac 설치 도구 0.2.1 · 2026-12-01 · 포함된 실험용 QMK 펌웨어 0.2.0

**먼저 `START_HERE.html`을 여십시오.** 좌·우 QMK 펌웨어, VIA 정의, Mac 설치·복구 도구, 소스, 한국어 가이드를 함께 제공합니다. Bluetooth는 왼쪽의 순정 Nordic 모듈을 유지하는 구조입니다.

2026-12-01에 MD600 Alpha RGB 실기기 동작 성공 보고 1건을 받았습니다. 같은 사용자는 후속 피드백에서 순정 펌웨어 복구에 별도 절차가 필요했고 DIP 스위치가 동작하지 않았다고 보고했습니다. 후속 상세 보고에서 DIP 증상의 원인이 확인되었습니다. 왼쪽 순정 V1.02.06은 DIP 1 교환을 하지 않았고, 원래 버전 V1.02.04는 했습니다. [실기기 보고와 남은 확인 항목](docs/HARDWARE_TESTING.md)을 참고하십시오.

대상은 **Mistel MD600 Alpha RGB**입니다. 일반 MD600, MD600 V3, MD770 및 다른 PCB 리비전의 호환성을 가정하지 마십시오. 제조사 공식 펌웨어나 정식 VIA 등록 제품은 아닙니다. 순정 DIP 스위치 기능은 구현하지 않았으며, 키 위치는 VIA에서 설정합니다.

## 설치 전 확인

| 항목 | 현재 확인된 범위 |
|---|---|
| DIP 스위치 | QMK 포트에 순정 기능을 구현하지 않았습니다. 순정 펌웨어에서 DIP 1(Mac 배열)은 왼쪽 V1.02.06에서 동작하지 않았고 V1.02.04에서 동작했습니다. |
| 순정 복구 | 메뉴 6이 양쪽 앱을 쓰고 IAP 검사를 통과했습니다(왼쪽은 앱 시작 단계에서 멈춰 부팅 후 확인을 수동으로 했습니다). 별도 절차는 왼쪽 V1.02.04 쓰기였으며, 이제 메뉴 6에서 고를 수 있습니다. |

기능별 체크리스트와 장치 로그는 제공되지 않았습니다. 동작 성공 보고를 전체 기능이나 실패 후 복구의 검증 완료로 해석하지 마십시오.

## 파일 안내

| 파일·폴더 | 용도 |
|---|---|
| `START_HERE.html` | 브라우저에서 읽는 한국어 시작 가이드 |
| `macos/MD600_Alpha_Installer.app` | 배포 ZIP에 포함되는 Terminal 메뉴 실행 앱. 소스에서는 `python3 macos/build_app.py`로 생성하며 Python이 필요합니다. |
| `macos/Launch.command` | 앱과 같은 메뉴를 여는 실행기. 소스에서는 저장소 최상위에서 `bash macos/Launch.command`로 실행합니다. |
| `macos/docs/MACOS_GUIDE_KO.md` | 설치, 백업, 순정 복구, 오류별 조치 |
| `firmware/via/md600_alpha_rgb_v3.json` | VIA Design에서 가져올 V3 정의 |
| `firmware/via/README_KO.md` | VIA 연결·레이어·저장 확인 |
| `firmware/experimental_binaries` | 좌·우 BIN/HEX, SHA-256 포함 빌드 명세 |
| `firmware/README_KO.md` | 기능, 기본 Fn 조합, 빌드 재현 |
| `HARDWARE_KO.md` | 칩·핀 매핑·확실성·제조사 분석 출처 |
| `VALIDATION_KO.md`, `validation` | 수행한 검사와 실제 결과 |
| `SHA256SUMS.txt` | 압축 안의 개별 파일 무결성 목록 |

## Mac에서 시작

1. [Releases](https://github.com/yangbooom/md600-alpha-qmk-via/releases)의 설치 ZIP 전체를 압축 해제하십시오. 소스만 받은 경우 저장소 최상위 폴더에서 `bash macos/Launch.command`를 실행하십시오. 같은 위치에서 `python3 macos/build_app.py`로 앱을 생성할 수도 있으며, 이 명령은 실행 권한도 설정합니다. `.app`만 Applications로 복사해도 앱 내부의 펌웨어·의존성은 함께 이동합니다. 외부 가이드는 원래 폴더에 남아 있습니다.
2. **일반 CPython 3.9~3.14**가 필요합니다. 없으면 [Python 공식 Mac 다운로드](https://www.python.org/downloads/macos/)에서 **일반 CPython 3.14 universal2**를 설치하십시오. 3.15와 free-threaded 빌드는 동봉한 의존성 대상이 아닙니다. Python 본체는 ZIP에 들어 있지 않습니다.
3. 배포 ZIP에서는 `macos/MD600_Alpha_Installer.app` 또는 `macos/Launch.command`를 여십시오. 소스에서는 저장소 최상위 폴더에서 `bash macos/Launch.command`를 실행하십시오. 처음에는 동봉한 Intel/Apple Silicon용 HID 라이브러리로 사용자 전용 실행 환경을 준비합니다. Homebrew·커널 드라이버·관리자 권한을 요구하지 않습니다.
4. 다른 입력용 키보드를 준비하고 VIA를 닫으십시오. 업데이트할 **한쪽만 PC용 USB 포트로 Mac에 연결**합니다. 오른쪽을 먼저 설치한 뒤 왼쪽을 설치하는 순서로 진행하십시오. 좌우 연결 포트와 PC 포트를 혼동하지 마십시오.
5. 메뉴 **1 장치 목록**, **2 정보/상태**, **3 공식 복구 파일 준비**, **4 백업**을 순서대로 확인하십시오. 복구 파일은 처음에 인터넷으로 공식 ZIP을 받아 해시를 검사합니다.
6. 메뉴 **5 QMK/VIA 설치**에서 R 또는 L을 선택합니다. 도구가 표시하는 대상·파일 해시를 확인하고 화면의 확인 문구를 입력하면 기록을 시작합니다. 이 확인은 실제 키보드 펌웨어를 바꾸는 마지막 단계입니다.
7. 두 쪽 모두 설치하고 다시 연결한 뒤, 왼쪽 PC용 USB로 Mac에 연결합니다. 전체 키 입력을 먼저 확인하고 VIA를 설정하십시오.

앱은 서명·공증되지 않았습니다. macOS가 개발자를 확인할 수 없다고 표시하면 [Apple 안내](https://support.apple.com/en-us/102445)에 따라 해당 앱의 실행 허용을 검토하십시오. 이 패키지는 보안 기능을 일괄 해제하거나 quarantine 속성을 자동 제거하지 않습니다.

### 메뉴 3에서 인증서 오류가 났다면

`CERTIFICATE_VERIFY_FAILED`는 공식 복구 ZIP의 HTTPS 인증서를 확인하지 못한 오류입니다. **메뉴 3은 USB 장치를 열거나 키보드 펌웨어를 변경하지 않습니다.** 0.2.1에서는 macOS 기본 다운로드 도구로 인증서를 검증하고, 받은 파일의 크기와 고정 SHA-256을 검사합니다.

기존 메뉴에서 **0 종료**를 선택한 뒤, 새 ZIP의 `macos/MD600_Alpha_Installer.app` 또는 `macos/Launch.command`를 여십시오. 시작 화면의 **0.2.1**을 확인하고 **3 공식 복구 파일 준비**를 다시 선택합니다. 네트워크·프록시·인증서 문제가 계속되면 [인증서 오류 대응](macos/docs/MACOS_GUIDE_KO.md)의 기존 Python 인증서 설정 및 공식 ZIP 직접 가져오기 절차를 확인하십시오.

## VIA 연결

Chrome 또는 Edge에서 [VIA](https://usevia.app/)를 엽니다. Settings에서 **Show Design tab**을 켜고 Design에서 V2 옵션을 끈 뒤 `firmware/via/md600_alpha_rgb_v3.json`을 가져오십시오. Configure의 **Authorize device**에서 왼쪽 실험용 키보드 `4D41:A600`을 선택합니다.

Layer 0~3을 편집할 수 있습니다. 기본 Layer 1은 Fn이고, 두 Fn 중 하나에는 `MO(1)`을 남겨 두십시오. 마지막 변경 후 2초 이상 기다린 뒤 Mac 메뉴 2의 `eeprom_flags=5`, `eeprom_error_code=0`으로 저장 완료를 확인합니다. VIA를 연결할 때에는 USB를 쓰고, 저장된 키맵은 Bluetooth에서도 사용합니다.

## Bluetooth와 RGB

`Fn+Q/W/E`는 슬롯 1/2/3, `Fn+B`는 Bluetooth 출력, `Fn+U`는 USB, `Fn+A`는 자동입니다. 새 페어링은 **Fn+P를 2초 유지**하며 현재 슬롯의 본딩을 교체합니다. 설치 도구는 Nordic 펌웨어에 기록하지 않으며 시작할 때 자동으로 페어링 정보를 삭제하지 않습니다.

`Fn+T`는 RGB on/off, `Fn+R`은 효과, `Fn+V/C`는 밝기입니다. 전체 키 조합은 `firmware/README_KO.md`에 있습니다. 3분간 입력이 없으면 조명을 끄고 가볍게 유휴 상태로 전환합니다. 순정 깊은 절전과 같은 소비전력·사용 시간은 확인하지 않았습니다. 배터리 잔량은 ADC 기반 추정치이며 ADC 장애 시 Bluetooth 화면에 마지막 정상 값이 남을 수 있습니다.

## 복구와 검증 범위

메뉴 **6 공식 순정 펌웨어 복구**는 공식 R V1.02.00과 L V1.02.06(기본)으로 복구합니다. 왼쪽은 2023-09 공식 배포본의 V1.02.04도 고를 수 있습니다. 한 실기기에서 DIP 1(Mac 배열)은 V1.02.04에서만 동작했습니다. 이 선택지는 0.2.1 이후 소스에 있으며, 0.2.1 릴리스 ZIP에는 없습니다.

복구 대상은 사용자의 원래 설치 버전과 다를 수 있습니다. 순정 앱은 전체 flash read 명령이 확인되지 않아 최초 백업은 장치 정보·version metadata 중심입니다. 전체 기존 펌웨어 백업으로 표시하지 않습니다. QMK로 전환된 뒤에는 제한된 앱 읽기 API로 바이트와 SHA-256을 검증할 수 있습니다.

복구 쓰기는 IAP가 USB로 나타나야 진행됩니다. 순정 앱이나 QMK가 보이면 도구가 IAP 진입을 시도하지만, 왼쪽 설정 저장 오류 `maintenance_error=5`가 있으면 재시작이 거절될 수 있습니다. USB로 전혀 열거되지 않는 고장까지 자동 복구한다고 주장하지 않습니다. 왼쪽을 순정으로 복구하면 VIA 설정 영역을 원래 코드가 덮어씁니다. 양쪽 프로토콜을 맞추기 위해 좌·우를 함께 같은 계열로 복구하십시오.

실기기 보고에는 동작 성공, 순정 복구 절차, 펌웨어 버전별 DIP 1 동작 차이가 기록되어 있습니다. 개별 키, 무선 슬롯·유휴 복귀, 저장 지속성, RGB 부하·밝기, 실제 전원 차단 복구의 세부 시험 기록은 아직 없습니다. 자동 검사 결과는 [검증 기록](VALIDATION_KO.md), 실기기 보고 범위는 [하드웨어 테스트](docs/HARDWARE_TESTING.md)에 정리했습니다.
