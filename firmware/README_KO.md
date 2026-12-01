# MD600 Alpha RGB — QMK + VIA 0.2.0

2026-11-30 · Mistel MD600 **Alpha RGB** 전용 실험용 포트

좌·우 QMK 이미지, VIA 4레이어, 지속 키맵 저장, RGB, 순정 Nordic Bluetooth 모듈용 드라이버, 배터리 ADC, 가벼운 유휴 모드를 구현했습니다. 좌·우 타깃을 실제 ARM 컴파일러로 빌드했습니다. 2026-12-01에 MD600 Alpha RGB 실기기 동작 성공 보고 1건을 받았습니다. 같은 사용자는 순정 복구에 별도 절차가 필요했고 DIP 스위치가 동작하지 않았다고 추가로 보고했습니다. 현재 QMK 포트에는 순정 DIP 기능이 구현되어 있지 않습니다.

[기능별 시험 기록과 한계](../docs/HARDWARE_TESTING.md)를 참고하세요. 정확한 별도 복구 방법, 메뉴 6의 결과, DIP 확인 당시 펌웨어 상태는 제공되지 않았습니다. 각 키·Bluetooth의 개별 시험 결과도 제공되지 않았습니다. 칩 표면 각인, 회로 전압, RGB 부하 제어와 순정 깊은 절전의 전력 특성은 실물 확인이 필요합니다.

Mac 설치는 패키지 최상위 `START_HERE.html`과 `macos/docs/MACOS_GUIDE_KO.md`를 참조하십시오. 제조사 IAP를 사용하는 이미지이므로 QMK Toolbox의 일반 DFU 절차로 설치하지 않습니다. Nordic 모듈과 원본 IAP 부트로더는 기록 대상에 포함하지 않습니다.

## 구현 범위

| 항목 | 구현과 한계 |
|---|---|
| 64키 스캔 | 순정에서 복원한 drive/sense/극성/AF를 사용합니다. 원본과 새 ARM 코드를 에뮬레이션해 대조했습니다. |
| USB·좌우 링크 | 전체 키맵은 왼쪽 마스터가 처리합니다. CRC 프레임으로 오른쪽 키와 왼쪽 RGB 색상을 교환합니다. 양쪽 모두 이 패키지의 이미지가 필요합니다. |
| Bluetooth | 순정 Nordic 펌웨어를 유지하고 초기화, 3슬롯, 명시적 재페어링, ACK/재전송, 키 이벤트, 재연결을 구현했습니다. |
| VIA | 왼쪽 `4D41:A600`용 수동 가져오기 V3 JSON을 제공합니다. 공식 VIA 등록 모델이라는 뜻은 아닙니다. |
| 저장 | 4레이어·8매크로, 2,048바이트 논리 EEPROM, 2은행 CRC 저널을 사용합니다. 마지막 변경 1초 후 저장합니다. |
| RGB | 64 LED 매핑, 순정 감마·직렬 파형·타이머, 매트릭스와 핀 공유, 오른쪽 전송을 구현했습니다. 밝기·깜빡임·발색은 미측정입니다. |
| 배터리 | PA0의 순정 ADC 설정으로 측정하고 범위를 검사합니다. 잔량은 순정 방전 경로에서 유도한 추정치이며 보정된 연료 게이지가 아닙니다. |
| 유휴·복귀 | 3분간 입력이 없으면 RGB를 끄고 4ms 간격으로 스캔합니다. 키 입력으로 복귀합니다. 순정 깊은 절전과 동일한 배터리 사용 시간을 주장하지 않습니다. |
| 무선 복귀 | 연결 상태 4까지 입력을 보관하며, 비활성 상태가 새로 보고되면 두 번째 키를 기다리지 않고 재연결을 준비합니다. 버퍼는 유한합니다. |
| Mac 도구 | Alpha IAP 식별, 백업, 앱 검사, metadata 최종 기록·확인, 순정 L/R 복구 시도, QMK 재부팅 후 바이트 읽기 검증을 구현했습니다. 사용자 동작 성공과 별도 순정 복구 절차 필요 보고가 있습니다. 메뉴 6의 시도·결과와 OS·HID 단계별 로그는 미제공입니다. |
| 제외된 기능 | Vial, NKRO, 마우스 키, 순정 DIP·온보드 프로그래밍 매크로 재현. 기본 6키 + modifier report입니다. |

`4D41:A600/A601`은 로컬 실험용 식별자이며 등록된 VID 또는 Mistel 공식 식별자라는 주장이 아닙니다. 순정 앱·IAP의 `04D9` 식별자는 별도입니다.

## 기본 키맵

QWERTY이며 좌우 B·Space·Fn을 별도 키로 유지합니다. GUI는 Mac의 Command, Alt는 Option입니다. 순정 프로그래밍 키 위치는 Right GUI로 설정했습니다. Layer 0은 기본, Layer 1은 Fn, Layer 2·3은 투명한 추가 레이어입니다.

| 조합 | 동작 |
|---|---|
| Fn + Q / W / E | Bluetooth 슬롯 1 / 2 / 3 |
| Fn + P를 2초 유지 | 현재 슬롯 재페어링, 해당 슬롯의 기존 본딩 대체 |
| Fn + U / B / A | USB / Bluetooth / 자동 출력 |
| Fn + T / R | RGB 켜기·끄기 / 다음 효과 |
| Fn + F / D | 색상 증가 / 감소 |
| Fn + V / C | 밝기 증가 / 감소 |
| Fn + S / X | 채도 증가 / 감소 |
| Fn + 1–0, `-`, `=` | F1–F12 |
| Fn + I / J / K / L | 위 / 왼쪽 / 아래 / 오른쪽 |
| Fn + Backspace / Esc | Delete / Grave |
| Fn + `[` / `]` | Home / End |
| Fn + `,` / `.` | Page Down / Page Up |
| Fn + H / N / M | 음소거 / 볼륨 낮춤 / 볼륨 높임 |

