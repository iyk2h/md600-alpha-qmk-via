# Hardware testing and reports

## Reported result

| Field | Recorded value |
|---|---|
| Report date | 2026-12-01, Asia/Seoul |
| Device | Mistel MD600 Alpha RGB |
| Operation | One user reported successful operation on an actual keyboard. |
| Stock restoration | The user reported that a separate procedure was required. |
| DIP switches | The user reported that they did not work. |
| Separate restoration procedure | Not supplied |
| Menu `6` attempt, result, and failure cause | Not supplied |
| Firmware state during the transition and DIP observation | Not supplied |
| Evidence type | User report |
| Package available at the time | Installer 0.2.1, firmware 0.2.0 |
| Exact flashed image hashes | Not supplied in the report |
| PCB revision and chip markings | Not supplied |
| macOS and Python versions | Not supplied |
| Device logs and feature checklist | Not supplied |

The follow-up records two limits alongside the working-device report. It does not establish successful hardware recovery through installer menu `6`. The exact separate procedure and the firmware state during the transition remain unknown.

Stock DIP-switch functions are not implemented in the QMK source. That implementation limit and the reported symptom are separate facts. The report does not identify which firmware was active when the DIP switches were tested.

No complete feature checklist was supplied. The software validation JSON files record Linux builds and simulations. Their `hardware_flashing_performed: false` fields describe those runs and remain accurate.

## 한국어 요약

2026-12-01에 MD600 Alpha RGB 실기기 동작 성공 보고 1건을 받았습니다. 후속 피드백에서는 순정 펌웨어 복구에 별도 절차가 필요했고 DIP 스위치가 동작하지 않았다고 보고했습니다. 정확한 복구 절차, 메뉴 6의 시도·결과·실패 원인, 전환 과정과 DIP 확인 시점의 펌웨어 상태는 제공되지 않았습니다.

당시 제공된 패키지는 설치 도구 0.2.1과 QMK 펌웨어 0.2.0입니다. 실제 사용한 파일 해시, OS·Python 버전, PCB 리비전, 기능별 체크리스트와 로그는 보고에 포함되지 않았습니다.

이 보고를 메뉴 6의 실물 복구 성공이나 모든 키·Bluetooth 슬롯·VIA 저장·RGB의 개별 시험 완료로 확대하지 않습니다. 순정 DIP 기능 미구현은 QMK 코드의 기존 한계이며, 사용자가 보고한 비동작 증상과 구분합니다. 자동 검사 기록의 물리 USB 미사용 표시는 해당 Linux 실행의 사실이며 사용자 보고와 모순되지 않습니다.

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

The separate stock restoration procedure and menu `6` outcome still need documentation. The firmware state during the reported DIP behavior also remains unknown. Specific records are still needed for different PCB revisions, every key, all Bluetooth slots, persistent VIA storage, and interrupted-write recovery. Battery calibration, deep-sleep power use, electrical timing, and flash endurance also require separate measurements.

The record includes both successful operation and the reported recovery and DIP limitations. It does not establish full feature coverage or a proven recovery procedure.
