#!/bin/bash
MACOS_DIR="$(cd "$(dirname "$0")" && pwd)"
/bin/bash "$MACOS_DIR/Launch.command" --setup-only
result=$?
read -r -p "Enter를 누르면 닫습니다. " _answer
exit "$result"
