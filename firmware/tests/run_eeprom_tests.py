#!/usr/bin/env python3
"""Compile and exercise the portable flash journal, without hardware access."""
import argparse
import json
from pathlib import Path
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, default=ROOT / 'common')
    parser.add_argument('--result', type=Path, default=ROOT / 'eeprom_validation.json')
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    flags = ['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic', '-O1']
    if args.sanitize:
        flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-g']
    env = os.environ.copy()
    env['ASAN_OPTIONS'] = 'detect_leaks=0'
    with tempfile.TemporaryDirectory(prefix='alpha_eeprom_') as temp:
        exe = Path(temp) / 'journal'
        subprocess.run(flags + ['-I' + str(args.source_dir), str(ROOT / 'tests/test_eeprom_journal.c'),
                                str(args.source_dir / 'alpha_eeprom_journal.c'), '-o', str(exe)], check=True)
        result = subprocess.run([str(exe)], check=True, text=True, capture_output=True, env=env)
    report = {'hardware_access': False, 'scope': 'portable journal with strict NOR simulator',
              'sanitizers': args.sanitize, 'passed': True, 'output': result.stdout.strip(),
              'not_tested': ['actual HT32 FMC operations', 'real power interruption', 'USB VIA hardware round trip']}
    args.result.write_text(json.dumps(report, indent=2) + '\n')
    print(result.stdout, end='')

if __name__ == '__main__':
    main()
