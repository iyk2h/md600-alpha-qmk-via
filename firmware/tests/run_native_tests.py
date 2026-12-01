#!/usr/bin/env python3
"""Run bounded native tests of the exact sources in the supplied QMK overlay."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "qmk_overlay/keyboards/mistel/md600_alpha"

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sanitize", action="store_true")
    ap.add_argument("--result", type=Path)
    args = ap.parse_args()
    flags = ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
             "-I"+str(ROOT/"tests/shim"), "-I"+str(SRC)]
    if args.sanitize:
        flags += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"]
    jobs = [
        ("protocol", [], ["tests/test_alpha.c"], ["alpha_frame.c", "alpha_bt.c"]),
        ("bluetooth_adapter", ["-DALPHA_BUILD_LEFT"], ["tests/test_bluetooth_adapter.c"],
         ["alpha_frame.c", "alpha_bt.c", "alpha_bluetooth.c"]),
        ("power_policy", [], ["tests/test_power_policy.c"],
         ["alpha_battery_estimate.c", "alpha_idle_policy.c"]),
    ]
    for side in ("LEFT", "RIGHT"):
        jobs.append(("link_"+side.lower(), ["-DALPHA_BUILD_"+side,
                     "-DALPHA_SPLIT_PERIOD_MS=2", "-DALPHA_SPLIT_TIMEOUT_MS=100"],
                     ["tests/test_link.c"], ["alpha_frame.c"]))
    env = os.environ.copy()
    if args.sanitize:
        # LeakSanitizer cannot operate under the workspace ptrace setup.
        # These modules use no dynamic allocation. ASan/UBSan remain enabled.
        env["ASAN_OPTIONS"] = "detect_leaks=0"
    results = {"hardware_access":False, "sanitizers":args.sanitize, "suites":[]}
    with tempfile.TemporaryDirectory(prefix="md600_native_") as temporary:
        for name, defines, tests, sources in jobs:
            executable = Path(temporary)/name
            command = flags + defines + [str(ROOT/p) for p in tests] + [str(SRC/p) for p in sources] + ["-o", str(executable)]
            subprocess.run(command, check=True)
            run = subprocess.run([str(executable)], env=env, text=True, capture_output=True)
            if run.returncode:
                raise RuntimeError(name + ": " + run.stdout + run.stderr)
            output = run.stdout.strip()
            print(name+": "+output)
            results["suites"].append({"name":name, "passed":True, "output":output})
    if args.result:
        args.result.write_text(json.dumps(results, indent=2)+"\n")

if __name__ == "__main__":
    main()
