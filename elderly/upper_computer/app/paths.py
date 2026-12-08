"""Writable data paths and resilient local device profiles for CareBloom (E-10, E-11, C-04)."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import uuid

from PySide6.QtCore import QLockFile, QStandardPaths


def data_root(explicit=None):
    configured = str(explicit if explicit is not None else (os.environ.get("CAREBLOOM_DATA_DIR") or "")).strip()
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


def log_dir(root) -> Path:
    path = Path(root) / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path(root, profile_id, *, demo=False):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", profile_id):
        raise ValueError("无效设备档案ID")
    return Path(root) / "profiles" / profile_id / ("elderly_demo.sqlite3" if demo else "elderly_device.sqlite3")


class Profiles:
    def __init__(self, root):
        self.path = Path(root) / "device_profiles.json"
        self.items = []
        self.recovery_notice = None
        self.refresh()

    def active_items(self):
        return [item for item in self.items if not item.get("archived", False)]

    def get(self, profile_id):
        for item in self.items:
            if item["id"] == profile_id:
                return item
        raise KeyError(f"未找到设备档案：{profile_id}")

    def refresh(self):
        if not self.path.exists():
            self.items = []
            return
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(value, dict) or value.get("product") != 2 or value.get("schema") != 1:
                raise ValueError("设备档案格式或产品不匹配")
            raw_items = value.get("profiles")
            if not isinstance(raw_items, list):
                raise ValueError("设备档案列表损坏")
            validated = []
            for item in raw_items:
                if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not isinstance(item.get("name"), str):
                    raise ValueError("设备档案条目损坏")
                database_path(self.path.parent, item["id"])
                item.setdefault("bluetooth_identity", "")
                item.setdefault("endpoint", "")
                item.setdefault("endpoint_description", "")
                item.setdefault("baud", 2400)
                item.setdefault("archived", False)
                validated.append(item)
            self.items = validated
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            # E-10: Never auto-delete corrupted profile JSON; back up safely and recover cleanly!
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            backup = self.path.parent / f"device_profiles.corrupt_{stamp}.json"
            try:
                shutil.copy2(self.path, backup)
                self.recovery_notice = f"设备档案文件已损坏（{exc}），原文件已备份至 {backup.name}，未删除任何历史库。"
            except OSError:
                self.recovery_notice = f"设备档案文件读取异常（{exc}），已使用空档案列表启动。"
            self.items = []

    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(f".{os.getpid()}.writing")
        payload = json.dumps({"product": 2, "schema": 1, "profiles": self.items}, ensure_ascii=False, indent=2).encode("utf-8")
        try:
            with temporary.open("wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except Exception:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass
            raise

    def _mutate(self, change):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(self.path) + ".lock")
        lock.setStaleLockTime(5000)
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
        item = {
            "id": uuid.uuid4().hex, "name": name, "bluetooth_identity": bluetooth_identity.strip(),
            "endpoint": "", "endpoint_description": "", "baud": 2400, "archived": False,
        }

        def append():
            self.items.append(item)
            return dict(item)

        return self._mutate(append)

    def rename(self, profile_id, new_name):
        clean = new_name.strip()
        if not clean or len(clean) > 80:
            raise ValueError("设备名称需为1～80个字符")

        def update():
            item = next((p for p in self.items if p["id"] == profile_id), None)
            if item is None:
                raise ValueError("未找到指定设备档案")
            item["name"] = clean
            return dict(item)

        return self._mutate(update)

    def archive(self, profile_id, archived=True):
        def update():
            item = next((p for p in self.items if p["id"] == profile_id), None)
            if item is None:
                raise ValueError("未找到指定设备档案")
            if archived and len([p for p in self.items if not p.get("archived") and p["id"] != profile_id]) == 0:
                raise ValueError("至少保留一个未归档的设备档案")
            item["archived"] = bool(archived)
            return dict(item)

        return self._mutate(update)

    def bind(self, profile_id, endpoint, identity="", *, baud=2400, description=""):
        def update():
            item = next((p for p in self.items if p["id"] == profile_id), None)
            if item is None:
                raise ValueError("未找到指定设备档案，可能已被其他窗口更改")
            item.update(
                endpoint=endpoint.strip(),
                bluetooth_identity=identity.strip(),
                baud=int(baud),
                endpoint_description=description,
            )

        self._mutate(update)
