"""Capture real Qt remote controls with explicitly simulated menu context, no serial IO."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--child', action='store_true')
    p.add_argument('--width', type=int, default=1366)
    p.add_argument('--height', type=int, default=768)
    p.add_argument('--scale', type=float, default=1)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    if not a.child:
        for w,h,s in ((1366,768,1),(1920,1080,1),(1366,768,1.5),(1366,768,2)):
            subprocess.run([sys.executable, __file__, '--child','--output',str(a.output),
                            '--width',str(w),'--height',str(h),'--scale',str(s)], check=True,
                           env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_SCALE_FACTOR=str(s)))
        return
    sys.path.insert(0,str(ROOT))
    from PySide6.QtWidgets import QApplication
    from app.main import configure_fonts
    from protocol.control import Context
    from ui.main_window import MainWindow
    app = QApplication([])
    configure_fonts(app)
    w = MainWindow(a.output/f'data_{a.width}_{a.scale}', demo=True, auto_start=False)
    w.watchdog.stop()
    w.resize(round(a.width/a.scale), round(a.height/a.scale))
    w.show()
    w.navigate(1)
    results = []
    for name,ctx in (('home',Context(0)),('menu',Context(16)),('edit',Context(104,3)),('offline',None)):
        w.remote_panel.set_state(dict(enabled=ctx is not None,supported=ctx is not None,ready=ctx is not None,
                                      can_enable=ctx is not None,context=ctx.as_dict() if ctx else None,
                                      message='界面验证：模拟设备按键回执 · 未连接实物' if ctx else '未连接设备，蓝牙按键不可用'))
        app.processEvents()
        w.scroll.verticalScrollBar().setValue(0)
        app.processEvents()
        path=a.output/f'remote_{name}_{a.width}_{int(a.scale*100)}pct.png'
        assert w.grab().save(str(path))
        assert w.scroll.horizontalScrollBar().maximum() == 0
        # Full button text must fit; controls remain reachable through vertical scroll.
        for b in w.remote_panel.keys.values():
            assert b.width() >= b.fontMetrics().horizontalAdvance(b.text())+16, (name,b.text(),b.width())
        results.append(dict(file=path.name,logical_size=[w.width(),w.height()],dpr=w.devicePixelRatioF(),
                            scroll_max=w.scroll.verticalScrollBar().maximum(),source='simulated context in actual Qt UI'))
    w.close()
    for _ in range(20): app.processEvents()
    (a.output/f'gui_{a.width}_{int(a.scale*100)}pct.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'PASS actual Qt remote controls at {a.width}x{a.height}, {a.scale*100:g}% DPI')


if __name__ == '__main__':
    main()
