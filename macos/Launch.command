#!/bin/bash
set -u
MACOS_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ "$(uname -s)" != "Darwin" ]; then
    echo "macOS 전용 실행기입니다. USB 장치를 열지 않았습니다."
    exit 1
fi
ALPHA_PYTHON=""
for candidate in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 "$(command -v python3 || true)" /opt/homebrew/bin/python3 /usr/bin/python3; do
    if [ -n "$candidate" ] && [ -x "$candidate" ] && "$candidate" -c 'import sys,sysconfig; sys.exit(not ((3,9)<=sys.version_info[:2]<=(3,14) and not sysconfig.get_config_var("Py_GIL_DISABLED")))' 2>/dev/null; then
        ALPHA_PYTHON="$candidate"
        break
    fi
done
if [ -z "$ALPHA_PYTHON" ]; then
    echo "일반 Python 3.9–3.14가 필요합니다. https://www.python.org/downloads/macos/ 에서 일반 CPython 3.14 macOS universal2를 설치해 주세요."
    read -r -p "Enter를 누르면 닫습니다. " _answer
    exit 1
fi
PYTHONNOUSERSITE=1 "$ALPHA_PYTHON" "$MACOS_DIR/software/bootstrap.py" "$@"
result=$?
if [ "$result" -ne 0 ]; then
    echo "실행을 완료하지 못했습니다. 위 오류와 docs/MACOS_GUIDE_KO.md를 확인하세요."
    read -r -p "Enter를 누르면 닫습니다. " _answer
fi
exit "$result"
