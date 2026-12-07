"""Check original functions' symbolic assembly with the same compiler."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent


def blocks(text):
    matches = list(re.finditer(r'^(_[A-Za-z][A-Za-z0-9_]*):\s*$', text, re.M))
    result = {}
    for i, match in enumerate(matches):
        body = text[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)]
        result[match[1]] = '\n'.join(line.strip().split(';', 1)[0].strip() for line in body.splitlines()
                                     if line.strip() and not line.lstrip().startswith((';', '.')))
    return result


def main():
    source = '\n'.join((ROOT.parent / name).read_text() for name in
                       ('planter_office_v24.c', 'office_control_v21.h', 'office_editor_v21.h', 'office_nv_v23.h'))
    names = set(re.findall(r'(?m)^(?:static\s+)?(?:void|u8|u16|s16|uint8_t|unsigned char)\s+\*?(\w+)\([^;]*?\)\s*(?:ISR\(\d+\))?\s*\{', source)) - {'main'}
    results = []
    for tag in ('11M0592', '12MHz'):
        base = blocks((ROOT / 'build' / ('baseline_' + tag) / 'planter_office_v24.asm').read_text())
        extended = blocks((ROOT / 'build' / ('telemetry_' + tag) / 'planter_office_v25_telemetry.asm').read_text())
        changed = [name for name in sorted(names) if '_' + name not in base or base['_' + name] != extended.get('_' + name)]
        result = {'tag': tag, 'compared_functions': len(names), 'changed': changed,
                  'scope': 'Original C functions except main; same compiler symbolic assembly, not resolved address equality.'}
        results.append(result)
        print(json.dumps(result), flush=True)
    (ROOT / 'build/preserved_assembly.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    assert all(not item['changed'] for item in results), results


if __name__ == '__main__':
    main()
