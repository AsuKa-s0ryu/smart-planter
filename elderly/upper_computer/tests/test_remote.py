from dataclasses import replace
import time

import pytest
from PySide6.QtWidgets import QApplication

from protocol.control import Ack, Context, decode_ack, encode_command
from protocol.frame import Parameters, Status, StreamParser, crc8, encode
from services.remote import RemoteSession
from ui.main_window import MainWindow


def ack_bytes(seq=0, key=0, result=0, ctx=0, value=0):
    body = bytes((seq, key | (result << 3), ctx, value, 0x25))
    return b'\xd7' + body + bytes((crc8(body),))


def live_session(now=10):
    session = RemoteSession()
    session.update_gate(connected=True, demo=False, live=True, received_mono=now, now=now)
    assert session.set_enabled(True, now)
    query = session.next_write(now)
    assert query == encode_command(0, 0)
    assert session.receive_ack(decode_ack(ack_bytes()), now+.05)
    return session


@pytest.mark.parametrize('split', range(1, 8))
def test_ack_and_status_chunking_and_payload_markers(split):
    wire = encode(Status(uptime=0xd7), 0) + ack_bytes(1, 5, ctx=16) + encode(Parameters(), 1)
    parser = StreamParser(control=True)
    packets = []
    for i in range(0, len(wire), split):
        packets += parser.feed(wire[i:i+split])
    assert len(packets) == 2
    assert parser.control_acks == [Ack(1, 5, 0, Context(16))]
    assert parser.stats.crc_errors == parser.stats.malformed == parser.stats.sequence_gaps == 0


def test_corrupt_ack_resync_and_office_ack_never_accepted():
    parser = StreamParser(control=True)
    bad = bytearray(ack_bytes()); bad[-1] ^= 1
    packets = parser.feed(bytes(bad) + b'\xd6' + ack_bytes()[1:] + b'\xd7\x00' + encode(Status(), 0))
    assert len(packets) == 1 and not parser.control_acks
    assert parser.stats.control_errors >= 1
    with pytest.raises(ValueError):
        decode_ack(b'\xd6' + ack_bytes()[1:])


@pytest.mark.parametrize('ctx,value', [(4, 0), (160, 0), (0, 1), (88, 21), (96, 24), (104, 6), (128, 254)])
def test_invalid_remote_context_is_rejected(ctx, value):
    with pytest.raises(ValueError):
        decode_ack(ack_bytes(ctx=ctx, value=value))


def test_default_monitoring_never_yields_a_write():
    s = RemoteSession()
    s.update_gate(connected=True, demo=False, live=True, received_mono=10, now=10)
    assert s.next_write(10) is None
    assert not s.enqueue_key(1, Context(0), 10)


@pytest.mark.parametrize('demo,live,connected,received', [(True, True, True, 10), (False, False, True, 10),
                                                        (False, True, False, 10), (False, True, True, 0)])
def test_source_and_freshness_gate(demo, live, connected, received):
    s = RemoteSession()
    s.update_gate(connected=connected, demo=demo, live=live, received_mono=received, now=10)
    assert not s.set_enabled(True, 10)
    assert s.next_write(10) is None


def test_context_and_draft_checked_when_queuing_and_sending():
    s = live_session()
    ctx = Context(88, 12)
    s.context = ctx
    assert not s.enqueue_key(1, Context(88, 13), 10.1)
    assert s.enqueue_key(1, ctx, 10.1)
    assert not s.enqueue_key(1, ctx, 10.1)
    assert s.next_write(10.2) == encode_command(1, 1, ctx)
    assert not s.receive_ack(Ack(9, 1, 0, Context(88, 13)), 10.3)
    assert s.receive_ack(Ack(1, 1, 0, Context(88, 13)), 10.3)
    assert s.snapshot(10.3)['context']['value'] == 13


def test_timeout_reports_unknown_and_queries_without_repeating_action():
    s = live_session()
    assert s.enqueue_key(1, Context(0), 10.1)
    sent = s.next_write(10.1)
    assert sent[2] == 1
    assert s.next_write(11.61) is None
    assert s.last_result['status'] == 'unknown'
    s.update_gate(connected=True, demo=False, live=True, received_mono=12, now=12)
    assert s.next_write(12.62)[2] == 0


def test_old_firmware_no_capability_never_enables_keys():
    s = RemoteSession()
    s.update_gate(connected=True, demo=False, live=True, received_mono=10, now=10)
    assert s.set_enabled(True, 10)
    assert s.next_write(10)[2] == 0
    assert s.next_write(11.6) is None
    assert not s.snapshot(11.6)['ready']


def test_disable_reset_and_expiry_drop_pending_actions():
    for mode in ('disable', 'reset', 'expire', 'source'):
        s = live_session()
        assert s.enqueue_key(5, Context(0), 10.1)
        if mode == 'disable': s.set_enabled(False, 10.1)
        elif mode == 'reset': s.transport_reset()
        elif mode == 'source': s.update_gate(connected=True, demo=True, live=True, received_mono=10, now=10.1)
        assert s.next_write(14 if mode == 'expire' else 10.2) is None
        assert not s.enabled


