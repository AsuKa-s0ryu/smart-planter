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
