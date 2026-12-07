"""Exercise native Qt windows, then capture the two requested desktop sizes."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path
import os
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.environ['OFFICE_DATA_DIR'] = str(output / 'demo_data')
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFontDatabase, QFont
    from database.store import Store
    from app.paths import database_path
    from services.monitor import Monitor
    from protocol.frame import Packet, Sample, DEMO_FLAG
    from tools.simulator import demo_sample
    from ui.main_window import MainWindow

    store = Store(database_path(True), 'demo')
    monitor = Monitor(store)
    now = time.time()
    for i in range(1800):
        monitor.ingest(Packet(demo_sample(i, now - 1800 + i)), now - 1800 + i, float(i))
    store.close()
    app = QApplication([])
    if os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
        for font in ['msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf', 'segoeuib.ttf']:
            path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / font
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
    app.setFont(QFont('Microsoft YaHei UI', 9))
    window = MainWindow(demo=True)
    window.show()
    failures = []
    captures = []
    steps = []
    for width, height in [(1366, 768), (1920, 1080)]:
        for page in range(5):
            steps.append((width, height, page))

    def capture_next():
        if not steps:
            window.receiver.stop() if window.receiver else None
            QTimer.singleShot(500, capture_stale)
            return
        width, height, page = steps.pop(0)
        window.resize(width, height)
        window.navigate(page)

        def save():
            actual = (window.width(), window.height())
            if actual != (width, height):
                failures.append(f'Window expanded: requested {width}x{height}, got {actual}')
            name = f'{width}x{height}_page_{page}.png'
            assert window.grab().save(str(output / name))
            captures.append(name)
            if page == 0:
                assert window.latest and not window.latest['stale'], 'demo did not deliver live frame'
                assert window.metrics[2].value.text() == 'AUTO'
            QTimer.singleShot(50, capture_next)

        QTimer.singleShot(550, save)

    def capture_stale():
        window.navigate(0)
        window.resize(1366, 768)
        if window.latest:
            window.latest['stale'] = True
        window.render_snapshot()
        assert all(m.value.text() == '—' for m in window.metrics)
        assert window.grab().save(str(output / '1366x768_stale.png'))
        captures.append('1366x768_stale.png')
        window.navigate(1)
        window.source.setCurrentIndex(0)
        QTimer.singleShot(600, capture_source_switch)

    def capture_source_switch():
        assert not window.history_chart.rows
        assert window.grab().save(str(output / '1366x768_real_trends_empty.png'))
        captures.append('1366x768_real_trends_empty.png')
        window.navigate(2)
        QTimer.singleShot(600, capture_real_water)

    def capture_real_water():
        assert window.water_table.rowCount() == 0
        assert window.grab().save(str(output / '1366x768_real_watering_empty.png'))
        captures.append('1366x768_real_watering_empty.png')
        window.source.setCurrentIndex(1)
        window.navigate(1)
        QTimer.singleShot(600, capture_demo_return)

    def capture_demo_return():
        assert window.history_chart.rows and all(r['source'] == 'demo' for r in window.history_chart.rows)
        assert window.grab().save(str(output / '1366x768_demo_trends_restored.png'))
        captures.append('1366x768_demo_trends_restored.png')
        window.on_failure('演示测试：本地数据库不可写')
        window.on_state('stopped', '监测已停止')
        window.render_snapshot()
        assert '数据库不可写' in window.banner.text()
        window.navigate(4)
        QTimer.singleShot(100, capture_failure)

    def capture_failure():
        assert window.grab().save(str(output / '1366x768_failure_persistent.png'))
        captures.append('1366x768_failure_persistent.png')
        (output / 'gui_check.txt').write_text('\n'.join(captures + failures) + '\n', encoding='utf-8')
        window.close()
        QTimer.singleShot(500, app.quit)

    QTimer.singleShot(2000, capture_next)
    def abort():
        if steps:
            failures.append('GUI check timed out')
        window.close()
        QTimer.singleShot(500, app.quit)
    QTimer.singleShot(45000, abort)
    exit_code = app.exec()
    print('GUI captures:', len(captures), 'failures:', failures, flush=True)
    return 1 if failures else exit_code


if __name__ == '__main__':
    raise SystemExit(main())
