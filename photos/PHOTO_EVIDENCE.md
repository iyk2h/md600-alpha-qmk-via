# MD600 Alpha public photograph evidence

Research date: 2026-11-30. This note records actual visual observations separately from text-only source metadata. It does not identify the exact MCU part number or constitute a board pin map.

## Actual exposed PCB photograph

Source: allcomputer, a firsthand keyboard repair post dated 2026-03-24, “미스텔 MD600 알파 분리형 키보드 U키 안눌림, PCB 점검으로 해결한 수리 후기”.

Public source page: https://allcomputer.tistory.com/125

Local source download: `repair_7.jpg` (1141 × 548). The live page itself declares 1141 × 548 as the original image dimensions. `repair_right_detail.png` is only an enlarged crop for inspection; it does not add detail.

Observed directly in the photograph:

- Exposed red PCB for the right half of an Alpha-shaped keyboard, with hot-swap sockets and two USB-C connectors.
- Main board silkscreen: `CYKB546_6_V02`.
- Upper-left board identification: `MIT-501BNS-RIGHT` and `V02 0104BC`.
- Square IC below the central-left area. Its package is visible, but its surface marking is not readable in the available image.
- Multiple test-pad footprints near the IC; the labels are not sufficiently clear to establish their function.
- Several unpopulated component footprints. The photograph cannot establish the populated RGB configuration of the user's board.

The repair author identifies the device as MD600 Alpha, but does not establish the user's exact RGB board revision. This photograph therefore corroborates an Alpha right-board design and revision only. No left MCU, right MCU model, BLE MCU, flash capacity, SWD assignment, matrix GPIO, RGB driver, or split transport pin is visually confirmed by this photo.

The author's repair narrative says that the U key's PCB signal path was repaired after checking the switch and socket. That supports the provenance of a real repair photograph; it does not reveal a complete electrical netlist.

## Other photographs actually downloaded and inspected

| File | Public source | Visual result |
|---|---|---|
| `repair_5.jpg` | https://allcomputer.tistory.com/125 | Right switch assembly from the top; no readable MCU marking. |
| `repair_6.jpg` | https://allcomputer.tistory.com/125 | Individual switch; no MCU evidence. |
| `review_hot_swap.jpg` | https://www.inven.co.kr/board/it/2630/15558 | Manufacturer-supplied review sample, RGB version, switches removed to show plate/PCB; no MCU exposure. |
| `chinese_foam.jpg` | https://post.smzdm.com/p/ao9noq09/ | Close-up of switches/foam; no MCU exposure. |
| `rhino_structure_0.jpg` | https://idsam209.com/225841 | Rhino plate and hot-swap positions; no MCU exposure. |
| `rhino_structure_1.jpg` | https://idsam209.com/225841 | Exploded assembly illustration; not a readable component-level PCB photograph. |

SHA-256 checksums for local images are in `photo_manifest.json`.

## Manufacturer certification evidence and limits

The manufacturer's Model Difference letter dated 2022-12-05, FCC ID `2AURQ-MD600ALPHA`, lists MD600 ALPHA, MD600 ALPHA RGB, MD600 ALPHA RGB BT, MD600 ALPHA BT, MD650 ALPHA RGB, and MD680 ALPHA RGB. It states that the models share the circuit and RF module apart from model names.

Primary document mirrored here: https://device.report/m/cbb76c69e2ad70b9d26f89c76336749f70aa98cb39f03389d393099a698b1f6f

This assertion applies to the certified family/sample at that filing date. It does not establish that every later retail revision or differently populated variant is electrically identical.

Internal photo report: Shenzhen CTB, `CTB221122003RFX`, 6 pages, model MD600 ALPHA, dated 2022-12-07. The public metadata and extracted page text were accessible through web search, but no actual page-image data was returned to this research agent.

- FCC exhibit 6267192: https://fccid.io/2AURQ-MD600ALPHA/Internal-Photos/Internal-Photos-6267192
- FCC mirror PDF: https://device.report/m/43f40b1cc33513fe632aae33ada2a84d253902243ef54b7a33d335075270233d.pdf
- MIC certification: https://fccid.io/giteki/210-203756
- MIC photo record: https://fccid.io/giteki/210-203756/210-203756_01_003
- MIC mirror PDF: https://fccid.io/m/26c715aa4c7fa3df95ab59cffbdddbe6626eb840da3227c97846e89e478e9299.pdf

Ordinary direct downloads were blocked with HTTP 403. An ordinary request to the official MIC public attachment endpoint using the source-provided attachment key also returned 403. Web screenshot responses contained only a text placeholder (`ImageDisplayed`), not image bytes. Those placeholders must not be treated as inspected photographs. Further attempts were stopped; there was no access-control bypass.

## Bounded check for the official firmware 1.3.02 package

The manufacturer currently names `MD600 Alpha RGB BT FW 1.3.02` on the RGB product page:

https://mistelkeyboard.com/products/0a26d32ac1e3b1d2af2896e00bb1177a

The downloaded public HTML contains the firmware name only; it does not contain a public ZIP link or download URL in the product data. The manufacturing news dated 2024-08-02 calls this Master (Left side) version 1.3.02 and says it addresses Bluetooth typing delay and connection stability:

https://mistelkeyboard.com/whats-new/news?page=2

Archisite's public Alpha support page still exposes the 2024-01-26 and 2023-09-21 archives, not a 1.3.02 archive:

https://archisite.co.jp/topics/md600alpha/

Princeton's official 2025 manual directs firmware downloads to Mistel support, without providing its own firmware file:

https://www.princeton.co.jp/sites/default/files/support/manual/Mistel-MD600AlphaBT-BT_Rhino-A3-manual-Rev02A.pdf

A bounded search of Mistel, Archisite, and Princeton public links did not locate actual 1.3.02 bytes. Authentication probing was not performed. Therefore no 1.3.02 code comparison or claim of compatibility with 1.3.02 is supported by this work. The separately obtained Archisite 2024-01-26 package remains the available static-analysis input.
