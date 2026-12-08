"""Local rotating logging and offline diagnostic bundle export for CareBloom (C-06)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import platform
import sys
import traceback
import zipfile

APP_VERSION = "2.0.0"
PROTOCOL_VERSION = "0x21"
LOGGER_NAME = "smart_planter.elderly"


def setup_logging(log_dir: Path) -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "carebloom.log"
    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            try:
                if Path(handler.baseFilename).resolve() == log_file.resolve():
                    return logger
            except OSError:
                pass
            logger.removeHandler(handler)
            handler.close()
    try:
        handler = RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=4, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        ))
        logger.addHandler(handler)
    except OSError:
        if not logger.handlers:
            logger.addHandler(logging.NullHandler())
    logger.propagate = False
    logger.info("CareBloom logger initialized (version=%s protocol=%s)", APP_VERSION, PROTOCOL_VERSION)
    return logger


def install_excepthook(logger: logging.Logger) -> None:
    previous = sys.excepthook

    def _hook(exc_type, exc_value, exc_tb):
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.error("Unhandled exception:\n%s", text)
        previous(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook


def export_diagnostic_bundle(
    destination: Path,
    log_dir: Path,
    diagnostics_snapshot: dict,
    profiles_summary: list[dict] | None = None,
) -> Path:
    """Export an offline diagnostic ZIP (zero cloud upload, never includes private raw DB)."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".tmp")
    meta = {
        "product": "elderly",
        "app_name": "安心养护｜CareBloom",
        "app_version": APP_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": sys.version,
        "platform": platform.platform(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "diagnostics": diagnostics_snapshot,
        "profiles": profiles_summary or [],
    }
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("diagnostic_summary.json", json.dumps(meta, ensure_ascii=False, indent=2))
            if log_dir.is_dir():
                for item in sorted(log_dir.glob("carebloom.log*")):
                    if item.is_file():
                        zf.write(item, arcname=f"logs/{item.name}")
        tmp.replace(destination)
        return destination
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise
