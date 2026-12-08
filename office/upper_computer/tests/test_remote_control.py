"""Remote tests use only in-memory/fake transports, never a hardware port."""
import os
import threading
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pytest
import serial
from PySide6.QtWidgets import QApplication

from protocol.control import Ack, Context, decode_ack, encode_command
from protocol.frame import StreamParser, Sample, crc8, encode
from services.remote import RemoteSession
from communication.worker import Receiver
from database.store import Store


def ack_bytes(seq=0, key=0, context=0, value1=0, value2=0, result=0):
    body = bytes((seq, key | (result << 3), context, value1, value2))
    return b'\xd6' + body + bytes((crc8(body),))


def ready_session(now=10.0):
    remote = RemoteSession()
    remote.update_gate(connected=True, demo=False, live=True, fresh=True, wrong_product=False, now=now)
    assert remote.set_enabled(True, binding_confirmed=True)
    query = remote.next_write(now)
    assert query[2] == 0
    assert remote.receive_ack(decode_ack(ack_bytes(query[1])), now + .01)
    assert remote.snapshot(now + .01)['ready']
    return remote


def test_command_crc_and_schema():
    assert encode_command(255, 4, 168) == bytes((0xc6, 255, 4, 168, crc8(bytes((255, 4, 168)))))
    with pytest.raises(ValueError):
        encode_command(0, 5, 0)
    with pytest.raises(ValueError):
        decode_ack(ack_bytes(context=22 << 3))
    with pytest.raises(ValueError):
        decode_ack(ack_bytes(context=11 << 3, value1=24))
    assert decode_ack(ack_bytes(context=0, value1=1)).context.value1 == 1  # non-editor draft is opaque
    with pytest.raises(ValueError):
        decode_ack(ack_bytes(context=16 << 3, value1=0))


@pytest.mark.parametrize('split', range(1, 7))
def test_ack_partial_sticky_and_status_statistics(split):
    parser = StreamParser(control=True)
    raw = ack_bytes(33, context=11 << 3, value1=23, value2=59)
    assert parser.feed(raw[:split]) == []
    packets = parser.feed(raw[split:] + encode(Sample(seq=8)) + ack_bytes(34))
    assert [p.sample.seq for p in packets] == [8]
    assert [a.seq for a in parser.pop_control_acks()] == [33, 34]
    assert parser.stats.frames == 1
    assert parser.stats.noise_bytes == parser.stats.crc_errors == 0


def test_corrupt_ack_reconnect_and_bounded_demux():
    parser = StreamParser(control=True)
    bad = bytearray(ack_bytes())
    bad[-1] ^= 1
    assert len(parser.feed(bad + encode(Sample()))) == 1
    assert parser.pop_control_acks() == []
    assert parser.stats.noise_bytes == parser.stats.crc_errors == 0
    parser.feed(ack_bytes()[:4])
    parser.reconnect()
    assert len(parser.feed(encode(Sample(seq=4)))) == 1
    parser.feed(b'\xd6' * 100000)
    assert len(parser.buffer) < 7
    assert len(parser.pop_control_acks()) <= 64


@pytest.mark.parametrize('lost', range(1, 7))
def test_ack_lost_bytes_preserve_next_status(lost):
    parser = StreamParser(control=True)
    broken = ack_bytes(3)[:-lost]
    packets = parser.feed(broken + encode(Sample(seq=8)))
    assert [p.sample.seq for p in packets] == [8]


def test_ack_marker_within_telemetry_payload_is_not_demultiplexed():
    parser = StreamParser(control=True)
    sample = Sample(seq=214, adc_raw=214, dry_limit=214, ticks=0xd6d6)
    assert parser.feed(encode(sample))[0].sample == sample
    assert parser.pop_control_acks() == []


def test_ack_mixed_with_elderly_frame_keeps_product_isolation():
    body = bytes((0x21, 11, 7, 3)) + b'\xd6' * 10
    elderly = b'\xa5\x5a' + body + bytes((crc8(body),))
    parser = StreamParser(control=True)
    packets = parser.feed(ack_bytes(1) + elderly + encode(Sample(seq=2)) + ack_bytes(3))
    assert [packet.sample.seq for packet in packets] == [2]
    assert [a.seq for a in parser.pop_control_acks()] == [1, 3]
    assert parser.pop_wrong_product_count() == 1
    assert parser.stats.header_errors == parser.stats.crc_errors == parser.stats.noise_bytes == 0


def test_remote_default_off_and_binding_required():
    remote = RemoteSession()
    remote.update_gate(connected=True, demo=False, live=True, fresh=True, wrong_product=False, now=10)
    assert remote.next_write(10) is None
    assert not remote.set_enabled(True)
    assert not remote.enqueue_key(1, 0, now=10)


@pytest.mark.parametrize('field,value', [('demo', True), ('live', False), ('fresh', False), ('wrong_product', True), ('connected', False)])
def test_gate_prevents_writes(field, value):
    gate = dict(connected=True, demo=False, live=True, fresh=True, wrong_product=False, now=10)
    gate[field] = value
    remote = RemoteSession()
    remote.update_gate(**gate)
    remote.set_enabled(True, binding_confirmed=True)
    assert remote.next_write(10) is None
    assert not remote.snapshot(10)['ready']


def test_unsupported_firmware_no_key_and_query_timeout():
    remote = RemoteSession()
    remote.update_gate(connected=True, demo=False, live=True, fresh=True, wrong_product=False, now=10)
    remote.set_enabled(True, binding_confirmed=True)
    assert remote.next_write(10)[2] == 0
    assert not remote.enqueue_key(1, 0, now=10.1)
    remote.next_write(12)
    assert not remote.snapshot(12)['supported']


def test_one_outstanding_wrong_delayed_ack_timeout_no_retry():
    remote = ready_session()
    assert remote.enqueue_key(1, 0, now=10.02)
    assert not remote.enqueue_key(2, 0, now=10.02)
    command = remote.next_write(10.03)
    assert command[2] == 1
    assert not remote.receive_ack(decode_ack(ack_bytes(command[1] + 1, key=1)), 10.04)
    assert not remote.receive_ack(decode_ack(ack_bytes(command[1], key=2)), 10.04)
    assert remote.next_write(10.2) is None
    next_command = remote.next_write(12)
    assert next_command is None or next_command[2] == 0
    state = remote.snapshot(12)
    assert state['last_result']['status'] == 'unknown'
    assert not state['ready']
    assert not remote.receive_ack(decode_ack(ack_bytes(command[1], key=1)), 12.1)


def test_context_expiry_expected_context_and_8bit_wrap():
    remote = ready_session()
    assert not remote.enqueue_key(1, 8, now=10.02)
    assert not remote.enqueue_key(1, 0, now=14)
    remote = ready_session()
    assert remote.enqueue_key(1, 0, now=10.02)
    assert remote.next_write(14)[2] == 0  # expired queued key was discarded
    remote = ready_session()
    remote._next_seq = 255
    assert remote.enqueue_key(4, 0, now=10.02)
    command = remote.next_write(10.03)
    assert command[1] == 255
    assert remote.receive_ack(decode_ack(ack_bytes(255, key=4, context=8)), 10.04)
    assert remote.enqueue_key(4, 8, now=10.05)
    assert remote.next_write(10.06)[1] == 0


def test_disable_disconnect_and_bad_source_drop_queued_commands():
    remote = ready_session()
    assert remote.enqueue_key(1, 0, now=10.02)
    remote.transport_reset('断线')
    assert remote.next_write(10.03) is None
    assert not remote.snapshot(10.03)['enabled']
    remote = ready_session()
    assert remote.enqueue_key(1, 0, now=10.02)
    remote.update_gate(connected=True, demo=False, live=False, fresh=False, wrong_product=True, now=10.03)
    assert remote.next_write(10.04) is None
    assert not remote.snapshot(10.04)['bound']


@pytest.mark.parametrize('result', [1, 2, 3])
def test_rejected_or_duplicate_action_requires_new_query(result):
    remote = ready_session()
    assert remote.enqueue_key(1, 0, now=10.02)
    command = remote.next_write(10.03)
    remote.receive_ack(decode_ack(ack_bytes(command[1], key=1, result=result)), 10.04)
    assert not remote.snapshot(10.04)['ready']
    assert remote.snapshot(10.04)['last_result']['status'] == 'rejected'
    assert remote.next_write(10.05)[2] == 0


def test_clock_macro_never_uses_main_s1_and_stops_on_interference():
    remote = ready_session()
    assert remote.enqueue_clock_sync(12, 34, now=10.02)
    command = remote.next_write(10.03)
    assert command[2:] == encode_command(command[1], 4, 0)[2:]
    assert remote.receive_ack(decode_ack(ack_bytes(command[1], key=4, context=8)), 10.04)
    command = remote.next_write(10.05)
    assert command[2] == 3  # menu clock -> hour editor
    # A physical key/local menu change invalidates the expected transition.
    remote.receive_ack(decode_ack(ack_bytes(command[1], key=3, context=16)), 10.06)
    assert remote.snapshot(10.06)['clock_sync']['status'] == 'aborted'
    assert remote.next_write(10.07) is None


def test_clock_macro_hhmm_only_shortest_verified_steps():
    remote = ready_session()
    assert remote.enqueue_clock_sync(23, 59, now=10.02)
    now = 10.03
    expected = [(4, 8, 0, 0), (3, 88, 0, 0), (2, 88, 23, 0),
                (3, 96, 23, 0), (2, 96, 23, 59), (3, 8, 0, 0)]
    for key, context, hour, minute in expected:
        command = remote.next_write(now)
        assert command and command[2] == key
        remote.receive_ack(decode_ack(ack_bytes(command[1], key, context, hour, minute)), now + .001)
        now += .01
    assert remote.snapshot(now)['clock_sync']['status'] == 'keys_complete'
    remote.observe_telemetry(Sample(rtc=(0, 0x59, 0x23, 1, 1, 1, 0x26)))
    assert remote.snapshot(now)['clock_sync']['status'] == 'confirmed'


@pytest.mark.parametrize('state', [0, 1, 7, 10, 11, 12, 13, 14, 15, 20, 21])
def test_clock_navigation_never_sends_s1_from_main(state):
    remote = ready_session()
    remote.context = Context(state << 3)
    assert remote.enqueue_clock_sync(2, 3, now=10.02)
    command = remote.next_write(10.03)
    assert not (state == 0 and command[2] == 1)
    assert command[3] == state << 3


@pytest.mark.parametrize('menu_item', range(10))
def test_clock_main_menu_remembers_previous_item(menu_item):
    remote = ready_session()
    assert remote.enqueue_clock_sync(2, 3, now=10.02)
    command = remote.next_write(10.03)
    assert command[2] == 4
    assert remote.receive_ack(decode_ack(ack_bytes(command[1], key=4, context=(menu_item + 1) << 3)), 10.04)
    assert remote.snapshot(10.04)['clock_sync']['status'] == 'running'
    command = remote.next_write(10.05)
    assert command[2] == (3 if menu_item == 0 else (2 if menu_item < 5 else 1))


@pytest.mark.parametrize('state', [11, 12])
def test_clock_cancels_previous_clock_draft_before_new_hhmm(state):
    remote = ready_session()
    remote.context = Context(state << 3, 7, 20)
    assert remote.enqueue_clock_sync(23, 59, now=10.02)
    command = remote.next_write(10.03)
    assert command[2] == 4
    assert remote.receive_ack(decode_ack(ack_bytes(command[1], key=4, context=8)), 10.04)
    command = remote.next_write(10.05)
    assert command[2] == 3


def test_clock_pump_interference_and_freshness_loss_abort():
    remote = ready_session()
    assert remote.enqueue_clock_sync(12, 34, now=10.02)
    remote.observe_telemetry(Sample(flags=1, pump_left=50))
    assert remote.snapshot(10.03)['clock_sync']['status'] == 'aborted'
    remote = ready_session()
    assert remote.enqueue_clock_sync(12, 34, now=10.02)
    assert remote.next_write(14) is not None  # fresh query only, never a menu key
    assert remote.snapshot(14)['clock_sync']['status'] == 'aborted'
    remote = ready_session()
    remote.observe_telemetry(Sample(flags=1, pump_left=50))
    assert not remote.enqueue_clock_sync(12, 34, now=10.02)


@pytest.mark.parametrize('delta_wall,delta_mono,reason', [(3, 3, '分钟'), (120, .1, '跳变'), (-120, .1, '跳变')])
def test_computer_clock_sync_aborts_minute_boundary_or_wall_jump(monkeypatch, delta_wall, delta_mono, reason):
    target_epoch = time.mktime((2026, 12, 8, 23, 59, 58, 0, 0, -1))
    monkeypatch.setattr('services.remote.time.time', lambda: target_epoch)
    remote = ready_session()
    assert remote.enqueue_clock_sync(23, 59, now=10.02, target_epoch=target_epoch)
    monkeypatch.setattr('services.remote.time.time', lambda: target_epoch + delta_wall)
    command = remote.next_write(10.02 + delta_mono)
    assert command is None or command[2] == 0
    state = remote.snapshot(10.02 + delta_mono)['clock_sync']
    assert state['status'] == 'aborted' and reason in state['message']


