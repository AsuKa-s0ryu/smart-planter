from dataclasses import replace

import pytest

from protocol.frame import (DeviceEvent, Parameters, Progress, Status, StreamParser,
                            crc8, decode, encode)


def test_crc_check_and_signed_temperature():
    assert crc8(b"123456789") == 0xF4
    value = Status(temp_raw=-88, uptime=0x12345678)
    frame = encode(value, 255)
    assert len(frame) == 38
    parsed = decode(frame)
    assert parsed.record == value
    assert parsed.record.temp_c == -5.5


@pytest.mark.parametrize("record,size", [(Status(), 32), (Parameters(), 27),
                                         (Progress(), 19), (DeviceEvent(), 11)])
def test_exact_layout_roundtrip(record, size):
    frame = encode(record, 7)
    assert frame[:5] == bytes([0xA5, 0x5A, 0x21, size, 7])
    assert decode(frame).record == record


def test_every_possible_split_and_sticky_headers_in_payload():
    a = encode(Status(uptime=0x5AA5), 254)
    b = encode(Progress(uptime=100), 255)
    for split in range(len(a) + 1):
        parser = StreamParser(demo=False)
        got = parser.feed(a[:split]) + parser.feed(a[split:] + b)
        assert [p.seq for p in got] == [254, 255]
    parser = StreamParser(demo=False)
    assert len(parser.feed(b"noise" + a + b)) == 2


def test_crc_dropped_byte_and_bad_length_resynchronize():
    frame = encode(Status(), 0)
    corrupt = bytearray(frame)
    corrupt[12] ^= 1
    parser = StreamParser(demo=False)
    got = parser.feed(bytes(corrupt) + frame[:11] + frame[12:] + b"\xa5\x5a\x21\xff" + encode(Status(uptime=300), 3))
    assert got[-1].seq == 3
    assert parser.stats.crc_errors >= 1
    assert parser.stats.bad_lengths >= 1
    assert len(parser.buffer) < 40


def test_office_is_different_product_and_source_isolation():
    office_body = bytes([0x11, 36, 0]) + bytes(36)
    office_frame = b"\xa5\x5a" + office_body + bytes([crc8(office_body)])
    parser = StreamParser(demo=False)
    assert not parser.feed(office_frame)
    assert parser.stats.office_frames == 1
    assert parser.stats.crc_errors == 0
    assert not parser.feed(encode(Status(), 0, demo=True))
    assert parser.stats.source_errors == 1
    assert StreamParser(demo=True).feed(encode(Status(), 0, demo=True))[0].demo


def test_sequence_wrap_gap_duplicate_and_reset():
    parser = StreamParser(demo=False)
    got = []
    for seq, tick in [(254, 100), (255, 200), (0, 300), (3, 400)]:
        got += parser.feed(encode(Status(uptime=tick), seq))
    assert parser.stats.sequence_gaps == 2
    assert not got[2].discontinuity
    assert got[3].discontinuity
    duplicate = parser.feed(encode(Status(uptime=400), 3))[0]
    assert duplicate.duplicate
    # Same seq with changed uptime is ambiguous, not a silently discarded duplicate.
    assert parser.feed(encode(Status(uptime=20), 3))[0].discontinuity
    parser.reset()
    assert not parser.feed(encode(Status(uptime=100), 0))[0].discontinuity


def test_invalid_measurements_are_not_zero():
    sample = replace(Status(), health=0, temp_raw=320, raw=150)
    assert sample.temp_c is None
    assert sample.adc is None


def test_noise_storage_bounded_and_frozen_frames():
    parser = StreamParser(demo=False)
    frame = encode(Status(), 1)
    data = bytearray(frame)
    got = parser.feed(b"x" * 200_000 + data)
    data[10] ^= 8
    assert len(got) == 1
    assert got[0].raw == frame
    assert len(parser.buffer) < 40
