"""Re-run host and linked-machine evidence, audit ISR/guard/startup, gate release."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

from build import ROOT, STEM, WORK, source_hashes, addresses, digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, default=WORK)
    args = p.parse_args()
    for script in ('test_remote.py','simulate.py'):
        subprocess.run([sys.executable,str(ROOT/script),'--work',str(args.work)],check=True)
    # Reuse read-only structural inspection helpers from the earlier observer.
    spec = importlib.util.spec_from_file_location('elderly_asm_audit', ROOT.parent/'telemetry/verify_assembly.py')
    audit = importlib.util.module_from_spec(spec)
    # Its imported utility names are supplied solely for helper loading.
    import generate
    generate.derive = generate.generated
    import build
    build.linked_movx = None
    spec.loader.exec_module(audit)
    result = dict(passed=True, source_hashes=source_hashes(), image_sha256={}, assembly=[])
    for tag in ('11M0592','12MHz'):
        d = args.work/('remote_'+tag)
        asm = (d/(STEM+'.asm')).read_text()
        rst = (d/(STEM+'.rst')).read_text()
        mapping = (d/(STEM+'.map')).read_text()
        functions = audit.functions(asm)
        assert not re.search(r'\b(lcall|acall)\b','\n'.join(functions['timer2_isr']))
        assert not re.search(r'\b(lcall|acall)\b','\n'.join(functions['serial_isr']))
        assert not re.search(r'\b(clr|setb) _EA','\n'.join(functions['remote_before']+functions['remote_after']))
        guard = {name:audit.audit_guard_barrier_order(name,functions[name]) for name in ('tm_capture','tm_event')}
        # Compiler contract: the two callee-save leaf helpers preserve every Rn.
        crc = '\n'.join(functions['crc8_byte'])
        assert not re.search(r'\b(?:r[0-7]|ar[0-7])\b',crc)
        put = '\n'.join(functions['tm_put16'])
        assert 'push ar0' in put and 'pop ar0' in put
        assert not re.search(r'\b(?:r[1-7]|ar[1-7])\b',put)
        startup = audit.internal_startup_audit(d,rst,mapping)
        stack = audit.stack_inspection(functions)
        # Serial is low priority; Timer2 may preempt it. Include both IRQ frames.
        def saved(name):
            depth = peak = 0
            for line in functions[name]:
                if line.startswith('push '): depth += 1;peak=max(peak,depth)
                elif line.startswith('pop '): depth -= 1
            return peak+2
        total = stack['inspected_foreground_call_save_bytes'] + 2 + saved('serial_isr') + saved('timer2_isr')
        mem = (d/(STEM+'.mem')).read_text()
        available = int(re.search(r'with (\d+) bytes available',mem)[1])
        assert total <= available, (tag,total,available)
        result['assembly'].append(dict(tag=tag,guards=guard,startup=startup,stack=stack,
                                       foreground_plus_nested_irq_inspected_bytes=total,stack_available=available,
                                       scope='Conservative source-module call/save inspection; runtime libraries and CFG not formally proved.'))
        result['image_sha256'][tag] = digest(d/(STEM+'.ihx'))
    for name in ('host_results.json','simulation.json'):
        evidence=json.loads((args.work/name).read_text())
        assert evidence['passed'] and evidence['source_hashes'] == result['source_hashes']
    (args.work/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('PASS host, actual C52 machine code, IRQ/guard/startup and nested stack inspection')


if __name__ == '__main__':
    main()