def test_partial_write_disables_session_and_no_retry():
    s = live_session()
    assert s.enqueue_key(1, Context(0), 10.1)
    with pytest.raises(OSError):
        s.write_next(lambda outgoing: len(outgoing)-1, 10.1)
    assert not s.enabled and s.next_write(10.2) is None


def test_remote_ui_menu_labels_and_no_demo_commands(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = MainWindow(tmp_path, demo=True, auto_start=False)
    w.show()
    w.remote_shortcut.click()
    app.processEvents()
    assert w.pages.currentIndex() == 1
    assert not w.remote_panel.enable.isEnabled()
    for b in w.remote_panel.keys.values(): assert not b.isEnabled()
    state = dict(enabled=True, supported=True, ready=True, can_enable=True,
                 context=Context(104, 3).as_dict(), message='就绪')
    w.remote_panel.set_state(state)
    assert '增加' in w.remote_panel.keys[1].text()
    assert '确认保存' in w.remote_panel.keys[3].text()
    assert '取消' in w.remote_panel.keys[4].text()
    assert not w.remote_panel.keys[5].isEnabled()
    assert w.remote_panel.keys[1].minimumHeight() >= 52
    w.remote.transport_reset()
    w.close()
    for _ in range(10): app.processEvents()


@pytest.mark.parametrize('tag', ['11M0592','12MHz'])
def test_actual_v105_machine_wire_and_ack_parser(tag):
    import hashlib
    import json
    from pathlib import Path
    fixture = json.loads((Path(__file__).parent/'fixtures/MCU_WIRE_V105.json').read_text())['builds'][tag]
    wire = bytes.fromhex(fixture['wire_hex'])
    assert hashlib.sha256(wire).hexdigest() == fixture['wire_sha256']
    parser = StreamParser(control=True)
    packets = []
    for i in range(0,len(wire),3): packets += parser.feed(wire[i:i+3])
    assert len(parser.control_acks) == 15
    assert any(isinstance(p.record,Parameters) and p.record.version_patch==5 for p in packets)
    assert any(isinstance(p.record,Parameters) and p.record.uart_profile==(2 if tag=='11M0592' else 0) for p in packets)
    assert parser.stats.crc_errors == parser.stats.malformed == parser.stats.sequence_gaps == 0


@pytest.mark.parametrize('version,allowed', [(4,False),(5,True)])
def test_11m_same_bluetooth_2400_profile_is_version_scoped(version,allowed):
    p=Parameters(version_patch=version,uart_profile=2)
    parser=StreamParser()
    assert bool(parser.feed(encode(p,0))) == allowed


def test_real_receiver_worker_queries_then_sends_one_key_and_stops(tmp_path):
    import threading
    from PySide6.QtCore import Qt
    from communication.worker import Receiver

    class SerialPeer:
        def __init__(self):
            self.started = time.monotonic()
            self.next_status = 0
            self.seq = 0
            self.chunks = []
            self.writes = []
            self.ctx = 0
            self.closed = False

        @property
        def in_waiting(self): return 1

        def reset_input_buffer(self): pass

        def read(self,count):
            if self.chunks: return self.chunks.pop(0)
            elapsed=time.monotonic()-self.started
            if elapsed >= self.next_status:
                raw=encode(Status(uptime=self.next_status*100),self.seq)
                self.next_status+=1;self.seq=(self.seq+1)&255
                return raw
            time.sleep(.02)
            return b''

        def write(self,outgoing):
            self.writes.append(outgoing)
            assert outgoing[0] == 0xc7 and crc8(outgoing[1:5]) == outgoing[5]
            if outgoing[2] == 2: self.ctx=8
            self.chunks.append(ack_bytes(outgoing[1],outgoing[2],ctx=self.ctx))
            return len(outgoing)

        def close(self): self.closed=True

    peer=SerialPeer()
    remote=RemoteSession()
    receiver=Receiver(tmp_path/'worker.sqlite3','worker-test',port='TEST-ONLY',remote=remote,
                      serial_factory=lambda **kwargs:peer)
    failures=[]
    receiver.failure.connect(failures.append,Qt.DirectConnection)
    receiver.start()
    try:
        deadline=time.monotonic()+5
        while time.monotonic()<deadline and not remote.snapshot()['can_enable']: time.sleep(.02)
        assert remote.snapshot()['can_enable'] and not peer.writes
        assert remote.set_enabled(True)
        while time.monotonic()<deadline and not remote.snapshot()['ready']: time.sleep(.02)
        assert remote.enqueue_key(2,Context(0))
        while time.monotonic()<deadline and not remote.last_result: time.sleep(.02)
        assert remote.last_result['status']=='accepted'
        assert remote.context.state==1
        assert [b[2] for b in peer.writes].count(2)==1
        assert not failures
    finally:
        receiver.request_stop()
        assert receiver.wait(3000)
    assert peer.closed and not remote.enabled