RGB 효과는 단색, Breathing, Cycle All, Cycle Left Right입니다. 기본 밝기는 96/255입니다. VIA에서 두 Fn 키를 모두 바꾸지 말고 하나에는 `MO(1)`을 남겨 두십시오. VIA 구성은 USB로 하며, 저장된 키맵은 Bluetooth 입력에도 적용됩니다.

## 저장과 메모리

왼쪽 앱은 `0x3200`에서 시작해 `0xDC00` 이전에 끝납니다. `0xDC00–0xEFFF`는 명시적으로 예약한 설정 공간이며 순정 왼쪽 앱 안에 있던 주소입니다. 공장 데이터에서 빈 공간을 추측하지 않았습니다. 비활성 은행을 먼저 쓰고 검증 후 commit word를 마지막에 기록하며 이전 유효 은행을 남깁니다.

실제 FMC geometry·보호·클록이 다르면 기록을 거부합니다. VIA에서 키가 바뀐 것만으로 플래시 저장 성공을 알 수 없습니다. 변경 후 2초 이상 기다리고 Mac 상태에서 `eeprom_flags=5`, `eeprom_error_code=0`을 확인하십시오. QMK→QMK 업데이트는 새 앱 길이만 지워 저널을 보존합니다. 순정 복구는 이 영역에 원래 앱을 다시 쓰므로 VIA 설정이 초기화됩니다.

실제 빌드 크기·해시·끝 주소는 `experimental_binaries/build_manifest.json`에 있습니다. ELF 검사로 flash operation의 SRAM 배치, 외부 Flash 호출 부재, 앱·저널 경계를 확인합니다. 저장 중의 실제 지연과 UART 여유는 실물 시험 대상입니다.

## 빌드 재현

| 구성 요소 | 고정 값 |
|---|---|
| QMK fork | `https://github.com/jpsutton/qmk_firmware.git` |
| QMK commit | `8ce2bbd33b9399e1beeb46a03ad27d022ce2416e` |
| ChibiOS | `6170ddf92d55be54c89b708d1882eea229edeb2c` |
| ChibiOS-Contrib | `5a9ad82b6ba4f649cdb800e8c2bbc9be2d3ce767` |
| 컴파일러 | Arm GNU Toolchain 14.3.Rel1 / GCC 14.3.1 |
| QMK CLI | 1.2.0 |
| 타깃 | `mistel/md600_alpha/left:default`, `mistel/md600_alpha/right:default` |

설치에는 컴파일러가 필요하지 않습니다. 코드를 수정할 개발자만 QMK 빌드 환경을 설치하고 `arm-none-eabi-gcc`, `qmk`를 PATH에 설정한 뒤 ZIP 최상위에서 아래를 실행합니다.

```sh
git clone https://github.com/jpsutton/qmk_firmware.git qmk_reference
git -C qmk_reference checkout 8ce2bbd33b9399e1beeb46a03ad27d022ce2416e
git -C qmk_reference submodule update --init lib/chibios lib/chibios-contrib
python3 firmware/build.py qmk_reference
python3 firmware/verify_artifacts.py
```

`build.py`는 다른 내용의 기존 포트를 덮어쓰지 않습니다. `qmk_overlay`를 직접 수정하거나, `common`, `keymap.c`, `make_overlay.py`를 수정하고 `python3 firmware/make_overlay.py`로 overlay를 생성하십시오. 두 편집 경로를 섞지 마십시오. VIA는 왼쪽 보드 설정에서 활성화되므로 keymap 이름은 `default`입니다.

## 수행한 소프트웨어 검증

- 실제 ARM 빌드, BIN/HEX 주소·헤더·해시, ELF 메모리 검사
- CRC, 부분 UART 쓰기, ACK·재시도, 탭 이벤트, 오프라인 입력·슬롯 변경 검사
- 좌우 링크 손상 프레임, 부분 송신, 100ms timeout의 키 해제 검사
- 3,681개 모의 전원 차단, 저장본 오염 복구, generation 순환·범위 검사
- 공식 `@the-via/reader` 1.14.3의 V3 스키마·변환, 전체 64키 좌표 검사
- 순정 RGB Thumb와 새 C의 감마·채널·직렬 파형·타이머 대조, 분할 프레임의 원자적 적용 검사
- 순정 ADC와 새 ARM 코드의 초기화·timeout·유효성·회복·시간 순환 검사
- Mac 모의 HID 전송에서 잘못된 모델·이미지·범위·checksum·읽기 불일치 거부 검사

결과 JSON은 이 디렉터리와 `notes`, `macos/tests`에 있습니다. 실물 설치 성공이나 무선·배터리 성능 측정값은 아닙니다.

```sh
python3 firmware/tests/run_native_tests.py --sanitize
python3 firmware/tests/run_eeprom_tests.py --sanitize
npm ci --prefix firmware/tests/via_reader_check --ignore-scripts
node firmware/tests/validate_via.js
python3 -m unittest discover -s macos/tests -v
```

원본과 비교하는 에뮬레이션은 공식 ZIP에서 추출한 입력과 Unicorn/Capstone이 추가로 필요합니다. 제조사 바이너리를 재배포하지 않으며 `static/inspect_alpha.py`와 `macos/software/prepare_stock.py`에 입력 해시·출처가 있습니다. 칩·배선은 `HARDWARE_KO.md`, 상세 역분석 주소는 `notes`를 참조하십시오.
