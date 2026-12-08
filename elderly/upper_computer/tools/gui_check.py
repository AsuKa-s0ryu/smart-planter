"""Render the real Qt interface with explicitly labelled, checked DEMO fixtures."""
import argparse
from dataclasses import replace
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def child(args):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from app.main import configure_fonts
    from app.paths import database_path
    from database.store import Store
    from protocol.frame import Parameters, Progress, Status, StreamParser
    from services.continuity import Quality
    from services.monitor import Monitor, View
    from tools.simulator import Simulator
    from ui.main_window import MainWindow

    app = QApplication([])
    configure_fonts(app)
    app.setApplicationName("CareBloomVisualValidation")
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    results = []
    code_files = sorted(p for folder in ("app", "ui", "charts", "protocol", "services", "database", "communication") for p in (ROOT / folder).glob("*.py"))
    code_hashes = {str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in code_files}
    code_digest = hashlib.sha256(json.dumps(code_hashes, sort_keys=True).encode()).hexdigest()
    modes = ["normal", "auto", "cooldown", "low", "high", "limit", "temp_fault", "offline", "care", "reminders", "help", "trend"]
    if args.dpi_only:
        modes = ["normal", "help", "trend"]
    for mode in modes:
        scene = "normal" if mode in ("care", "help", "trend") else "low" if mode == "reminders" else mode
        folder = output / "capture_data" / f"{args.width}_{args.height}_{args.scale}_{mode}_{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        path = database_path(folder, "demo", demo=True)
        store = Store(path, "demo", demo=True)
        monitor, parser, simulator = Monitor(store), StreamParser(demo=True), Simulator(scene)
        today = time.time() - 80
        for i in range(20):
            for packet in parser.feed(simulator.next_batch()):
                monitor.ingest(packet, mono=float(i), utc=today + i, batch_id=str(i))
        store.flush()
        store.close()
        window = MainWindow(folder, demo=True, auto_start=False)
        logical_w, logical_h = round(args.width / args.scale), round(args.height / args.scale)
        window.resize(logical_w, logical_h)
        window.show()
        # Use the first checked scene snapshot to represent its named state.
        packets = StreamParser(demo=True).feed(Simulator(scene).next_batch())
        sample = next((p.record for p in packets if isinstance(p.record, Status)), None)
        parameters = next((p.record for p in packets if isinstance(p.record, Parameters)), None)
        progress = next((p.record for p in packets if isinstance(p.record, Progress)), None)
        window.scene_combo.blockSignals(True)
        window.scene_combo.setCurrentIndex(max(0, window.scene_combo.findData(scene)))
        window.scene_combo.blockSignals(False)
        quality = Quality("live", "演示场景状态", True) if sample else Quality("offline", "演示：蓝牙断开，当前未知")
        view = View(sample, parameters, progress, quality, time.monotonic(), time.time(), "visual-demo")
        window.show_snapshot(view)
        window.statistics = {"received": 60, "crc_errors": 0}
        window._request_history()
        deadline = time.monotonic() + 5
        while window.jobs and time.monotonic() < deadline:
            QTest.qWait(20)
        if mode in ("care", "trend"):
            window.navigate(1)
            if mode == "trend":
                window.care_page.toggle.setChecked(True)
                window.care_page.chart.ensurePolished()
        elif mode == "reminders":
            window.navigate(2)
        elif mode == "help":
            window.navigate(3)
        QTest.qWait(100)
        if mode == "trend":
            window.scroll.ensureWidgetVisible(window.care_page.chart)
            QTest.qWait(50)
        image = window.grab()
        name = f"{mode}_{args.width}x{args.height}_{int(args.scale * 100)}pct.png"
        image.save(str(output / name))
        text_labels = [w for w in window.findChildren(__import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel) if w.isVisible()]
        narrow = [{"text": w.text()[:80], "width": w.width()} for w in text_labels if w.width() < 24 and len(w.text()) > 1]
        results.append({"file": name, "mode": mode, "source": "DEMO checked-controller fixtures injected into actual Qt widgets",
                        "platform": app.platformName(), "scale_requested": args.scale,
                        "app_code_sha256": code_digest,
                        "window_dpr": window.devicePixelRatioF(), "logical_size": [window.width(), window.height()],
                        "image_size": [image.width(), image.height()], "scroll_max": window.scroll.verticalScrollBar().maximum(),
                        "narrow_labels": narrow, "live_title": window.home.title.text()})
        window.close()
        deadline = time.monotonic() + 4
        while window.isVisible() and time.monotonic() < deadline:
            QTest.qWait(30)
        window.deleteLater()
        app.processEvents()
    (output / f"capture_{args.width}_{args.height}_{int(args.scale * 100)}.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "SOURCE_HASHES.json").write_text(json.dumps(code_hashes, indent=2), encoding="utf-8")
    print(json.dumps({"captured": len(results), "physical": [args.width, args.height], "scale": args.scale, "platform": app.platformName()}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True)
    p.add_argument("--child", action="store_true")
    p.add_argument("--width", type=int, default=1366)
    p.add_argument("--height", type=int, default=768)
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--dpi-only", action="store_true")
    args = p.parse_args()
    if args.child:
        child(args)
        return
    for width, height, scale in [(1366, 768, 1), (1920, 1080, 1), (1366, 768, 1.25), (1366, 768, 1.5), (1920, 1080, 1.25), (1920, 1080, 1.5)]:
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(scale))
        command = [sys.executable, str(Path(__file__).resolve()), "--child", "--output", args.output,
                   "--width", str(width), "--height", str(height), "--scale", str(scale)]
        if scale != 1:
            command.append("--dpi-only")
        subprocess.run(command, env=env, check=True)


if __name__ == "__main__":
    main()
