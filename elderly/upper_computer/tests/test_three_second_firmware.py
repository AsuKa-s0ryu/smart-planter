import hashlib
import json
from pathlib import Path

import pytest

from protocol.frame import Parameters, StreamParser, encode


@pytest.mark.parametrize('profile',[0,2])
def test_v106_accepts_three_seconds_and_uart_profile(profile):
    p=Parameters(version_patch=6,uart_profile=profile,seconds=3,seconds_max=3)
    packet=StreamParser().feed(encode(p,0))
    assert len(packet)==1 and packet[0].record.seconds==3
    assert packet[0].record.seconds_max==3


@pytest.mark.parametrize('seconds,maximum',[(4,3),(5,3),(3,5)])
def test_v106_rejects_inconsistent_duration(seconds,maximum):
    p=Parameters(version_patch=6,seconds=seconds,seconds_max=maximum)
    parser=StreamParser()
    assert not parser.feed(encode(p,0)) and parser.stats.malformed==1


@pytest.mark.parametrize('patch',[3,4,5])
def test_legacy_firmware_keeps_five_second_compatibility(patch):
    assert StreamParser().feed(encode(Parameters(version_patch=patch,seconds=5,seconds_max=5),0))


@pytest.mark.parametrize('tag', ['11M0592','12MHz'])
def test_actual_v106_machine_wire_and_remote_ack(tag):
    fixture=json.loads((Path(__file__).parent/'fixtures/MCU_WIRE_V106.json').read_text())['builds'][tag]
    wire=bytes.fromhex(fixture['wire_hex'])
    assert hashlib.sha256(wire).hexdigest()==fixture['wire_sha256']
    parser=StreamParser(control=True)
    packets=[]
    for i in range(0,len(wire),3):
        packets+=parser.feed(wire[i:i+3])
    parameters=[p.record for p in packets if isinstance(p.record,Parameters)]
    assert parameters and all(p.version_patch==6 and p.seconds==p.seconds_max==3 for p in parameters)
    assert all(p.uart_profile==(2 if tag=='11M0592' else 0) for p in parameters)
    assert len(parser.control_acks)==15
    assert parser.stats.crc_errors==parser.stats.malformed==parser.stats.sequence_gaps==0
