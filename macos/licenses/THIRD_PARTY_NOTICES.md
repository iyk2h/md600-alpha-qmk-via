# Third-party notices

The installer Python source is distributed under GPL-3.0-or-later. `GPL-3.0.txt` contains the license. The QMK maintenance source is GPL-2.0-or-later, as marked in each file.

The CYKB command definitions, public XOR stream, firmware container transform and protocol interpretation were informed by **pok3r-custom/pok3rtool** (GPL-3.0), commit `7da3d5169bd5d7218464d302024e97c0d109999a`: <https://github.com/pok3r-custom/pok3rtool>. This package rewrites the transport, validation, recovery and user interface for Alpha/macOS. It does not claim to be an upstream pok3rtool release.

Protocol evidence also cites **J. P. Sutton's mk-typist-research**, commit `4b2ca5f1355ab68b738b407196ea2f7c63df06b0`: <https://github.com/jpsutton/mk-typist-research>. The research documentation is published under CC BY 4.0. This package paraphrases selected findings and explicitly distinguishes the author's Typist hardware tests from untested Alpha compatibility. License: <https://creativecommons.org/licenses/by/4.0/>.

The bundled **cython-hidapi 0.15.0** wheels are from the project's PyPI release: <https://pypi.org/project/hidapi/0.15.0/>. Project: <https://github.com/trezor/cython-hidapi>. The original wheel license files are included here and inside each wheel: `LICENSE.txt`, `LICENSE-bsd.txt`, `LICENSE-gpl3.txt`, `LICENSE-orig.txt`. The package permits a choice of licenses as described in `LICENSE.txt`. Wheel hashes and source URLs are in `wheels/manifest.json`.

The official Mistel/Archisite firmware remains its publisher's material. `prepare_stock.py` obtains the exact official distribution on the user's machine, verifies hashes and extracts only the left/right applications for recovery. Vendor EXE code is never executed. The recovery payloads are not represented as original work by this project.
