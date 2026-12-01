# MD600 Alpha RGB macOS 설치 도구

설치 도구 0.2.1 · 2026-12-01 · 포함된 실험용 QMK 펌웨어 0.2.0

이 폴더는 원래 Alpha IAP 부트로더를 사용하는 설치·복구 프로그램입니다. 2026-12-01에 MD600 Alpha RGB 실기기 동작 성공 보고 1건을 받았습니다. 후속 상세 보고에서 메뉴 6이 양쪽 앱을 쓰고 IAP 검사를 통과했습니다(왼쪽은 앱 시작 단계에서 멈춰 부팅 후 확인을 수동으로 했습니다). 다만 왼쪽 V1.02.06에서는 DIP 1(Mac 배열)이 동작하지 않았고, 원래 버전 V1.02.04를 쓰자 동작했습니다. 메뉴 6에서 왼쪽 V1.02.04를 고를 수 있습니다. 현재 QMK 포트는 순정 DIP 기능을 구현하지 않았습니다.

이 결과는 키보드 1대의 결과입니다. 자동 프로토콜·파일 검사는 Linux에서 수행했습니다. [실기기 보고 범위](https://github.com/yangbooom/md600-alpha-qmk-via/blob/main/docs/HARDWARE_TESTING.md)를 참고하세요.

## 시작

1. Python.org의 **일반 CPython 3.14 macOS universal2**를 설치합니다. 지원 범위는 3.9–3.14입니다. Python 3.15와 free-threaded 빌드는 이 배포본에 포함된 HID 라이브러리로 지원하지 않습니다.
2. 배포 ZIP의 `MD600_Alpha_Installer.app`을 응용 프로그램 폴더에 복사한 뒤 실행합니다. ZIP에서는 `Launch.command`를 직접 열어도 됩니다. 소스에서는 저장소 최상위 폴더에서 `bash macos/Launch.command`를 실행합니다. 같은 위치에서 `python3 macos/build_app.py`로 앱을 생성할 수도 있으며, 이 명령은 실행 권한도 설정합니다. 앱은 Terminal에서 메뉴를 엽니다.
3. 메뉴의 장치 목록·정보·백업부터 확인합니다. QMK 설치를 선택하면 공식 순정 복구 파일을 먼저 준비합니다.
4. 한 번에 왼쪽 또는 오른쪽 하나를 USB로 Mac에 직접 연결합니다. 설치 시 화면에 나온 기기·이미지·백업 위치를 확인하고 해당 확인 문구를 입력합니다.

앱에는 Python 자체가 들어 있지 않습니다. Intel/Apple Silicon용 `hidapi 0.15.0` wheel 12개가 들어 있으며, Python 준비 후에는 HID 라이브러리를 인터넷 없이 설치합니다. 최초 순정 복구 파일 준비에는 공식 배포 사이트 연결이 필요합니다.

### 0.2.1: 복구 파일 다운로드의 인증서 오류 대응

macOS에서 공식 ZIP은 기본 다운로드 도구 `/usr/bin/curl`로 받습니다. HTTPS 인증서 검증, HTTPS만 허용하는 리다이렉트, 파일 크기와 고정 SHA-256 검사를 적용합니다. 전송 제한 시간은 45초입니다. 인증서나 네트워크 확인에 실패하면 중단합니다.

기존 버전의 메뉴 **3**에서 `CERTIFICATE_VERIFY_FAILED`가 발생했다면 그 작업은 USB에 접근하거나 펌웨어를 변경하지 않았습니다. **0 종료** 후 새 ZIP의 앱 또는 `Launch.command`를 실행하고, 시작 화면의 **0.2.1**을 확인한 뒤 **3 공식 복구 파일 준비**를 다시 선택하세요. 백업과 기존 실행 환경을 지울 필요는 없습니다.

자세한 절차와 실패 시 복구는 [macOS 설치 가이드](docs/MACOS_GUIDE_KO.md), 검증 범위와 프로토콜 근거는 [프로토콜 근거](docs/PROTOCOL_EVIDENCE.md)를 확인하세요.

## 주요 파일

| 파일 | 용도 |
|---|---|
| `MD600_Alpha_Installer.app` | 소스·HID 라이브러리·L/R 펌웨어가 들어 있는 macOS Terminal 실행 앱 |
| `Launch.command` | ZIP에서는 직접 여는 메뉴. 소스에서는 저장소 최상위에서 `bash macos/Launch.command`로 실행합니다. |
| `Install_Dependencies.command` | Python 가상환경과 동봉한 HID 라이브러리만 준비 |
| `software/alpha_installer.py` | 장치 조회·백업·설치·검증·재시작 CLI |
| `software/prepare_stock.py` | 공식 ZIP 해시 확인, L/R 순정 복구 이미지 추출 |
| `tests/test_installer.py` | 물리 USB를 열지 않는 프로토콜·실패 처리 테스트 |
| `../firmware/common/alpha_maintenance.c` | QMK용 읽기·상태·부트로더 진입 기능 |
| `wheels/manifest.json` | 동봉한 wheel의 SHA-256, 출처, 아키텍처, 최소 macOS 태그 |

원래 IAP 부트로더와 Nordic 블루투스 모듈은 쓰기 대상에 포함하지 않습니다. 순정 펌웨어의 전체 바이너리 백업을 제공한다고 주장하지 않습니다. 순정에서는 공개된 메타데이터만 읽고, 이 패키지의 QMK 설치 후에는 앱 영역도 읽을 수 있습니다.
