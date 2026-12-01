# 검증 결과와 실제 사용 전 확인 범위

패키지·Mac 설치 도구 0.2.1 · 2026-12-01 · QMK 펌웨어 0.2.0

소스 구현, 좌·우 ARM 빌드와 아래의 소프트웨어 검증을 통과했습니다. 2026-12-01에 MD600 Alpha RGB 실기기 동작 성공 보고 1건을 받았습니다. 같은 사용자는 후속 피드백에서 순정 펌웨어 복구에 별도 절차가 필요했고 DIP 스위치가 동작하지 않았다고 보고했습니다.

자동 검사 실행 환경은 Linux였으며 물리 USB 접근이나 펌웨어 기록을 수행하지 않았습니다. 사용자 실기기 보고는 별도의 관찰입니다. 세부 기능 체크리스트, OS·Python 버전, 장치 로그는 제공되지 않았습니다. [실기기 보고](docs/HARDWARE_TESTING.md)에 확인 범위를 기록했습니다.

순정 복구의 구체적인 절차·도구·최종 결과와 메뉴 6의 시도·결과는 아직 확인되지 않았습니다. 이 보고는 메뉴 6의 실물 복구 성공을 입증하지 않습니다. 순정 DIP 기능은 현재 QMK 포트에 구현하지 않았으며, 사용자가 DIP를 확인한 시점의 펌웨어 상태는 제공되지 않았습니다. 아래의 빌드·모의 검사 결과는 이 두 문제의 해결 결과가 아닙니다.

## 최종 바이너리

| 항목 | 왼쪽 | 오른쪽 |
|---|---|---|
| BIN 크기 | 37,344바이트 | 27,056바이트 |
| 시작 / 끝(미포함) | `0x3200` / `0xC3E0` | `0x3200` / `0x9BB0` |
| 실제 ELF의 USB ID | `4D41:A600` | `4D41:A601` |
| 제품 문자열 | MD600 Alpha RGB left experimental | MD600 Alpha RGB right experimental |
| Raw HID | usage page `FF60`, usage `61`, 입출력 32바이트 | 동일 |
| BIN SHA-256 | `ac4cef2e54df627ab7e9e23976d90c4a619a171ea22f2f86564ed3357bc54658` | `eb3c7b593ae3e4cd9fce0245fd33c4c12cc9d120bb4053008d5f2a0023d6cab0` |

왼쪽 load image와 journal 시작 `0xDC00` 사이 여유는 **6,176바이트**입니다. flash operation은 SRAM `0x2000102C`의 212바이트 함수이며, 외부 호출이 없고 literal/branch가 함수 내부에 있습니다. 설정 저널 RAM 2,076바이트, 할당한 main/process stack 합계 3,072바이트, heap 영역 6,356바이트입니다. 이 값은 링크 결과이며 실제 최악 stack 사용량 측정은 아닙니다.

## 수행한 검사

| 검사 | 결과 | 근거 파일 |
|---|---|---|
| 좌·우 ARM 빌드 | 성공 | `firmware/build_logs/v2-final-build.log` |
| BIN/HEX 헤더·주소·해시 | 통과 | `firmware/artifact_validation.json` |
| 실행 파일의 USB descriptors | 양쪽 VID/PID·이름·32바이트 Raw HID 통과 | `firmware/usb_descriptor_validation.json` |
| Flash 루프 SRAM 배치·주소 경계 | 통과 | `firmware/eeprom_elf_validation.json` |
| BT·링크·유휴·잔량 계산 | ASan/UBSan 통과, 왼쪽 링크 561 / 오른쪽 12 검사 | `firmware/native_validation.json` |
| EEPROM 전원 차단 모의 | **3,681개** 중단 지점 및 오염·wrap·범위·무변경 검사 통과 | `firmware/eeprom_validation.json` |
| VIA V3 | 공식 reader 1.14.3 스키마·변환·64키 좌표 통과 | `firmware/via_validation.json` |
| RGB 원본 대조 | 채널 58, 뱅크 파형 14, 명령 6, 타이머 2, 순번 wrap 260프레임 통과 | `firmware/notes/rgb_stock_test_results.json` |
| ADC 원본 대조 | 실제 stock Thumb와 새 ARM C 초기화·timeout·오류·복구 검사 통과 | `firmware/notes/battery_stock_test_results.json` |
| Mac 설치기·복구 다운로드 | Linux 모의 HID 19개 + 다운로드 회귀 10개, **29/29 통과** | `macos/validation.json` |
| 공식 복구 ZIP·캐시 | 실제 공식 ZIP의 크기·해시·추출 및 캐시 재검증 | `macos/tls_integration_validation.json` |
| 앱 구성·의존성·묶음 | 소스·이미지·manifest·wheel 해시·실행 권한·가이드 링크 검사 | `validation/package_validation.json` |

