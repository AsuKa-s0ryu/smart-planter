"""CareBloom desktop entry point with rotating local logs and resilient font/data-dir setup (E-11, C-06)."""
import argparse
import json
import os
from pathlib import Path
import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app.logging_setup import install_excepthook, setup_logging
from app.paths import data_root, log_dir


def configure_fonts(app):
    # Explicit system-font registration using %WINDIR% fixes Chinese offscreen rendering
    # on Windows Qt without hardcoding C:\Windows.
    windir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for filename in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "segoeuib.ttf"):
        path = windir / filename
        if path.exists():
            QFontDatabase.addApplicationFont(str(path))
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(20)
    app.setFont(font)


def main(argv=None):
    parser = argparse.ArgumentParser(description="安心养护｜CareBloom — Elderly Plant Care")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--scenario", default="normal")
    parser.add_argument("--demo-port", default="", help="explicit DEMO virtual serial input instead of built-in scenes")
    parser.add_argument("--data-dir")
    parser.add_argument("--smoke-seconds", type=float, default=0, help="validation: automatically close through normal shutdown")
    parser.add_argument("--validation-log", help="validation-only startup/receipt result JSON")
    parser.add_argument("--validation-screenshot", help="validation-only real Qt window capture PNG")
    args = parser.parse_args(argv)
    app = QApplication(sys.argv[:1])
    app.setOrganizationName("CareBloom")
    app.setApplicationName("CareBloomElderly")
    app.setApplicationDisplayName("安心养护")
    configure_fonts(app)
    try:
        root = data_root(args.data_dir)
    except (OSError, ValueError) as error:
        QMessageBox.warning(None, "数据目录不可写", f"无法使用历史数据目录：{error}\n请选择一个可写目录，旧历史不会被删除。")
        selected = QFileDialog.getExistingDirectory(None, "选择CareBloom数据目录")
        if not selected:
            return 1
        try:
            root = data_root(selected)
        except (OSError, ValueError) as second:
            QMessageBox.critical(None, "无法保存本地历史", str(second))
            return 1
    logger = setup_logging(log_dir(root))
    install_excepthook(logger)
    from ui.main_window import MainWindow
    try:
        window = MainWindow(root, demo=args.demo, scenario=args.scenario, demo_port=args.demo_port)
    except Exception as error:
        logger.exception("CareBloom startup failed")
        QMessageBox.critical(None, "无法启动安心养护", str(error))
        return 1
    window.show()
    if args.smoke_seconds:
        if args.validation_screenshot:
            QTimer.singleShot(max(100, int((args.smoke_seconds - 1) * 1000)), lambda: window.grab().save(args.validation_screenshot))
        QTimer.singleShot(max(100, int(args.smoke_seconds * 1000)), window.close)
    exit_code = app.exec()
    if args.validation_log:
        path = Path(args.validation_log)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "started": True,
            "exit_code": exit_code,
            "frozen": bool(getattr(sys, "frozen", False)),
            "data_dir": str(root),
            "demo": args.demo,
            "statistics": window.statistics,
            "platform": app.platformName(),
            "dpr": window.devicePixelRatioF(),
            "logical_size": [window.width(), window.height()],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    return exit_code
