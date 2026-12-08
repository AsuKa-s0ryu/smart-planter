"""Derive a separate V0.2.6 translation unit; never modify V0.2.4 or V0.2.5 release."""
from pathlib import Path
import argparse
import hashlib

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = 'b33ca19addd339a93312e67499612c3fda6d695f4381fdc19cb7ec415941e20f'
STEM = 'planter_office_v26_telemetry'


def generated() -> str:
    raw = (ROOT.parent / 'planter_office_v24.c').read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError('V0.2.4 baseline changed: review the integration before regenerating')
    source = raw.decode('utf-8')
    assert source.count('void main(void)') == 1
    assert source.count('        outputs_apply();\n') == 1
    source = source.replace('#include "office_', '#include "../office_')
    source = source.replace('void main(void)', '#include "telemetry.h"\n\nvoid main(void)')
    anchor = '    control_init(); lcd_init(); nv_load(); clock_update(); temp_status=T_CONVERT;'
    assert source.count(anchor) == 1
    source = source.replace(anchor, '    telemetry_init();\n' + anchor)
    source = source.replace('        outputs_apply();\n', '        outputs_apply();\n        telemetry_poll(t);\n')
    return ('/* Generated Office V0.2.6 telemetry extension. Do not edit by hand.\n'
            f' * Preserved V0.2.4 SHA256: {BASE_SHA256}\n'
            ' * Only adds telemetry include, initialization and foreground poll. */\n' + source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    path = ROOT / (STEM + '.c')
    content = generated()
    if args.check:
        assert path.read_text(encoding='utf-8') == content, 'generated integration has drifted'
        print('PASS: exact V0.2.4 functions preserved; only three telemetry integration hooks.')
    else:
        path.write_text(content, encoding='utf-8', newline='\n')
        print(path)


if __name__ == '__main__':
    main()
