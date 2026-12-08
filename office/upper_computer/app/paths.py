"""Writable data paths, safe legacy migration, and manual device profiles (O-08, O-11, C-04)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import uuid

from PySide6.QtCore import QLockFile, QStandardPaths

PROFILE_FILE = 'office_profiles.json'
LEGACY_DEVICE_DB = 'office_device.sqlite3'
DEMO_DB = 'office_demo.sqlite3'
DEFAULT_PROFILE_ID = 'default-office'


def application_dir() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent


def _is_dir_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f'.write_probe_{os.getpid()}_{uuid.uuid4().hex[:6]}'
        probe.write_bytes(b'ok')
        probe.unlink()
        return True
    except OSError:
        return False


def _fallback_user_data_dir() -> Path:
    loc = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    if loc:
        return Path(loc)
    local = os.environ.get('LOCALAPPDATA')
    if local:
        return Path(local) / 'SmartPlanterOffice'
    return Path.home() / '.smart_planter_office'


def resolve_data_dir() -> tuple[Path, str | None]:
    """Resolve a writable data directory without silently masking an unwritable existing DB.

    Returns (path, notice_message). Raises PermissionError with Chinese guidance if no
    safe writable directory can be used.
    """
    env_raw = os.environ.get('OFFICE_DATA_DIR', '').strip()
    if env_raw:
        explicit = Path(env_raw)
        if not _is_dir_writable(explicit):
            raise PermissionError(
                f'指定的数据目录不可写：{explicit}。请检查文件夹权限或通过 --data-dir 指定其他可写目录。'
            )
        return explicit, None

    portable = application_dir() / 'data'
    existing_legacy = (portable / LEGACY_DEVICE_DB).exists() or (portable / PROFILE_FILE).exists()
    if _is_dir_writable(portable):
        return portable, None

    if existing_legacy:
        # O-11 strict rule: NEVER silently open a fresh empty DB when existing history dir is unwritable!
        raise PermissionError(
            f'原数据目录存在历史数据但当前不可写：{portable}。为避免掩盖已有记录，程序未自动创建空数据库；'
            '请恢复目录写权限，或将原 data 文件夹完整复制到可写目录后通过 --data-dir 启动。'
        )

    fallback = _fallback_user_data_dir()
    if _is_dir_writable(fallback):
        return fallback, f'程序目录不可写，已自动切换至用户本地数据目录：{fallback}'

    raise PermissionError(
        f'程序目录（{portable}）与用户数据目录（{fallback}）均不可写，无法启动本地存储。'
    )


def data_dir() -> Path:
    path, _ = resolve_data_dir()
    return path


def log_dir(root: Path | None = None) -> Path:
    base = Path(root) if root is not None else data_dir()
    path = base / 'logs'
    path.mkdir(parents=True, exist_ok=True)
    return path


def exports_dir(root: Path | None = None) -> Path:
    """Default suggested directory for CSV exports — always under writable data_dir, never EXE dir."""
    base = Path(root) if root is not None else data_dir()
    return base / 'exports'


def database_path(demo: bool, profile_id: str | None = None, root: Path | None = None) -> Path:
    base = Path(root) if root is not None else data_dir()
    if demo:
        return base / DEMO_DB
    if profile_id:
        safe = ''.join(ch for ch in profile_id if ch.isalnum() or ch in ('-', '_')) or DEFAULT_PROFILE_ID
        return base / 'profiles' / safe / LEGACY_DEVICE_DB
    return base / LEGACY_DEVICE_DB


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f'.{os.getpid()}.tmp')
    data = json.dumps(payload, ensure_ascii=False, indent=2).encode('utf-8')
    try:
        with tmp.open('wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


class DeviceProfiles:
    """Manual user-confirmed device profiles for Office (COM/UUID are NOT hardware unique IDs)."""

    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else data_dir()
        self.file = self.root / PROFILE_FILE
        self.lock_file = self.root / (PROFILE_FILE + '.lock')
        self.recovery_notice: str | None = None
        self.migration_notice: str | None = None
        self.data: dict = {'version': 1, 'active_id': None, 'profiles': []}
        self.refresh()

    def _default_state(self) -> dict:
        return {
            'version': 1,
            'active_id': DEFAULT_PROFILE_ID,
            'profiles': [{
                'id': DEFAULT_PROFILE_ID,
                'name': '默认办公花盆（人工绑定档案）',
                'endpoint': '',
                'baud': 2400,
                'bluetooth_hint': '',
                'confirmed': False,
                'archived': False,
                'legacy_migrated': False,
                'created_utc': _utc_now(),
                'updated_utc': _utc_now(),
            }],
        }

    def refresh(self) -> None:
        if not self.file.exists():
            self.data = self._default_state()
            return
        try:
            loaded = json.loads(self.file.read_text(encoding='utf-8'))
            if not isinstance(loaded, dict) or not isinstance(loaded.get('profiles'), list):
                raise ValueError('invalid profiles structure')
            valid = []
            for item in loaded['profiles']:
                if isinstance(item, dict) and isinstance(item.get('id'), str) and isinstance(item.get('name'), str):
                    item.setdefault('endpoint', '')
                    item.setdefault('baud', 2400)
                    item.setdefault('bluetooth_hint', '')
                    item.setdefault('confirmed', False)
                    item.setdefault('archived', False)
                    item.setdefault('legacy_migrated', False)
                    item.setdefault('created_utc', _utc_now())
                    item.setdefault('updated_utc', _utc_now())
                    valid.append(item)
            if not valid:
                self.data = self._default_state()
                return
            loaded['profiles'] = valid
            if not any(p['id'] == loaded.get('active_id') and not p['archived'] for p in valid):
                active_candidates = [p['id'] for p in valid if not p['archived']]
                loaded['active_id'] = active_candidates[0] if active_candidates else valid[0]['id']
            self.data = loaded
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            stamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
            backup = self.root / f'office_profiles.corrupt_{stamp}.json'
            try:
                shutil.copy2(self.file, backup)
                self.recovery_notice = f'设备档案文件损坏（{exc}），已备份原文件至 {backup.name} 并恢复默认档案列表。'
            except OSError:
                self.recovery_notice = f'设备档案文件损坏（{exc}），已恢复内存默认档案列表。'
            self.data = self._default_state()

    def _mutate(self, fn):
        self.root.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(self.lock_file))
        lock.setStaleLockTime(5000)
        if not lock.tryLock(3000):
            raise RuntimeError('设备档案正在被另一窗口修改，请稍后重试')
        try:
            self.refresh()
            result = fn()
            _atomic_write_json(self.file, self.data)
            return result
        finally:
            lock.unlock()

    def list_profiles(self, include_archived: bool = False) -> list[dict]:
        return [dict(p) for p in self.data['profiles'] if include_archived or not p.get('archived')]

    def get(self, profile_id: str | None = None) -> dict:
        target = profile_id or self.data.get('active_id')
        for p in self.data['profiles']:
            if p['id'] == target:
                return dict(p)
        return dict(self.data['profiles'][0])

    def active_id(self) -> str:
        return self.get()['id']

    def set_active(self, profile_id: str) -> dict:
        def _op():
            for p in self.data['profiles']:
                if p['id'] == profile_id:
                    self.data['active_id'] = profile_id
                    return dict(p)
            raise KeyError(f'未找到设备档案：{profile_id}')
        return self._mutate(_op)

    def create(self, name: str, endpoint: str = '', baud: int = 2400, bluetooth_hint: str = '') -> dict:
        clean = name.strip()
        if not clean:
            raise ValueError('设备名称不能为空')

        def _op():
            now = _utc_now()
            profile = {
                'id': 'office-' + uuid.uuid4().hex[:8],
                'name': clean,
                'endpoint': endpoint.strip(),
                'baud': int(baud),
                'bluetooth_hint': bluetooth_hint.strip(),
                'confirmed': False,
                'archived': False,
                'legacy_migrated': False,
                'created_utc': now,
                'updated_utc': now,
            }
            self.data['profiles'].append(profile)
            self.data['active_id'] = profile['id']
            return dict(profile)

        return self._mutate(_op)

    def rename(self, profile_id: str, new_name: str) -> dict:
        clean = new_name.strip()
        if not clean:
            raise ValueError('设备名称不能为空')

        def _op():
            for p in self.data['profiles']:
                if p['id'] == profile_id:
                    p['name'] = clean
                    p['updated_utc'] = _utc_now()
                    return dict(p)
            raise KeyError(f'未找到设备档案：{profile_id}')

        return self._mutate(_op)

    def bind(self, profile_id: str, endpoint: str, baud: int, bluetooth_hint: str = '', confirmed: bool = True) -> dict:
        def _op():
            for p in self.data['profiles']:
                if p['id'] == profile_id:
                    p['endpoint'] = endpoint.strip()
                    p['baud'] = int(baud)
                    p['bluetooth_hint'] = bluetooth_hint.strip()
                    p['confirmed'] = bool(confirmed)
                    p['updated_utc'] = _utc_now()
                    self.data['active_id'] = profile_id
                    return dict(p)
            raise KeyError(f'未找到设备档案：{profile_id}')

        return self._mutate(_op)

    def archive(self, profile_id: str, archived: bool = True) -> dict:
        def _op():
            active_non_archived = [p for p in self.data['profiles'] if not p.get('archived') and p['id'] != profile_id]
            if archived and not active_non_archived:
                raise ValueError('至少保留一个未归档的设备档案')
            for p in self.data['profiles']:
                if p['id'] == profile_id:
                    p['archived'] = bool(archived)
                    p['updated_utc'] = _utc_now()
                    if archived and self.data.get('active_id') == profile_id:
                        self.data['active_id'] = active_non_archived[0]['id']
                    return dict(p)
            raise KeyError(f'未找到设备档案：{profile_id}')

        return self._mutate(_op)

    def db_path(self, profile_id: str | None = None, demo: bool = False) -> Path:
        if demo:
            return database_path(True, root=self.root)
        pid = self.get(profile_id)['id']
        return database_path(False, profile_id=pid, root=self.root)

    def has_legacy_unmigrated_db(self) -> bool:
        legacy = self.root / LEGACY_DEVICE_DB
        if not legacy.is_file():
            return False
        return not any(p.get('legacy_migrated') for p in self.data['profiles'])

    def migrate_legacy_db(self, target_profile_id: str) -> tuple[Path, Path]:
        """Safely migrate legacy single office_device.sqlite3 to a user-confirmed profile.

        Preserves the original legacy file untouched AND creates a timestamped backup copy
        before copying into the target profile directory (never overwrites existing target DB).
        """
        legacy = self.root / LEGACY_DEVICE_DB
        if not legacy.is_file():
            raise FileNotFoundError(f'未找到旧版数据库：{legacy}')
        dest = self.db_path(target_profile_id, demo=False)
        if dest.exists():
            raise FileExistsError(f'目标档案数据库已存在，拒绝覆盖：{dest}')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
        backup_dir = self.root / 'backups'
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup = backup_dir / f'legacy_office_device_{stamp}.sqlite3'
        shutil.copy2(legacy, backup)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix('.migrating.tmp')
        try:
            shutil.copy2(legacy, tmp)
            os.replace(tmp, dest)
        except Exception:
            if tmp.exists():
                tmp.unlink()
            raise

        def _mark():
            for p in self.data['profiles']:
                if p['id'] == target_profile_id:
                    p['legacy_migrated'] = True
                    p['updated_utc'] = _utc_now()
                    return dict(p)
            raise KeyError(target_profile_id)

        self._mutate(_mark)
        self.migration_notice = f'旧版历史库已安全备份至 {backup.name} 并复制到所选档案；原文件保持不变。'
        return dest, backup
