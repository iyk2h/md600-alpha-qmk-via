# Hardware testing and reports

## Reported result

| Field | Recorded value |
|---|---|
| Report date | 2026-12-01, Asia/Seoul |
| Device | Mistel MD600 Alpha RGB |
| Operation | One user reported successful operation on an actual keyboard. |
| Stock restoration | The user reported that a separate procedure was required. |
| DIP switches | The user reported that they did not work. |
| Separate restoration procedure | See the detailed follow-up report |
| Menu `6` attempt, result, and failure cause | See the detailed follow-up report |
| Firmware state during the transition and DIP observation | See the detailed follow-up report |
| Evidence type | User report |
| Package available at the time | Installer 0.2.1, firmware 0.2.0 |
| Exact flashed image hashes | Not supplied in the report |
| PCB revision and chip markings | Not supplied |
| macOS and Python versions | Not supplied |
| Device logs and feature checklist | Not supplied |

The follow-up records two limits alongside the working-device report. The detailed follow-up report gives the separate procedure and the firmware state.

Stock DIP-switch functions are not implemented in the QMK source. That implementation limit and the reported symptom are separate facts. The detailed report shows that the switches were tested on stock firmware, not on QMK.

No complete feature checklist was supplied. The software validation JSON files record Linux builds and simulations. Their `hardware_flashing_performed: false` fields describe those runs and remain accurate.

## Detailed follow-up report

A follow-up from one keyboard gives the recovery steps and the firmware state during the DIP observation. The sources are device output, installer logs, and user observation on 2026-12-01.

| Field | Recorded value |
|---|---|
| Host | macOS on Apple silicon, python.org Python 3.12, bundled `hidapi` 0.15.0 |
| Original stock firmware | Left V1.02.04, right V1.02.00, read from the version page before the first write |
| QMK installation | Both halves, firmware 0.2.0. The QMK readback of the installer matched each image. |
| QMK operation | The user saw normal key input, the Fn layer, RGB, and Bluetooth. VIA storage was not recorded. |
| Reset requests | Bootloader entry from the stock application and application start after a verified write stopped with `Short HID write`. The half changed mode each time. |
| Menu `6` | Both halves passed the IAP sum and CRC checks and the version-page readback. The right half ended with `complete: true`. The left half stopped at application start. A manual version-page read after boot matched. |
| DIP after menu `6` | Left V1.02.06 and right V1.02.00, with switches 1 and 3 on. Switch 3 worked: Caps Lock sent `left_control`. Switch 1 did not work: the key to the left of the space bar sent `left_option`. |
| Separate procedure | Left V1.02.04 from the official 2023-09 Archisite ZIP, written with the original version page. After this write, switch 1 worked again. |

The key codes came from Karabiner-EventViewer, with Karabiner modification off for this keyboard.

The 2024-02 vendor notes list one DIP change. Switch 4 changed from a left Windows/Alt swap to a left Fn/Ctrl swap. The notes do not mention switch 1. On this keyboard, switch 1 (Mac layout) swapped the left Windows and Alt keys only on V1.02.04. This result comes from one keyboard. Other units and PCB revisions are not tested.

Menu `6` can restore the left half to V1.02.04. The default stays V1.02.06.

## 한국어 요약

2026-12-01에 MD600 Alpha RGB 실기기 동작 성공 보고 1건을 받았습니다. 후속 피드백에서는 순정 펌웨어 복구에 별도 절차가 필요했고 DIP 스위치가 동작하지 않았다고 보고했습니다. 정확한 복구 절차, 메뉴 6의 시도·결과·실패 원인, 전환 과정과 DIP 확인 시점의 펌웨어 상태는 제공되지 않았습니다.

당시 제공된 패키지는 설치 도구 0.2.1과 QMK 펌웨어 0.2.0입니다. 실제 사용한 파일 해시, OS·Python 버전, PCB 리비전, 기능별 체크리스트와 로그는 보고에 포함되지 않았습니다.

이 보고를 메뉴 6의 실물 복구 성공이나 모든 키·Bluetooth 슬롯·VIA 저장·RGB의 개별 시험 완료로 확대하지 않습니다. 순정 DIP 기능 미구현은 QMK 코드의 기존 한계이며, 사용자가 보고한 비동작 증상과 구분합니다. 자동 검사 기록의 물리 USB 미사용 표시는 해당 Linux 실행의 사실이며 사용자 보고와 모순되지 않습니다.

후속 상세 보고(같은 날, 키보드 1대)에서 원래 펌웨어는 왼쪽 V1.02.04, 오른쪽 V1.02.00이었습니다. QMK 0.2.0을 양쪽에 설치했고 설치 도구의 읽기 검증이 일치했습니다. 키 입력, Fn 레이어, RGB, Bluetooth가 동작했습니다.

메뉴 6으로 왼쪽 V1.02.06, 오른쪽 V1.02.00을 쓴 뒤 DIP 1·3을 켰습니다. 3(Caps Lock↔왼쪽 Ctrl)은 동작했지만 1(Mac 배열)의 왼쪽 Win·Alt 교환은 동작하지 않았습니다. 2023-09 공식 배포본의 왼쪽 V1.02.04를 원래 버전 페이지와 함께 쓰자 DIP 1이 다시 동작했습니다. 이것이 보고된 별도 복구 절차이며, 메뉴 6에 왼쪽 V1.02.04 선택지로 추가했습니다. 재시작 명령에서는 `Short HID write`가 표시되었지만 키보드는 매번 모드를 바꿨습니다.

## Add a useful report

Use the [hardware report form](https://github.com/yangbooom/md600-alpha-qmk-via/issues/new?template=hardware_report.yml). Include only tests that you actually performed.

| Area | Information to record |
|---|---|
| Device | Exact model, RGB variant, PCB revision if already known |
| Software | Package version, firmware hashes, operating system, Python version |
| Installation | Halves installed, tool used, final result, relevant error or success log |
| Keys | Keys tested on each half, modifiers, simultaneous keys |
| VIA | USB connection, key changes, storage status, persistence after a normal restart |
| Bluetooth | Slots tested, typing, reconnection, pairing changes |
| RGB | Effects, brightness, both halves, visible flicker |
| Idle behavior | Time idle, wake input, observed reconnection |
| Recovery | An existing failure and the actual recovery result, if one occurred |

Do not unplug a keyboard during a write to create a recovery test. A normal working-device report does not require a failure test.

Remove serial numbers, Bluetooth addresses, pairing data, account details, and personal paths before attaching logs. Do not post proprietary firmware dumps or downloaded vendor updater files.

## Open evidence gaps

The detailed report covers one keyboard. DIP behavior on other units and on left V1.03.02 still needs records. Specific records are still needed for different PCB revisions, every key, all Bluetooth slots, persistent VIA storage, and interrupted-write recovery. Battery calibration, deep-sleep power use, electrical timing, and flash endurance also require separate measurements.

The record includes both successful operation and the reported recovery and DIP limitations. It does not establish full feature coverage or recovery after an interrupted write.
