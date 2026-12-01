# MD600 Alpha RGB — 칩과 배선 확인 결과

2026-11-30 · 제조사 펌웨어의 정적 분석 및 실행 에뮬레이션

## 확인 방법

Archisite의 공식 RGB BT 업데이트 ZIP에서 Windows EXE를 실행하지 않고 애플리케이션을 추출했습니다. 양쪽 MCU와 Bluetooth 코드를 대조했습니다. GPIO, 키 스캔, RGB, ADC는 원본 Thumb를 가상 MMIO에서 실행해 새 코드와 비교했습니다. 사용자의 보드에 연결하여 칩 ID·전압·도통을 측정한 것은 아닙니다.

| 부품 | 확인한 범위 |
|---|---|
| 좌·우 메인 MCU | Cortex-M0+ 및 Holtek HT32F52352 호환 주변장치·16KiB SRAM 주소 사용. 정확한 OEM 각인 미판독. EEPROM은 런타임 geometry·제조사 필드가 다르면 기록 거부 |
| Bluetooth MCU | Nordic nRF52 계열 구조, S113 v7.3.0 정보, UARTE0 설정. 정확한 nRF528xx 모델 미확정. 순정 모듈 유지 |
| RGB IC | 부품명 미확정. 실제 순정 직렬 명령·감마·채널 순서·타이머로 드라이버 구현 |
| SPI NOR | JEDEC `9F`, ID 앞 두 바이트 `C8 40`, 4KiB erase·256B program 경로 확인. 용량·공장 데이터 배치 미확정으로 새 저장소에 사용하지 않음 |

공개 Alpha 수리 사진에서는 `CYKB546_6_V02`, `MIT-501BNS-RIGHT`를 읽었지만 MCU 각인은 판독하지 못했습니다. 그 표본이 사용자의 RGB PCB 리비전과 같다고 확정할 수 없습니다. 아래는 패키지 핀 번호가 아닌 **논리 GPIO**입니다.

## 신호 매핑

| 기능 | 왼쪽 | 오른쪽 |
|---|---|---|
| matrix drive 순서 | PB14, PB7, PB2, PD2 | PB10, PB11, PD0, PA10, PA11, PA8, PD1, PD2 |
| matrix sense | PA1–PA8 | PA0–PA7 |
| 일반 키 | 30 | 34 |
| 보조 스캔 | PD1, 개별 DIP 의미 미확정 | 별도 없음 |
| 좌우 USART0 | TX PB0 / RX PB1 / AF6 | TX PB0 / RX PB1 / AF6 |
| Bluetooth USART1 | TX PB15 / RX PC0 / AF6 | 해당 없음 |
| RGB data / clock / qualifier | PB3 / PC15 / PB5 | PC12 / PA14 / PA15 |
| RGB blank/supply control | PB4, HIGH off / LOW on | PC11, HIGH off / LOW on |
| RGB grayscale clock | PD0 AF13, SCTM0 | PC10 AF4, GPTM1_CH0 |
| 배터리 ADC | PA0 AF2, channel 0 | 별도 측정 없음 |

키는 drive HIGH에서 sense를 읽고 drive LOW로 되돌린 뒤 sense를 LOW 출력으로 방전합니다. RGB bank 선택과 sense 핀을 공유하므로 스캔 직전·직후에 RGB 소유권을 넘깁니다. 독립 RGB 인터럽트가 matrix 방향을 바꾸지 않습니다.

Nordic UARTE0는 RX P0.18 / TX P0.20, 500,000 baud, 8N1입니다. 왼쪽 PA15는 RGB 부하 관련 값과 연관되지만 회로 역할은 미확정이며 Nordic wake 핀으로 가정하지 않았습니다. 무선 복귀는 확인된 UART 명령·ACK·상태를 사용합니다. 장시간 유휴 후 실제 첫 입력은 실물 시험 항목입니다.

내부 HSI 8MHz × PLL 6으로 nominal 48MHz, USB SOF 기반 HSI 자동 보정을 사용합니다. ADC는 AHB/64, RGB는 순정 reload/compare 값을 반영합니다. 실제 주파수·광학 밝기·주사율은 계측하지 않았습니다.

## 앱과 IAP

| 항목 | 왼쪽 | 오른쪽 |
|---|---|---|
| 순정 앱 USB | `04D9:0511` | `04D9:0512` |
| 순정 IAP USB | `04D9:1511` | `04D9:1512` |
| 새 QMK USB | `4D41:A600` | `4D41:A601` |
| 앱 시작 | `0x3200` | `0x3200` |
| signature, `0x3BF8` | `0x04045200` | `0x04046080` |
| 새 앱 상한 | `0xDC00` | `0x10000` |
| VIA 저장 | `0xDC00–0xEFFF` | 없음 |

새 USB ID는 로컬 실험용이며 공식 등록 ID라는 주장이 아닙니다. Nordic updater `1513` 대상은 제외합니다. `0x3000–0x31FF`는 version metadata, `0x3000` 아래는 부트로더입니다. 앱 검사 후 metadata commit word를 마지막에 씁니다. 원본 IAP 전체 바이너리는 확보하지 못했으며 실제 IAP 검증은 제조사 앱·업데이터 구조와 공개 프로토콜 자료에 한정됩니다.

## 분석 입력

| 입력 | 버전 | 바이트 | SHA-256 |
|---|---|---:|---|
| 공식 ZIP | 20240126 | 2,950,046 | `1915f5432319bdf461ee17a18dc6eeebf1011f2c381c7ca72fa6a8f2e39eec4c` |
| L | V1.02.06 | 48,712 | `8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213` |
| R | V1.02.00 | 35,980 | `949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717` |
| Nordic | V1.02.02 | 132,888 | `966c6573c0d3af4a3f117288f829c5b340f1d8f840869744e078057762a11202` |

사용자의 현재 펌웨어·PCB가 이 자료와 동일하다고 가정하지 않았습니다. 복구 도구의 순정 L/R도 이 버전이며 기존 버전 전체 백업과 같지 않을 수 있습니다. 제조사 최신 버전을 확보했다는 뜻이 아닙니다.

## 출처

- [Archisite 공식 지원](https://archisite.co.jp/topics/md600alpha/)
- [분석한 공식 RGB BT ZIP](https://archisite.co.jp/wp-content/uploads/2024/02/MD600-Alpha-RGB-BT-FW-20240126.zip)
- [Mistel Alpha RGB](https://mistelkeyboard.com/products/0a26d32ac1e3b1d2af2896e00bb1177a)
- [Holtek 데이터시트](https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf)
- [Holtek 사용자 설명서 v1.40](https://www.holtek.com/webapi/187541/HT32F52342_52_UserManual_v140.pdf)
- [Alpha 수리 사진](https://allcomputer.tistory.com/125)
- [MK Typist IAP 연구](https://github.com/jpsutton/mk-typist-research)
- [pok3rtool](https://github.com/pok3r-custom/pok3rtool)

Holtek 설명서 다운로드가 이 세션에서는 HTML로 반환되어 PDF로 넣지 않았습니다. 색인된 공식 레지스터 설명, ChibiOS 정의, 원본 명령을 교차 확인했습니다. 상세 주소·시험 결과는 `matrix`와 `firmware/notes`에 있습니다.
