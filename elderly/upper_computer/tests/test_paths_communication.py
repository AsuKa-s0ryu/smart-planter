import threading
import time

import pytest
import serial

from app.paths import Profiles, data_root, database_path
from communication.worker import Receiver
from protocol.frame import Status, encode


def test_profiles_are_local_names_not_com_identity(tmp_path):
    profiles = Profiles(tmp_path)
    a = profiles.create("客厅花盆")
    b = profiles.create("客厅花盆")
    assert a["id"] != b["id"]
    profiles.bind(a["id"], "COM7", "BTHENUM\\example")
    assert Profiles(tmp_path).items[0]["endpoint"] == "COM7"
    assert database_path(tmp_path, a["id"]) != database_path(tmp_path, b["id"])
    assert database_path(tmp_path, a["id"], demo=True) != database_path(tmp_path, a["id"])
    assert data_root(tmp_path) == tmp_path
    with pytest.raises(ValueError):
        database_path(tmp_path, "../escape")


class FakeSerial:
    def __init__(self, *args, **kwargs):
        self.writes = []
        self.closed = False
        self.reset = False
        self.chunks = [encode(Status(uptime=100), 0)]

    @property
    def in_waiting(self):
        return len(self.chunks[0]) if self.chunks else 0

    def reset_input_buffer(self):
        self.reset = True

    def read(self, count):
        if self.chunks:
            return self.chunks.pop(0)
        time.sleep(.01)
        return b""

    def close(self):
        self.closed = True


def test_receiver_uses_background_no_write_and_stops_cleanly(tmp_path):
    fake = FakeSerial()
    receiver = Receiver(tmp_path / "db.sqlite3", "device-a", port="COM7", serial_factory=lambda **kw: fake)
    receiver.start()
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and receiver.valid_frames == 0:
        time.sleep(.01)
    receiver.request_stop()
    assert receiver.wait(2000)
    assert receiver.valid_frames >= 1
    assert fake.closed and fake.reset
    assert not fake.writes


def test_two_instances_do_not_overwrite_other_device_profiles(tmp_path):
    a, b = Profiles(tmp_path), Profiles(tmp_path)
    first = a.create("客厅")
    second = b.create("卧室")
    assert {p["id"] for p in Profiles(tmp_path).items} == {first["id"], second["id"]}
    a.bind(first["id"], "COM7")
    profiles = Profiles(tmp_path)
    assert {p["id"] for p in profiles.items} == {first["id"], second["id"]}
    assert next(p for p in profiles.items if p["id"] == first["id"])["endpoint"] == "COM7"


def test_serial_exception_reopens_port_and_clears_input_buffer(tmp_path):
    class InterruptedSerial(FakeSerial):
        def read(self, count):
            raise serial.SerialException("simulated Bluetooth interruption")
    opened = []
    def factory(**kwargs):
        item = InterruptedSerial() if not opened else FakeSerial()
        opened.append(item)
        return item
    receiver = Receiver(tmp_path / "reconnect.sqlite3", "device-a", port="COM7", serial_factory=factory)
    receiver.start()
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline and receiver.valid_frames < 1:
        time.sleep(.01)
    receiver.request_stop()
    assert receiver.wait(2000)
    assert len(opened) == 2
    assert all(p.reset and p.closed for p in opened)
    assert receiver.valid_frames == 1
    assert all(not p.writes for p in opened)
