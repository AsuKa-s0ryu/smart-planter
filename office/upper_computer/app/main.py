"""Office application entry point with safe writable data-dir error handling and rotating logging (O-11, C-06)."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description='Office 智能花盆 Windows 本地监测与实体按键')
    parser.add_argument('--demo', action='store_true', help='启动独立演示模式')
    parser.add_argument('--data-dir', help='本地SQLite目录，真实/演示数据库始终分开')
    parser.add_argument('--self-check', help='用独立演示数据执行启动自检，写入指定JSON报告后退出')
    args = parser.parse_args()
    if args.data_dir:
        os.environ['OFFICE_DATA_DIR'] = args.data_dir
    if args.self_check:
        check_path = Path(args.self_check).resolve()
        check_path.parent.mkdir(parents=True, exist_ok=True)
        os.environ['OFFICE_DATA_DIR'] = str(check_path.parent / 'self_check_data')
        args.demo = True

    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtGui import QFont, QFontDatabase
    import pyqtgraph as pg
    from app.paths import resolve_data_dir, log_dir
    from app.logging_setup import setup_logging, install_excepthook

    app = QApplication(sys.argv[:1])
    app.setApplicationName('Office Planter Monitor')
    app.setOrganizationName('Smart Planter Office')
    windir = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    for fname in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf', 'segoeuib.ttf'):
        fpath = windir / fname
        if fpath.exists():
            QFontDatabase.addApplicationFont(str(fpath))
    app.setFont(QFont('Microsoft YaHei UI', 9))
    pg.setConfigOptions(antialias=True, background='#fffef9', foreground='#5e7165')

    try:
        root, _ = resolve_data_dir()
        logger = setup_logging(log_dir(root))
        install_excepthook(logger)
    except Exception as exc:
        if not args.self_check:
            QMessageBox.critical(None, '数据目录不可用', str(exc))
        else:
            print(f'STARTUP ERROR: {exc}', file=sys.stderr)
        return 2

    from ui.main_window import MainWindow
    try:
        window = MainWindow(args.demo)
    except Exception as exc:
        logger.exception('Failed to initialize MainWindow: %s', exc)
        if not args.self_check:
            QMessageBox.critical(None, '启动失败', f'初始化主窗口失败：{exc}')
        return 2

    window.show()
    if args.self_check:
        from PySide6.QtCore import QTimer

        def check():
            state = window.latest or {}
            passed = bool(
                state.get('sample') and state.get('demo') and not state.get('stale') and window.pages.count() == 5
            )
            report = {
                'passed': passed,
                'pages': window.pages.count(),
                'source': 'demo',
                'statistics': state.get('statistics', {}),
                'frozen': bool(getattr(sys, 'frozen', False)),
                'remote_panel_available': hasattr(window, 'remote_button'),
                'remote_default_enabled': bool(window._remote_intent),
                'app_version': '2.1.0',
            }
            window.grab().save(str(check_path.with_suffix('.png')))
            check_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            window.close()

        QTimer.singleShot(4500, check)

    code = app.exec()
    if args.self_check:
        return 0 if check_path.exists() and json.loads(check_path.read_text(encoding='utf-8'))['passed'] else 1
    return code
