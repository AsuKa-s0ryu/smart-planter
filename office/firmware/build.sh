#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p build
for crystal in 11059200 12000000; do
    if [[ "$crystal" == 11059200 ]]; then tag=11M0592; else tag=12MHz; fi
    sdcc -mmcs51 --model-small --iram-size 256 --code-size 8192 \
        -DFOSC="${crystal}UL" -o "build/office_v24_${tag}.ihx" planter_office_v24.c
    packihx "build/office_v24_${tag}.ihx" > "office_v24_${tag}.hex"
done
