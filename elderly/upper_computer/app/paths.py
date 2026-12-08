import json
import os
from pathlib import Path
import re
import tempfile
import uuid

from PySide6.QtCore import QLockFile, QStandardPaths


def data_root(explicit=None):
    configured = explicit or os.environ.get("CAREBLOOM_DATA_DIR")
    if configured:
        path = Path(configured).expanduser().resolve()
    elif Path("D:/温度计PCB").is_dir():
        path = Path("D:/温度计PCB/CareBloom数据")
    else:
        location = QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
        if not location:
            raise OSError("无法确定用户数据目录，请通过--data-dir选择可写目录")
        path = Path(location)
    path.mkdir(parents=True, exist_ok=True)
    # The Qt path can be absent or unwritable. Never silently create another history.
    with tempfile.TemporaryFile(dir=path) as probe:
        probe.write(b"CareBloom")
        probe.flush()
    return path


def database_path(root, profile_id, *, demo=False):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", profile_id):
        raise ValueError("无效设备档案ID")
    return Path(root) / "profiles" / profile_id / ("elderly_demo.sqlite3" if demo else "elderly_device.sqlite3")


class Profiles:
    def __init__(self, root):
        self.path = Path(root) / "device_profiles.json"
        self.items = []
        self.refresh()

    def refresh(self):
        if self.path.exists():
            value = json.loads(self.path.read_text(encoding="utf-8"))
            if value.get("product") != 2 or value.get("schema") != 1:
                raise ValueError("设备档案格式或产品不匹配")
            self.items = value["profiles"]
            for item in self.items:
                database_path(self.path.parent, item["id"])

    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".writing")
        temporary.write_text(json.dumps({"product": 2, "schema": 1, "profiles": self.items}, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def _mutate(self, change):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(self.path) + ".lock")
        if not lock.tryLock(2000):
            raise ValueError("设备档案正由另一个窗口更新，请稍后重试")
        try:
            self.refresh()
            result = change()
            self._write()
            return result
        finally:
            lock.unlock()

    def create(self, name, bluetooth_identity=""):
        name = name.strip()
        if not name or len(name) > 80:
            raise ValueError("设备名称需为1～80个字符")
        item = {"id": uuid.uuid4().hex, "name": name, "bluetooth_identity": bluetooth_identity,
                "endpoint": "", "endpoint_description": "", "baud": 2400}
        def append():
            self.items.append(item)
            return item
        return self._mutate(append)

    def bind(self, profile_id, endpoint, identity="", *, baud=2400, description=""):
        def update():
            item = next(p for p in self.items if p["id"] == profile_id)
            item.update(endpoint=endpoint, bluetooth_identity=identity, baud=baud, endpoint_description=description)
        self._mutate(update)