def test_late_save_ack_across_minute_never_reports_current_pc_time_confirmed(monkeypatch):
    target_epoch = time.mktime((2026, 12, 8, 23, 59, 59, 0, 0, -1))
    wall = [target_epoch]
    monkeypatch.setattr('services.remote.time.time', lambda: wall[0])
    remote = ready_session()
    remote.context = Context(12 << 3, 23, 59)
    assert remote.enqueue_clock_sync(23, 59, now=10.02, target_epoch=target_epoch)
    remote.clock.editing_clock = True
    command = remote.next_write(10.03)
    assert command[2] == 3
    wall[0] += 1
    remote.receive_ack(decode_ack(ack_bytes(command[1], key=3, context=8)), 11.03)
    assert remote.snapshot(11.03)['clock_sync']['status'] == 'aborted'
    remote.observe_telemetry(Sample(rtc=(0, 0x59, 0x23, 1, 1, 1, 0x26)))
    assert remote.snapshot(11.03)['clock_sync']['status'] == 'aborted'


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def until(app, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not predicate():
        app.processEvents()
        time.sleep(.003)
    app.processEvents()
    assert predicate(), 'fake worker timed out'


class RemoteSerial:
    """Fast fake with correctly spaced device ticks and no physical serial IO."""
    instances = []
    ack_enabled = True
    disconnect_after_key = False
    partial_write = False
    source_demo = False

    def __init__(self, **kwargs):
        self.instances.append(self)
        self.kwargs = kwargs
        self.created_thread = threading.get_ident()
        self.writes = []
        self.write_threads = []
        self.reset_count = 0
        self.pending = b''
        self.seq = 0
        self.reads = 0
        self.base = time.monotonic()
        self.last_sample = float('-inf')
        self.disconnected = False

    def reset_input_buffer(self):
        self.reset_count += 1
        self.pending = b''

    @property
    def in_waiting(self):
        return len(self.pending)

    def read(self, n):
        time.sleep(.01)
        self.reads += 1
        if self.disconnected:
            raise serial.SerialException('fake disconnect')
        raw, self.pending = self.pending, b''
        now = time.monotonic()
        if now - self.last_sample >= .25:
            flags = 0x80 if self.source_demo else 0
            raw += encode(Sample(seq=self.seq, ticks=int((now-self.base)*100) & 65535, flags=flags))
            self.seq = (self.seq + 1) & 255
            self.last_sample = now
        return raw

    def write(self, raw):
        self.writes.append(raw)
        self.write_threads.append(threading.get_ident())
        if raw[2] and self.disconnect_after_key:
            self.disconnected = True
        if self.ack_enabled:
            self.pending += ack_bytes(raw[1], key=raw[2])
        return 2 if self.partial_write else len(raw)

    def close(self):
        pass


def start_fake(app, tmp_path, fake=RemoteSerial, demo=False, reconnect=False):
    fake.instances = []
    worker = Receiver(tmp_path / 'remote.sqlite3', demo, 'COM-IN-MEMORY', reconnect=reconnect, serial_factory=fake)
    snapshots = []
    worker.snapshot.connect(snapshots.append)
    worker.start()
    until(app, lambda: any(s['quality_live'] for s in snapshots))
    return worker, snapshots, fake.instances[0]


def stop_fake(app, worker):
    worker.stop()
    until(app, lambda: not worker.isRunning())


def test_worker_default_off_zero_writes_and_ack_not_stored(app, tmp_path):
    worker, snapshots, fake = start_fake(app, tmp_path)
    try:
        until(app, lambda: len(snapshots) >= 3)
        assert fake.writes == []
        assert not worker.enqueue_key(1, 0)
        assert worker.enqueue_remote_enabled(True, binding_confirmed=True)
        until(app, lambda: any(s['remote']['ready'] for s in snapshots))
        assert worker.enqueue_key(4, 0)
        until(app, lambda: any(s['remote']['last_result'] for s in snapshots))
        assert [raw[2] for raw in fake.writes][:2] == [0, 4]
        assert all(t == fake.created_thread and t != threading.get_ident() for t in fake.write_threads)
        assert fake.kwargs['write_timeout'] == .1
        assert snapshots[-1]['statistics']['noise_bytes'] == snapshots[-1]['statistics']['crc_errors'] == 0
    finally:
        stop_fake(app, worker)
    store = Store(tmp_path / 'remote.sqlite3', 'device')
    try:
        assert store.sample_count(0, time.time() + 1) == snapshots[-1]['statistics']['frames']
    finally:
        store.close()


def test_worker_old_firmware_only_queries_never_actions(app, tmp_path):
    class Old(RemoteSerial):
        ack_enabled = False
    worker, snapshots, fake = start_fake(app, tmp_path, Old)
    try:
        assert worker.enqueue_remote_enabled(True, binding_confirmed=True)
        until(app, lambda: len(fake.writes) >= 1)
        assert not worker.enqueue_key(1, 0)
        until(app, lambda: '未响应' in snapshots[-1]['remote']['message'])
        assert all(raw[2] == 0 for raw in fake.writes)
        assert not snapshots[-1]['remote']['supported']
    finally:
        stop_fake(app, worker)


def test_worker_timeout_unknown_no_key_retry(app, tmp_path):
    worker, snapshots, fake = start_fake(app, tmp_path)
    try:
        worker.enqueue_remote_enabled(True, binding_confirmed=True)
        until(app, lambda: any(s['remote']['ready'] for s in snapshots))
        fake.ack_enabled = False
        assert worker.enqueue_key(1, 0)
        until(app, lambda: snapshots[-1]['remote']['last_result'] is not None)
        assert snapshots[-1]['remote']['last_result']['status'] == 'unknown'
        assert [raw[2] for raw in fake.writes].count(1) == 1
    finally:
        stop_fake(app, worker)


def test_worker_disconnect_clears_pending_and_never_replays(app, tmp_path):
    class Disconnect(RemoteSerial):
        disconnect_after_key = True
    worker, snapshots, fake = start_fake(app, tmp_path, Disconnect, reconnect=True)
    try:
        worker.enqueue_remote_enabled(True, binding_confirmed=True)
        until(app, lambda: any(s['remote']['ready'] for s in snapshots))
        assert worker.enqueue_key(1, 0)
        until(app, lambda: len(Disconnect.instances) >= 2)
        until(app, lambda: snapshots[-1]['transport_connected'] and not snapshots[-1]['remote']['enabled'])
        assert not snapshots[-1]['remote']['enabled']
        assert Disconnect.instances[1].writes == []
        assert Disconnect.instances[1].reset_count == 1
    finally:
        stop_fake(app, worker)


def test_worker_partial_write_invalidates_and_never_replays(app, tmp_path):
    worker, snapshots, fake = start_fake(app, tmp_path)
    try:
        worker.enqueue_remote_enabled(True, binding_confirmed=True)
        until(app, lambda: any(s['remote']['ready'] for s in snapshots))
        fake.partial_write = True
        assert worker.enqueue_key(1, 0)
        until(app, lambda: not worker.isRunning())
        assert [raw[2] for raw in fake.writes].count(1) == 1
        assert worker.remote.snapshot()['last_result']['status'] == 'unknown'
    finally:
        stop_fake(app, worker)


def test_demo_worker_refuses_remote_enable_even_with_port(app, tmp_path):
    class Demo(RemoteSerial):
        source_demo = True
    worker, snapshots, fake = start_fake(app, tmp_path, Demo, demo=True)
    try:
        assert not worker.enqueue_remote_enabled(True, binding_confirmed=True)
        assert fake.writes == []
    finally:
        stop_fake(app, worker)


@pytest.mark.parametrize('mismatch', ['demo', 'elderly', 'discontinuity'])
def test_worker_source_product_or_reset_invalidates_authorization(app, tmp_path, mismatch):
    worker, snapshots, fake = start_fake(app, tmp_path)
    try:
        assert worker.enqueue_remote_enabled(True, binding_confirmed=True)
        until(app, lambda: any(s['remote']['ready'] for s in snapshots))
        if mismatch == 'elderly':
            body = bytes((0x21, 11, 7, 3)) + b'\xd6' * 10
            fake.pending += b'\xa5\x5a' + body + bytes((crc8(body),))
        elif mismatch == 'demo':
            fake.pending += encode(Sample(seq=99, flags=0x80))
        else:
            fake.pending += encode(Sample(seq=99, ticks=500))
        until(app, lambda: not snapshots[-1]['remote']['enabled'])
        assert not worker.enqueue_key(1, 0)
        assert not snapshots[-1]['remote']['bound']
        assert all(raw[2] == 0 for raw in fake.writes)
    finally:
        stop_fake(app, worker)
