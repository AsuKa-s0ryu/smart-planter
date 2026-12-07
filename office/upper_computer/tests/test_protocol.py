from dataclasses import replace
import random

import pytest

from protocol.frame import (Sample, StreamParser, crc8, encode, decode, FRAME_SIZE,
                            DEMO_FLAG, VERSION, bcd)


def test_crc_known_check_vector():
    assert crc8(b'123456789') == 0xf4  # CRC-8/SMBUS check value.


@pytest.mark.parametrize('raw', [-880, -1, 0, 85 * 16, 2000])
def test_roundtrip_and_signed_temperature(raw):
    sample = Sample(seq=255, temp_raw=raw, ticks=65535)
    assert decode(encode(sample)) == sample
    assert sample.temperature == raw / 16
    assert len(encode(sample)) == FRAME_SIZE == 42


@pytest.mark.parametrize('split', range(1, FRAME_SIZE))
def test_every_half_packet_split(split):
    raw = encode(Sample())
    parser = StreamParser()
    assert parser.feed(raw[:split]) == []
    assert parser.feed(raw[split:])[0].sample == Sample()


def test_sticky_noise_lost_byte_and_crc_resynchronization():
    one = encode(Sample(seq=1))
    broken = bytearray(encode(Sample(seq=2)))
    broken[-1] ^= 0x20
    three = encode(Sample(seq=3))
    parser = StreamParser()
    packets = parser.feed(b'noise\xa5' + one + broken + three[:9] + three[10:] + encode(Sample(seq=4)))
    assert [p.sample.seq for p in packets] == [1, 4]
    assert packets[-1].missing == 2
    assert parser.stats.crc_errors >= 2
    assert parser.stats.noise_bytes >= 5


def test_wrap_duplicate_and_reset_discontinuity():
    parser = StreamParser()
    packets = parser.feed(b''.join(encode(Sample(seq=n)) for n in [254, 255, 0, 0, 1, 4, 0]))
    assert [p.sample.seq for p in packets] == [254, 255, 0, 1, 4, 0]
    assert parser.stats.duplicates == 1
    assert parser.stats.lost_frames == 2
    assert packets[-1].discontinuity and not packets[-1].missing


def test_reconnect_drops_half_packet_and_resets_sequence_only():
    parser = StreamParser()
    parser.feed(encode(Sample(seq=99)))
    parser.feed(encode(Sample(seq=100))[:14])
    parser.reconnect()
    result = parser.feed(encode(Sample(seq=0)))
    assert len(result) == 1 and not result[0].discontinuity
    assert parser.stats.frames == 2 and not parser.stats.lost_frames


def test_source_isolation_in_both_directions():
    assert StreamParser().feed(encode(Sample(flags=DEMO_FLAG))) == []
    assert StreamParser(demo=True).feed(encode(Sample())) == []
    assert StreamParser(demo=True).feed(encode(Sample(flags=DEMO_FLAG)))


def test_invalid_header_and_semantically_bad_frame():
    parser = StreamParser()
    wrong_product = bytearray(encode(Sample()))
    wrong_product[2] = 0x21
    invalid = bytearray(encode(Sample(seq=2)))
    invalid[5] = 9
    invalid[-1] = crc8(invalid[2:-1])
    result = parser.feed(wrong_product + invalid + encode(Sample(seq=3)))
    assert len(result) == 1
    assert parser.stats.header_errors and parser.stats.field_errors


def test_invalid_sensor_values_are_not_zero():
    assert Sample(temp_status=4, temp_raw=0).temperature is None
    assert Sample(temp_raw=3000).temperature is None


def test_rtc_bcd_calendar_and_clock_status():
    assert Sample().device_time == '2026-01-01T12:00:00'
    assert Sample(rtc=(0, 0, 0x12, 0x31, 0x02, 1, 0x26)).device_time is None
    assert Sample(rtc=(0, 0x6a, 0, 1, 1, 1, 0x26)).device_time is None
    assert Sample(rtc_status=4).device_time is None
    assert Sample(rtc=(0x80, 0, 0, 1, 1, 1, 0x26)).device_time is None


def test_random_chunking_and_buffer_bounded_after_noise():
    rng = random.Random(49)
    raw = b''.join(encode(Sample(seq=i % 256, temp_raw=i % 800)) for i in range(1000))
    parser = StreamParser()
    packets = []
    while raw:
        length = rng.randrange(1, 98)
        packets.extend(parser.feed(raw[:length]))
        raw = raw[length:]
    assert len(packets) == 1000 and parser.stats.lost_frames == 0
    parser.feed(b'x' * 100000 + b'\xa5')
    assert len(parser.buffer) == 1
