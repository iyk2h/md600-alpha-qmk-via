# MD600 Alpha RGB의 VIA 설정

이 정의는 동봉된 **실험용 QMK 펌웨어의 왼쪽 마스터**에 사용합니다. 순정 Mistel 펌웨어는 이 JSON을 가져오는 것만으로 VIA를 지원하지 않습니다. 공식 VIA 등록 모델이라는 의미도 아닙니다.

## Mac에서 열기

1. 양쪽의 실험용 펌웨어 설치를 마친 뒤 왼쪽 마스터의 PC용 USB 포트를 Mac에 연결하십시오. 좌우 연결 케이블도 연결하십시오.
2. WebHID를 지원하는 Chrome 또는 Edge에서 <https://usevia.app/>을 여십시오.
3. VIA의 Settings에서 **Show Design tab**을 켜십시오.
4. Design에서 **Use V2 definitions**가 꺼진 상태로 `md600_alpha_rgb_v3.json`을 가져오십시오.
5. Configure로 이동하여 **Authorize device**에서 MD600 Alpha 실험용 장치를 선택하십시오. 제품 이름이 달라도 USB ID가 `4D41:A600`인 왼쪽 펌웨어인지 확인하십시오.
6. Layer 0~3에서 키를 변경하십시오. 기본 Layer 0은 QWERTY, Layer 1은 Fn 기능이며 Layer 2~3은 추가 설정용입니다. 좌우 B, Space, Fn은 각각 별개의 키입니다.

VIA 구성 연결은 USB로 합니다. 저장된 키 배치는 펌웨어에서 적용되므로 Bluetooth로 입력할 때도 사용합니다. 두 Fn 키 모두 다른 키로 바꾸면 기존 Fn 조합을 사용할 수 없으므로, 적어도 하나에는 `MO(1)`을 남겨 두십시오.

## 저장 확인

변경은 즉시 RAM 키맵에 반영되고, 마지막 변경 후 **1초**가 지나면 내부 플래시에 저장합니다. 변경 직후 최소 **2초 동안 전원과 USB를 유지**하십시오. 실제 저장 실패는 VIA 화면만으로 판단할 수 없으므로 동봉된 Mac 도구의 상태 조회도 확인하십시오.

EEPROM 상태 `0x05`는 준비됨·유효 저장본 있음·미저장 변경 없음·오류 없음입니다. `0x02` 비트가 남아 있으면 저장 대기 중이고, `0x80` 비트 또는 오류 코드가 있으면 저장 성공으로 보시면 안 됩니다. 기기의 실제 FMC 페이지 크기·개수나 보호 상태가 맞지 않으면 기록을 거부합니다. 오류가 있을 때 칩 보호를 해제하거나 다른 주소로 강제로 기록하지 마십시오.

한 번의 저장에서는 5개 페이지를 지우고 새 스냅샷을 기록합니다. 해당 작업 동안 짧은 입력 지연이 생길 수 있습니다. 실제 저장 시간과 Bluetooth/UART의 동시 동작은 실물에서 추가 확인해야 합니다. 전원을 내리기 전에 마지막 저장을 완료하십시오. 이 패키지는 코드와 모의 전원 차단 시험을 통과했지만 실제 보드의 설치·재부팅·전원 차단 시험까지 완료했다는 뜻은 아닙니다.

## Bluetooth 키와 RGB

Custom 항목의 BT1/BT2/BT3는 저장된 슬롯을 선택합니다. **Pair는 2초 동안 누를 때 현재 슬롯의 기존 페어링을 교체**합니다. USB, BT, Auto는 입력 출력 대상을 선택합니다. JSON에 붙인 이름과 실제 동작은 `QK_KB_0`부터 같은 순서로 연결됩니다.

Lighting에는 QMK RGB Matrix 설정이 표시됩니다. 효과 목록은 동봉된 빌드의 **끄기·단색·Breathing·Cycle All·Cycle Left/Right**에 맞추었습니다. QMK 표준 RGB Matrix 프로토콜을 사용하되, 실제로 컴파일한 효과의 번호와 메뉴가 일치하도록 정의했습니다. 펌웨어의 효과 종류를 추가하거나 제거하면 JSON의 효과 순서도 함께 갱신해야 합니다. 이 JSON의 키 위치는 전체 64개 전기적 매트릭스 좌표를 표시하는 평면 도식입니다. 실제 Alice 키의 각도·케이스 치수·간격을 측정한 도면은 아닙니다.

## 개발자 정보

| 항목 | 값 |
|---|---|
| 대상 | `mistel/md600_alpha/left:default` (왼쪽 빌드에 VIA 활성화) |
| VIA 정의 | V3, 수동 가져오기 |
| USB VID/PID | `4D41:A600` (실험용) |
| 매트릭스 | 12 × 8, 실제 키 64개 |
| 레이어 | 4 |
| 매크로 | 8개, 공유 저장 공간 1,239바이트 |
| 논리 EEPROM | 2,048바이트 |
| 저장 영역 | `0xDC00–0xEFFF`, 왼쪽 앱에서 명시적으로 예약 |
| 은행 | `0xDC00`, `0xE600`에서 각 2,560바이트 |
| 프로그램 상한 | 왼쪽 앱 전체가 `0xDC00` 미만이어야 함 |
| 자동 저장 | 변경 종료 1,000ms 후 |

현재 QMK의 EEPROM 배치는 기본 설정 37바이트, VIA 메타데이터 4바이트, 4레이어 키맵 768바이트, 매크로 공유 영역 1,239바이트입니다. 매크로 공간에는 문자열 종료와 명령 인코딩도 포함되므로 각 매크로에 1,239자를 넣을 수 있다는 의미는 아닙니다.

오른쪽에는 별도 VIA 정의를 사용하지 않습니다. 전체 키맵과 매크로는 왼쪽 마스터에 저장되며, 오른쪽은 키 상태를 왼쪽으로 전송합니다. 새 펌웨어의 예약 영역은 순정 왼쪽 애플리케이션 안에 있던 주소입니다. 공장 설정의 비어 있는 영역을 추측하여 사용한 것이 아닙니다. 순정 펌웨어로 되돌리면 그 앱 코드가 이 주소를 다시 사용하므로 VIA 설정이 없어집니다.

### 근거

- VIA 정의와 custom keycodes: <https://caniusevia.com/docs/specification/>
- VIA KLE 좌표 형식: <https://caniusevia.com/docs/layouts/>
- QMK/VIA 설정: <https://caniusevia.com/docs/configuring_qmk/>
- Mistel 공식 모델/키 수: <https://mistelkeyboard.com/products/0a26d32ac1e3b1d2af2896e00bb1177a>
- 정면 키 순서 교차 확인: <https://github.com/h3ct0rjs/mistel-lights/blob/58c6908eb71bbe01cc2e17e7f449e27a06f035db/Sources/BaroccoCore/MD600Alpha.swift>
- 전기적 좌표: 동봉 `matrix/matrix_evidence.json` 및 공식 펌웨어 분석 자료
