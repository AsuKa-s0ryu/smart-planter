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


def test_elderly_v3_assets_spotlight_carousel_drawer_and_truthful_sparkline(qapp, tmp_path):
    from charts.series import Series
    from ui.assets import raw_pixmap

    # All 28 V3.0 Morning Tea Courtyard PNG assets must be bundled and load cleanly.
    expected_assets = [
        "plant_calm", "plant_watering", "plant_dry", "plant_cold", "plant_hot",
        "nav_home", "nav_care", "nav_reminders", "nav_help",
        "act_bluetooth", "act_connect", "act_demo", "act_motion", "act_carousel",
        "stat_temp", "stat_soil", "stat_watering", "stat_cold", "stat_hot",
        "stat_absorb", "stat_mute", "stat_inspect", "stat_archive",
        "step_detect", "step_dry_confirm", "step_water", "step_absorb", "step_recheck",
    ]
    for name in expected_assets:
        assert not raw_pixmap(name).isNull(), f"Missing CareBloom V3 asset: {name}.png"

    w = MainWindow(tmp_path, auto_start=False)
    w.resize(1440, 900)
    w.show()
    qapp.processEvents()

    # Honest empty state: sparkline holds zero fabricated values, drawer collapsed by default
    assert w.home.sparkline._values == []
    assert w.remote_panel.isHidden()
    assert w.home._active_board == 0
    assert not w.home._carousel_timer.isActive()

    # Slide-out Bluetooth Remote Drawer toggles smoothly without leaving current page
    w.remote_drawer_btn.setChecked(True)
    qapp.processEvents()
    assert not w.remote_panel.isHidden()
    w.remote_drawer_btn.setChecked(False)
    qapp.processEvents()
    assert w.remote_panel.isHidden()

    # Live normal snapshot unlocks Spotlight 4-board carousel and switches boards cleanly
    v_ok = View(
        Status(temp_raw=int(24.6 * 16), raw=142, soil=2, attempts=1, health=7),
        Parameters(), None, Quality("live", "实时正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_ok)
    qapp.processEvents()
    w.home.set_active_board(2, animate=False)
    assert w.home.board_stack.currentIndex() == 2

    # Exception-first lock: low-temp protection immediately snaps back to Board 0 & stops carousel
    v_low = View(
        Status(temp_mode=1, temp_raw=160, attempts=1, health=7),
        Parameters(), None, Quality("live", "实时正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_low)
    qapp.processEvents()
    assert w.home.board_stack.currentIndex() == 0
    assert not w.home._carousel_timer.isActive()

    # Recorded series populates sparkline truthfully, and clearing wipes it completely
    ser = Series([1000.0, 1060.0, 1120.0], [24.2, 24.5, 24.6], [140.0, 145.0, 148.0],
                 [24.1, 24.4, 24.5], [24.3, 24.6, 24.7], [138.0, 143.0, 146.0], [142.0, 147.0, 150.0],
                 3, 0, False, 60.0, "ok")
    w.home.set_history_preview(ser, parameters=Parameters())
    assert len(w.home.sparkline._values) == 3
    w.home.clear_history_preview()
    assert w.home.sparkline._values == []

    w.close()
    qapp.processEvents()


def test_elderly_v32_layered_glass_motion_and_micro_interactions_respect_reduce_motion(qapp, tmp_path):
    """V3.2 Douyin-inspired polish: spring toggle, swimming dots, tide bar, step border beam & pot-key click."""
    from protocol.control import Context

    w = MainWindow(tmp_path, auto_start=False)
    w.resize(1440, 900)
    w.show()
    qapp.processEvents()

    # 1. Active CarePage step border beam & TideProgressBar shimmer run while live, halt immediately on reduce_motion
    w.navigate(1)
    v_water = View(
        Status(outputs=3, source=2, pump_left=320, pulse_seconds=5, attempts=2, cooldown=240, health=7),
        Parameters(), None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_water)
    w.care_page.retry_gauge.set_round_state(
        online=True, attempts=2, retry_max=3, retry_lock=False, cooldown=240, gap_minutes=10, paused=False
    )
    qapp.processEvents()
    assert w.care_page.steps[2].property("current") is True
    assert w.care_page.steps[2].is_animating()
    assert w.care_page.retry_gauge.cooldown_bar.is_animating()

    w.motion_button.setChecked(True)
    qapp.processEvents()
    assert not w.care_page.steps[2].is_animating()
    assert not w.care_page.retry_gauge.cooldown_bar.is_animating()
    assert not any(c.is_beam_animating() for c in w.home._preview_cards)

    # 2. Spring toggle switch snaps immediately when reduce_motion is enabled
    w.remote_drawer_btn.setChecked(True)
    w.remote_panel.set_state(
        dict(enabled=True, supported=True, ready=True, can_enable=True,
             context=Context(0, 0).as_dict(), message="就绪")
    )
    qapp.processEvents()
    assert w.remote_panel.enable._knob_pos == 1.0

    # 3. Swimming pagination dots signal switches active Spotlight board cleanly
    w.navigate(0)
    w.motion_button.setChecked(False)
    v_ok = View(
        Status(temp_raw=int(24.6 * 16), raw=142, soil=2, attempts=1, health=7),
        Parameters(), None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_ok)
    qapp.processEvents()
    w.home._dots.dot_clicked.emit(3)
    qapp.processEvents()
    assert w.home.board_stack.currentIndex() == 3

    # 4. Clicking pot-belly S1..S4 signal directly syncs HelpPage PhysicalKeyGuideWidget
    w.navigate(3)
    qapp.processEvents()
    w.help_page.key_guide.pot_diagram.key_clicked.emit(2)
    qapp.processEvents()
    assert "S3" in w.help_page.key_guide.detail_title.text()

    w.close()
    qapp.processEvents()


def test_elderly_v4_aurora_sidebar_dotmatrix_timeline_and_assets(qapp, tmp_path):
    """CareBloom V4.0 regression: 10 new V4 PNGs, collapsible FloatingIslandSidebar, DotMatrixTemp, TimelineNodes, Aurora halt."""
    from charts.series import Series
    from ui.assets import raw_pixmap

    v4_assets = [
        "v4_plant_bloom", "v4_nav_home", "v4_nav_care", "v4_nav_reminders", "v4_act_bluetooth",
        "v4_nav_help", "v4_stat_temp", "v4_stat_soil", "v4_act_motion", "v4_act_connect",
    ]
    for name in v4_assets:
        assert not raw_pixmap(name).isNull(), f"Missing CareBloom V4 asset: {name}.png"

    w = MainWindow(tmp_path, auto_start=False)
    w.resize(1440, 900)
    w.show()
    qapp.processEvents()

    # 1. Expanded FloatingIslandSidebar on HomePage hides redundant compact top bar
    assert not w.sidebar.is_collapsed()
    assert w.sidebar.width() == w.sidebar.EXPANDED_W
    assert w._top_bar.isHidden()
    assert w.home.timeline._nodes == []
    assert w.home.dot_temp._curr_text == "—"

    # 2. Collapsing sidebar shrinks cleanly to 74px icon rail & reveals V4-2 compact top header bar
    w.sidebar.set_collapsed(True, animate=False)
    qapp.processEvents()
    assert w.sidebar.is_collapsed()
    assert w.sidebar.width() == w.sidebar.COLLAPSED_W
    assert not w._top_bar.isHidden()

    # Expanding restores full sidebar & hides top bar on HomePage again
    w.sidebar.set_collapsed(False, animate=False)
    qapp.processEvents()
    assert w.sidebar.width() == w.sidebar.EXPANDED_W
    assert w._top_bar.isHidden()

    # 3. Live snapshot updates DotMatrixTempWidget cleanly & real history populates TimelineNodesBar + CarePage trend_preview
    v_ok = View(
        Status(temp_raw=int(24.6 * 16), raw=146, soil=2, attempts=1, health=7),
        Parameters(), None, Quality("live", "实时正常接收", True), time.monotonic(), time.time(), "s",
    )
    w.show_snapshot(v_ok)
    ser = Series(
        [1000.0, 1060.0, 1120.0, 1180.0],
        [24.1, 24.4, 24.6, 24.5],
        [142.0, 146.0, 149.0, 147.0],
        [24.0, 24.3, 24.5, 24.4],
        [24.2, 24.5, 24.7, 24.6],
        [140.0, 144.0, 147.0, 145.0],
        [144.0, 148.0, 151.0, 149.0],
        4, 0, False, 60.0, "ok",
    )
    w.home.set_history_preview(ser, parameters=Parameters())
    w.care_page.set_history_preview(ser, parameters=Parameters())
    qapp.processEvents()
    assert w.home.dot_temp._curr_text == "24.6°C"
    assert len(w.home.timeline._nodes) >= 2
    assert w.care_page.trend_preview._series is not None
    assert len(w.care_page.trend_preview._series.x) == 4

    # 4. Reduce motion halts Aurora mesh shell, DotMatrix stagger & Sidebar live pulse immediately
    w.motion_button.setChecked(True)
    qapp.processEvents()
    from PySide6.QtCore import QAbstractAnimation
    assert not w._shell.is_animating()
    assert w.home.dot_temp._diff_anim.state() != QAbstractAnimation.State.Running
    assert not w.sidebar.connect_button._timer.isActive()

    # 5. Clearing source wipes timeline & CarePage trend preview completely
    w._clear_source()
    qapp.processEvents()
    assert w.home.timeline._nodes == []
    assert w.care_page.trend_preview._series is None

    w.close()
    qapp.processEvents()
