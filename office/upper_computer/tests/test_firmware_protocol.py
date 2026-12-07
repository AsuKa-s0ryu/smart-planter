from pathlib import Path
import subprocess
import sys

import pytest

from protocol.frame import StreamParser

FIRMWARE = Path(__file__).resolve().parents[2] / 'firmware'


@pytest.mark.parametrize('frequency', [11059200, 12000000])
def test_c_serialization_matches_python_and_nonblocking_rate(frequency, tmp_path):
    binary = tmp_path / 'telemetry_test.exe'
    subprocess.run(['gcc', '-std=c99', '-Wall', '-Wextra', '-Werror',
                    '-Wno-misleading-indentation', '-DFOSC=' + str(frequency) + 'UL',
                    str(FIRMWARE / 'telemetry/test_telemetry.c'), '-o', str(binary)], check=True, capture_output=True)
    result = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=5)
    parser = StreamParser()
    packets = parser.feed(bytes.fromhex(result.stdout.strip()))
    assert len(packets) == 2 and not parser.stats.crc_errors
    sample = packets[0].sample
    assert sample.temp_raw == -88 and sample.temperature == -5.5
    assert sample.adc_raw == 201 and sample.adc_valid
    assert sample.auto_count == 7 and sample.pump_left == 321 and sample.cooldown == 1234
    assert sample.mode == 1 and sample.pump and sample.automatic and not sample.demo
    assert sample.seconds == 5 and sample.gap == 120 and sample.high_dry == 0
    assert (sample.alarm_on, sample.alarm_hour, sample.alarm_minute) == (1, 6, 30)
    assert (sample.alarm_phase, sample.alarm_round, sample.phase_left, sample.nv_status) == (2, 3, 299, 1)
    assert sample.device_time == '2026-12-07T23:58:59'
    assert packets[1].sample.temp_raw == -88  # frozen while foreground values changed
    assert packets[1].sample.seq == 1


def test_integration_preserves_baseline_and_timer_resources():
    subprocess.run([sys.executable, str(FIRMWARE / 'telemetry/generate.py'), '--check'], check=True, capture_output=True)
    extension = (FIRMWARE / 'telemetry/telemetry.h').read_text()
    assert 'EA=' not in extension and 'EA =' not in extension
    assert 'SBUF=' in extension and 'if(!TI) return;' in extension
    assert 'RCAP2' not in extension and 'T2CON=' not in extension and 'TH0=' not in extension
    assert 'SCON=0x40' in extension  # receive disabled, no remote controls


@pytest.mark.parametrize('name', ['test_office_v21.c', 'test_nv_v23.c'])
def test_preserved_original_control_and_nv_regression(name, tmp_path):
    binary = tmp_path / (name + '.exe')
    subprocess.run(['gcc', '-std=c99', '-Wall', '-Wextra', '-Werror', str(FIRMWARE / name), '-o', str(binary)],
                   check=True, capture_output=True)
    result = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=10)
    assert 'PASS:' in result.stdout
