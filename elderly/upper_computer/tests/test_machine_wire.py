import hashlib
import json
from pathlib import Path

import pytest

from protocol.frame import DeviceEvent, Parameters, Progress, Status, StreamParser


@pytest.mark.parametrize("tag", ["11M0592", "12MHz"])
def test_actual_linked_8052_uart_is_accepted_by_pc_parser(tag):
    fixture = json.loads((Path(__file__).parent / "fixtures" / "MCU_WIRE.json").read_text(encoding="utf-8"))
    sample = fixture["builds"][tag]
    wire = bytes.fromhex(sample["wire_hex"])
    assert hashlib.sha256(wire).hexdigest() == sample["wire_sha256"]
    parser = StreamParser(demo=False)
    packets = []
    for i in range(0, len(wire), 7):
        packets += parser.feed(wire[i:i + 7])
    statuses = [p.record for p in packets if isinstance(p.record, Status)]
    assert [s.uptime for s in statuses] == [8, 108, 208, 308, 408, 508]
    assert any(isinstance(p.record, Parameters) for p in packets)
    assert any(isinstance(p.record, Progress) for p in packets)
    assert any(isinstance(p.record, DeviceEvent) for p in packets)
    assert all(not p.demo for p in packets)
    assert parser.stats.crc_errors == parser.stats.malformed == parser.stats.sequence_gaps == 0
    # No electrical peripherals in uCsim: unconnected sensor values remain invalid.
    assert all(not s.temp_ok and s.temp_c is None for s in statuses)


@pytest.mark.parametrize("tag", ["11M0592", "12MHz"])
def test_actual_linked_8052_v104_uart_is_accepted_by_pc_parser(tag):
    fixture = json.loads((Path(__file__).parent / "fixtures" / "MCU_WIRE_V104.json").read_text(encoding="utf-8"))
    sample = fixture["builds"][tag]
    wire = bytes.fromhex(sample["wire_hex"])
    assert hashlib.sha256(wire).hexdigest() == sample["wire_sha256"]
    parser = StreamParser(demo=False)
    packets = []
    for i in range(0, len(wire), 5):
        packets += parser.feed(wire[i:i + 5])
    statuses = [p.record for p in packets if isinstance(p.record, Status)]
    params = [p.record for p in packets if isinstance(p.record, Parameters)]
    events = [p.record for p in packets if isinstance(p.record, DeviceEvent)]
    assert len(statuses) >= 5
    assert params and params[0].version_patch == 4
    assert any(isinstance(p.record, Progress) for p in packets)
    assert any(e.code == 22 for e in events)
    assert all(not p.demo for p in packets)
    assert parser.stats.crc_errors == parser.stats.malformed == parser.stats.sequence_gaps == 0
    # V1.0.4 FW-NEW-04 fix: clean boot has stop_code == 0 (never falsely claims unattributed stop 23).
    assert statuses[0].stop_code == 0