Mac 테스트는 잘못된 모델·반쪽·이미지·백업, Nordic 제외, Flash 범위, timeout, 잘못된 쓰기 주소 ACK, CRC 실패, commit 손상, IAP 버전 읽기 미지원, readback 실패, 조건부 serial 비교, 유효하지 않은 잔량 표시를 포함합니다. 공식 복구 추출은 확보한 실제 제조사 ZIP으로 확인했습니다. 앱의 구조·Python/bash 구문은 검사했지만 macOS에서 실행하지 않았습니다.

0.2.1에서는 Python 인증서 오류가 있어도 macOS 기본 다운로드 경로를 선택하는지, curl의 인증서 오류·시간 초과·잘못된 파일 크기·해시에서 중단하는지, 기존 복구 파일을 보존하는지, 직접 가져온 ZIP과 캐시를 다시 검증하는지 검사했습니다. 이 10개 회귀 테스트는 네트워크와 curl 응답을 모의했습니다. 실제 공식 ZIP 추출 및 다운로드 시도의 결과는 `macos/tls_integration_validation.json`에 구분해 기록했습니다. macOS에서 실제 실행한 결과로 해석하지 마세요. 좌·우 QMK BIN은 0.2.0과 바이트 단위로 동일합니다.

VIA 스키마 검사 시 의존 라이브러리가 시작하면서 내는 220개 deprecated/strict 경고를 기록했습니다. Alpha 정의의 스키마 실패로 처리된 것은 아닙니다. 실제 브라우저가 USB 장치를 열고 키맵을 왕복 변경하는 시험은 아직 하지 않았습니다.

## 통합 중 발견하여 수정한 문제

1. VIA reader가 `FEED` VID를 거부하여 로컬 실험 VID `4D41`로 변경했습니다.
2. pinned QMK의 child→parent JSON 병합으로 오른쪽 PID·이름과 EEPROM 설정이 덮이는 문제를 수정했습니다. 최종 ELF 바이트로 재확인했습니다.
3. QMK에서 선택한 RGB 효과만 enum에 들어가 VIA의 전체 효과 메뉴와 번호가 어긋났습니다. 현재 빌드의 실제 효과 0~4에 맞는 메뉴로 교체했습니다.
4. 무선 inactive 상태가 첫 입력 이후 도착하는 경우에도 큐의 입력으로 재연결을 준비하도록 수정했습니다. 연결되지 않은 상태의 ACK만으로 키를 버리지 않습니다.
5. metadata 쓰기 ACK와 읽기 검증을 분리했습니다. IAP 읽기 지원은 erase 전에 확인하고, 지원하면 commit 뒤 읽습니다. 미지원이면 그 사실을 기록하고 앱 시작 후 가능한 읽기 검증을 수행합니다.
6. 0.2.1: macOS에서 Python의 미설정 인증서 저장소 때문에 공식 복구 ZIP 다운로드가 실패하는 경로를 수정했습니다. 시스템 curl의 HTTPS 검증과 기존 고정 해시 검사를 사용합니다.

## 세부 실기기 기록이 없는 항목

- 사용자의 실제 PCB 리비전·칩 각인·전압·도통
- IAP 재시작·지우기·쓰기·부팅 단계별 로그, macOS HID 권한 설정, 실패 후 순정 복구
- 모든 키 입력, 실제 케이블 분리·노이즈·동시 USB/Bluetooth 동작
- 3개 무선 슬롯의 실제 연결·재페어링, 장시간 유휴 후 첫 입력
- Flash 저장 중 UART 지연, 실제 전원 차단, Flash 내구성·보호 비트
- RGB 전류·부하 제어·밝기 균일도·플리커, 실제 스캔 속도
- 배터리 잔량 보정·충전 상태·부하 보상, 순정 깊은 절전·동일 사용 시간

따라서 이 파일의 “통과”는 표에 적은 검사 범위에만 해당합니다. 자동 검사 결과를 사용자 실기기 보고 이상의 기능별 검증으로 확대할 수 없습니다. 실제 설치를 수행할 때 도구는 대상·해시와 기록 직전 확인 문구를 보여 주며, 검증 실패를 성공으로 표시하지 않습니다.
