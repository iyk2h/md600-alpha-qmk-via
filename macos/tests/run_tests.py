#!/usr/bin/env python3
"""Run only simulated device tests and write a machine-readable result."""
from pathlib import Path
import datetime
import io
import json
import platform
import unittest

ROOT = Path(__file__).resolve().parents[1]
suite = unittest.defaultTestLoader.discover(str(ROOT/"tests"),pattern="test_*.py")
stream = io.StringIO()
result = unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
report = {"status":"passed" if result.wasSuccessful() else "failed",
    "tested_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "execution_platform":platform.system(),"python_version":platform.python_version(),
    "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
    "physical_usb_opened":False,"hardware_flashing_performed":False,"macos_runtime_tested":False,
    "test_scope":"simulated HID framing, image/model guards, backup validation, range restrictions, interruption handling, checksums and metadata/application readback; mocked recovery download routing, TLS failure, timeout, size/hash rejection and cache/local import",
    "output":stream.getvalue()}
(ROOT/"validation.json").write_text(json.dumps(report,indent=2)+"\n")
print(stream.getvalue(),end="")
print("Result: "+str(ROOT/"validation.json"))
raise SystemExit(0 if result.wasSuccessful() else 1)
