"""Behavior checks compile the actual generated V1.0.4 control/UI/ISR and telemetry header."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get('ELDERLY_FW_WORK', r'D:\温度计PCB\smart_planter_phase3_work\elderly_build')) / 'host'
STEM = 'planter_elderly_v104_telemetry'
CTRL_H = 'elderly_control_v104_telemetry.h'
PYTHON = sys.executable


def _gcc_env():
    # ASCII-safe TEMP/TMP on D: so Windows MinGW ld works cleanly under Chinese paths.
    tmp = Path(r'D:\tmp\sp_elderly_fw_c')
    tmp.mkdir(parents=True, exist_ok=True)
    return dict(os.environ, TEMP=str(tmp), TMP=str(tmp))


class TelemetryTests(unittest.TestCase):
    def test_generated_observer_and_original_logic(self):
        self.assertTrue((ROOT / 'generate.py').exists(), 'protective generator is not implemented')
        subprocess.run([PYTHON, str(ROOT / 'generate.py')], check=True)
        subprocess.run([PYTHON, str(ROOT / 'generate.py'), '--check'], check=True)
        WORK.mkdir(parents=True, exist_ok=True)
        src = (ROOT / (STEM + '.c')).read_text(encoding='utf-8')
        def function(name):
            start = src.index(name)
            return src[start:src.index('\n}', start) + 2] + '\n'
        pre = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef int16_t s16;
#define FOSC 12000000UL
#define ISR(n)
#define T_CONVERT 0
#define T_OK 1
static u8 EA,PUMP=1,LED,BEEP,P2,TF2,TMOD,PCON,SCON,TH1,TL1,TF1,ET1,ES,TR1,TI,SBUF;
static volatile u16 ticks,pump_left;
static volatile u8 sound_pattern,led_pattern;
static u8 fast_phase,blink_phase,temp_pending,temp_status,lcd_line[16];
static u16 slow_phase; static s16 temp_raw;
static char display[2][17];
static unsigned inject,reads;
static void interrupt_at(unsigned point);
static u16 now(void) { return ticks; }
#define TM_CAPTURE_POINT(p) interrupt_at(p)
#include "telemetry.h"
static void line_send(u8 row) { memcpy(display[row],lcd_line,16);display[row][16]=0; }
'''
        chunks = [pre, function('void timer2_isr'), function('static void line_set'),
                  function('static void text_at'), function('static void dec3'),
                  f'#include "{CTRL_H}"\n',
                  src[src.index('static u8 screen,item'):src.index('void main(void)')]]
        original = (ROOT.parent / 'planter_elderly_v10.c').read_text()
        names = ['c','control_init','control_stop','control_temp','control_soil','control_allowed','control_start',
                 'control_poll','control_manual','control_ack','control_reconfigure','screen','item','draft','detail',
                 'notice','hour','minute','second','mute_left','menu_names','two','setting_get','setting_commit',
                 'key_event','render','keys','outputs_apply','clock_second','timer2_isr','ticks','pump_left','PUMP',
                 'LED','BEEP','sound_pattern','led_pattern','fast_phase','blink_phase','slow_phase']
        aliases = '\n'.join('#define ' + n + ' base_' + n for n in names)
        clean = '\n'.join('#undef ' + n for n in names)
        start = original.index('void timer2_isr'); end = original.index('\n}', start) + 2
        baseline = aliases + r'''
static volatile u16 ticks,pump_left;
static u8 PUMP=1,LED,BEEP,sound_pattern,led_pattern,fast_phase,blink_phase;
static u16 slow_phase;
''' + original[start:end] + '\n#undef ELDERLY_CONTROL_V10_H\n#include "' + (ROOT.parent / 'elderly_control_v10.h').as_posix() + '"\n'
        baseline += original[original.index('static u8 screen,item'):original.index('void main(void)')] + '\n' + clean
        chunks.append(baseline)
        chunks.append((ROOT / 'tests/host_scenarios.c').read_text(encoding='utf-8'))
        (WORK / 'host.c').write_text('\n'.join(chunks), encoding='utf-8')
        env = _gcc_env()
        command = ['gcc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-misleading-indentation', '-Wno-unused-function',
                   '-I', str(ROOT), 'host.c', '-o', 'host.exe']
        subprocess.run(command, cwd=WORK, env=env, check=True)
        result = subprocess.run([str(WORK / 'host.exe')], cwd=WORK, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout, end='')
        original_test = (ROOT.parent / 'tests/test_firmware.py').read_text()
        original_body = re.findall(r"chunks.append\(r'''(.*?)'''\)", original_test, re.S)[0]
        (WORK / 'ui.c').write_text('\n'.join(chunks[:-2]) + '\nstatic void interrupt_at(unsigned p) {(void)p;reads+=inject;}\n' + original_body, encoding='utf-8')
        subprocess.run(['gcc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-misleading-indentation', '-Wno-unused-function',
                        '-I', str(ROOT), 'ui.c', '-o', 'ui.exe'], cwd=WORK, env=env, check=True)
        subprocess.run([str(WORK / 'ui.exe')], cwd=WORK, check=True)
        original_control = (ROOT.parent / 'tests/test_control.c').read_text()
        for variant, header in [('baseline', ROOT.parent / 'elderly_control_v10.h'), ('derived', ROOT / CTRL_H)]:
            hooks = 'static void tm_reason(u8 r){(void)r;}\nstatic void tm_start(u8 s){(void)s;}\nstatic void tm_event(u8 c,u8 v){(void)c;(void)v;}\nstatic u8 tm_allowance(void){return 0;}\n' if variant == 'derived' else ''
            control = original_control.replace('#include "../elderly_control_v10.h"', hooks + '#include "' + header.as_posix() + '"')
            (WORK / 'control.c').write_text(control, encoding='utf-8')
            subprocess.run(['gcc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT), 'control.c', '-o', 'control.exe'], cwd=WORK, env=env, check=True)
            subprocess.run([str(WORK / 'control.exe')], cwd=WORK, check=True)

    def test_generator_rejects_changed_baseline_and_ambiguous_anchor(self):
        self.assertTrue((ROOT / 'generate.py').exists(), 'protective generator is not implemented')
        spec = importlib.util.spec_from_file_location('protected_generate', ROOT / 'generate.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        generated, changes = module.derive()
        self.assertEqual(len(changes), len(set(c['anchor'] for c in changes)))
        self.assertEqual(generated, module.derive()[0])
        wanted = module.INPUTS['planter_elderly_v10.c']; module.INPUTS['planter_elderly_v10.c'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            module.derive()
        module.INPUTS['planter_elderly_v10.c'] = wanted
        read_bytes = Path.read_bytes
        original = read_bytes(ROOT.parent / 'planter_elderly_v10.c')
        modified = original + b'\n    control_init();lcd_init();temp_status=T_CONVERT;\n'
        module.INPUTS['planter_elderly_v10.c'] = hashlib.sha256(modified).hexdigest()
        def input_bytes(path):
            return modified if path == ROOT.parent / 'planter_elderly_v10.c' else read_bytes(path)
        with patch.object(Path, 'read_bytes', input_bytes):
            with self.assertRaisesRegex(ValueError, 'Non-unique anchor'):
                module.derive()
        module.INPUTS['planter_elderly_v10.c'] = wanted

    def test_source_hashes(self):
        for file, wanted in [('planter_elderly_v10.c', 'ca1e7bf5350f6aae44f4e21063c3116be2c4f90b04cc39924023ecfc4ea3f881'),
                             ('elderly_control_v10.h', '74de623f86c69a615d6d41f246b95333ed6ef239b10f691cd8934bfb32e8f992')]:
            self.assertEqual(hashlib.sha256((ROOT.parent / file).read_bytes()).hexdigest(), wanted)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TelemetryTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        names = ['generate.py', 'telemetry.h', STEM + '.c', CTRL_H, 'runtime.s']
        evidence = {
            'passed': True, 'tests': result.testsRun,
            'source_hashes': {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in names},
            'million_tick_differential': True, 'original_control_and_ui_regressions': True,
            'sanitizers': False, 'sanitizer_limitation': 'Installed GCC lacks libasan/libubsan; no sanitizer claim.',
        }
        (WORK.parent / 'host_results.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    raise SystemExit(not result.wasSuccessful())
