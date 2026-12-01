# Licenses and source provenance

This is an independent community project. It is not an official Mistel, QMK,
or VIA release. Existing copyright notices and file-specific licenses apply.

The root [LICENSE](LICENSE) contains GPL version 3. New installer, packaging,
test tooling, and project documentation are provided under GPL-3.0-or-later
unless a file carries another license. The components below retain their
existing terms; the root license does not replace them.

| Component | License / source |
|---|---|
| Alpha firmware port and its original test code | GPL-2.0-or-later, as marked in source; [license text](licenses/QMK_GPLv2.txt) |
| QMK base | Upstream file-specific notices; [QMK license](licenses/QMK_LICENSE.txt), [GPLv3 text](licenses/GPLv3.md), [modified BSD text](licenses/QMK_Modified_BSD.md) |
| Board startup and linker files carrying Apache notices | Apache-2.0; [license text](licenses/Apache-2.0.txt) |
| ChibiOS | Upstream file-specific notices; [bundled license text](licenses/ChibiOS_GPLv3.txt) |
| Mac installer and official-container decoder | GPL-3.0-or-later; [license and third-party notices](macos/licenses/THIRD_PARTY_NOTICES.md) |
| Bundled cython-hidapi wheels | Original license options and notices in [macos/licenses](macos/licenses/) and inside each wheel |
| Referenced mk-typist-research documentation | CC BY 4.0; attribution and source commit in [protocol evidence](macos/docs/PROTOCOL_EVIDENCE.md) |

## Source corresponding to the firmware

The port source, generated QMK overlay, linker script, keymap, build scripts,
and binary hashes are included in this repository. The complete base source
is pinned to these public upstream revisions:

- [QMK fork: `8ce2bbd33b9399e1beeb46a03ad27d022ce2416e`](https://github.com/jpsutton/qmk_firmware/tree/8ce2bbd33b9399e1beeb46a03ad27d022ce2416e)
- [ChibiOS: `6170ddf92d55be54c89b708d1882eea229edeb2c`](https://github.com/qmk/ChibiOS/tree/6170ddf92d55be54c89b708d1882eea229edeb2c)
- [ChibiOS-Contrib: `5a9ad82b6ba4f649cdb800e8c2bbc9be2d3ce767`](https://github.com/qmk/ChibiOS-Contrib/tree/5a9ad82b6ba4f649cdb800e8c2bbc9be2d3ce767)

[BUILDING.md](docs/BUILDING.md) explains how to obtain these revisions, apply
the included port, and build the left and right firmware. Original source
notices must remain in copies and derived work.

## Research and dependencies

- [pok3r-custom/pok3rtool](https://github.com/pok3r-custom/pok3rtool/tree/7da3d5169bd5d7218464d302024e97c0d109999a), GPL-3.0, informed the IAP protocol and container decoder.
- [J. P. Sutton's mk-typist-research](https://github.com/jpsutton/mk-typist-research/tree/4b2ca5f1355ab68b738b407196ea2f7c63df06b0), CC BY 4.0, provides attributed protocol research. Its Typist hardware observations are not Alpha test results.
- [cython-hidapi 0.15.0](https://pypi.org/project/hidapi/0.15.0/) wheel filenames, original URLs, and SHA-256 hashes are recorded in [the wheel manifest](macos/wheels/manifest.json).

## Manufacturer material

Manufacturer recovery firmware, Nordic firmware/SoftDevice, updater EXEs,
datasheet copies, and board photographs are not redistributed. Bulk dumps and
temporary signed image links from the research workspace are also excluded.
The recovery tool downloads the pinned official archive on the user's machine
and verifies it before extracting recovery payloads. It never executes a
vendor EXE. Source links, input hashes, and original analysis summaries remain
available in the research notes.

## 한국어 안내

파일별 라이선스와 기존 저작권 고지를 유지합니다. 포트 소스는
GPL-2.0-or-later, Mac 도구와 새 배포 도구·문서는 GPL-3.0-or-later이며,
Apache-2.0 등 별도 고지가 있는 파일에는 해당 조건이 적용됩니다.
제조사 원본 펌웨어·사진·데이터시트는 포함하지 않으며, 순정 복구 파일은
사용자가 도구를 실행할 때 공식 배포처에서 내려받아 검증합니다.
