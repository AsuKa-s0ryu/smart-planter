from pathlib import Path
import os
import sys


def application_dir() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    path = Path(os.environ.get('OFFICE_DATA_DIR', str(application_dir() / 'data')))
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path(demo: bool) -> Path:
    return data_dir() / ('office_demo.sqlite3' if demo else 'office_device.sqlite3')
