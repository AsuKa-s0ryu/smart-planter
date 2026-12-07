from pathlib import Path
import subprocess
import sys

from protocol.frame import StreamParser

ROOT = Path(__file__).resolve().parent.parent


def test_simulator_file_is_explicitly_demo(tmp_path):
    destination = tmp_path / 'demo.bin'
    subprocess.run([sys.executable, '-m', 'tools.simulator', '--output', str(destination), '--frames', '10'],
                   cwd=ROOT, check=True, capture_output=True)
    raw = destination.read_bytes()
    assert len(StreamParser(demo=True).feed(raw)) == 10
    real = StreamParser()
    assert real.feed(raw) == [] and real.stats.rejected_source == 10


def test_file_simulator_rejects_unbounded_output(tmp_path):
    destination = tmp_path / 'demo.bin'
    result = subprocess.run([sys.executable, '-m', 'tools.simulator', '--output', str(destination)],
                            cwd=ROOT, capture_output=True)
    assert result.returncode != 0 and not destination.exists()
