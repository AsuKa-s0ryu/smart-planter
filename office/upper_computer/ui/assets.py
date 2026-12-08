"""HiDPI cached PNG asset loader for Office V3.0 (works from source and PyInstaller frozen builds)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap


def assets_dir() -> Path:
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        candidate = Path(sys._MEIPASS) / 'ui' / 'assets'
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parent / 'assets'


@lru_cache(maxsize=64)
def raw_pixmap(name: str) -> QPixmap:
    path = assets_dir() / f'{name}.png'
    if not path.is_file():
        return QPixmap()
    return QPixmap(str(path))


@lru_cache(maxsize=192)
def asset_pixmap(name: str, size: int, dpr: int = 2) -> QPixmap:
    src = raw_pixmap(name)
    if src.isNull():
        return QPixmap()
    px = src.scaled(
        size * dpr,
        size * dpr,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    px.setDevicePixelRatio(float(dpr))
    return px


@lru_cache(maxsize=128)
def asset_icon(name: str, size: int = 24) -> QIcon:
    px = asset_pixmap(name, size, dpr=2)
    return QIcon(px) if not px.isNull() else QIcon()
