#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
control_test=$(mktemp /tmp/office_control_XXXXXX)
nv_test=$(mktemp /tmp/office_nv_XXXXXX)
trap 'rm -f -- "$control_test" "$nv_test"' EXIT
gcc -std=c99 -Wall -Wextra -Werror test_office_v21.c -o "$control_test"
"$control_test"
gcc -std=c99 -Wall -Wextra -Werror test_nv_v23.c -o "$nv_test"
"$nv_test"
