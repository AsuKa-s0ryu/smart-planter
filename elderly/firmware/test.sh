#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
test_bin=$(mktemp /tmp/elderly_control_XXXXXX)
trap 'rm -f -- "$test_bin"' EXIT
gcc -std=c99 -Wall -Wextra -Werror -fsanitize=undefined,address -g \
    tests/test_control.c -o "$test_bin"
ASAN_OPTIONS=detect_leaks=0 "$test_bin"
python3 tests/test_firmware.py
./build.sh
python3 tests/test_simulator.py
