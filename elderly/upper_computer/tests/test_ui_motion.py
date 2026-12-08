"""Phase 6 UI & gentle motion truthfulness tests for Elderly CareBloom V2.0."""
import time

import pytest
from PySide6.QtWidgets import QApplication

from app.main import configure_fonts
from protocol.frame import Parameters, Status
from services.continuity import Quality
from services.monitor import View
from ui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    configure_fonts(app)
    return app


def test_elderly_botanical_scene_motion_exception_halt_and_tactile_widgets(qapp, tmp_path):
    w = MainWindow(tmp_path, auto_start=False)
    w.resize(1366, 768)
    w.show()
    qapp.processEvents()

    # Offline at start: 0 timers animating!
    assert not w.home.plant_scene.is_animating()
    assert w.nav_buttons[0].text().startswith("● ")

    # Live watering: botanical scene animates gently with pump droplets!
    v_water = View(
        Status(outputs=3, source=2, pump_left=350, pulse_seconds=5, attempts=1),
        Parameters(), None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_water)
    qapp.processEvents()
    assert w.home.plant_scene.is_animating()
    assert w.home.plant_scene._pump is True

    # Reduce-motion / static display toggle stops animation immediately!
    w.motion_button.setChecked(True)
    qapp.processEvents()
    assert w.motion_button.text() == "静止显示"
    assert not w.home.plant_scene.is_animating()
    w.motion_button.setChecked(False)
    qapp.processEvents()
    assert w.home.plant_scene.is_animating()

    # Exception-first: Low-temp protection pauses care flow & halts gentle animation!
    v_cold = View(
        Status(temp_mode=1, temp_raw=160, cooldown=90, attempts=2),
        Parameters(), None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_cold)
    qapp.processEvents()
    assert not w.home.plant_scene.is_animating()
    assert not w.care_page.paused_banner.isHidden()
    assert all(step.property("current") is False for step in w.care_page.steps)

    # 3/3 cooldown vs retry_lock distinction in RetryRoundGauge!
    v_cool3 = View(
        Status(cooldown=120, attempts=3, health=7),
        Parameters(), None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_cool3)
    assert "尚未触发次数限制" in w.care_page.retry_gauge.summary.text()

    v_lock = View(
        Status(cooldown=0, attempts=3, health=7 | 64),
        Parameters(), None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_lock)
    assert "S2" in w.care_page.retry_gauge.summary.text()

    # Interactive S1-S4 Help guide switches all 4 buttons cleanly!
    for idx, code in enumerate(("S1", "S2", "S3", "S4")):
        w.help_page.key_guide.select_key(idx)
        assert code in w.help_page.key_guide.detail_title.text()

    w.close()
    qapp.processEvents()
