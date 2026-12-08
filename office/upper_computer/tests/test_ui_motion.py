"""Phase 6 UI & motion truthfulness tests for Office V2.0 (reduce-motion, exception-first halt, high_dry gauge)."""
import os
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication

from protocol.frame import Sample
from ui.main_window import MainWindow


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_office_motion_binding_exception_first_and_reduce_motion(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    w = MainWindow(demo=False, auto_start_demo=False)
    w.resize(1366, 768)
    w.show()
    app.processEvents()

    # Offline at start: ZERO animations active!
    assert not w.device_schematic.is_animating()
    assert not w.alarm_ring.is_animating()
    assert not w.freshness_pill.is_animating()

    # Live with physical pump ON + alarm ringing: schematic, alarm ring & freshness pill animate!
    w.on_snapshot({
        'sample': Sample(
            temp_raw=400, adc_raw=145, mode=1, flags=1, seconds=5, pump_left=320,
            dry_limit=120, wet_limit=80, high_dry=1, alarm_on=1, alarm_phase=1,
            alarm_round=1, phase_left=25, ticks=200,
        ),
        'stale': False, 'received_at': time.time(), 'last_monotonic': time.monotonic(),
        'quality_code': 'live', 'quality_label': '实时', 'quality_live': True,
        'statistics': {'frames': 1}, 'demo': False,
    })
    app.processEvents()
    assert w.device_schematic.is_animating()
    assert w.alarm_ring.is_animating()
    assert w.freshness_pill.is_animating()
    assert w.pump_bar.value() == 320
    assert w.adc_gauge._dry_raw == 120 and w.adc_gauge._wet_raw == 80

    # Reduce-motion ON immediately halts ALL animations!
    w.reduce_motion_btn.setChecked(True)
    app.processEvents()
    assert not w.device_schematic.is_animating()
    assert not w.alarm_ring.is_animating()
    assert not w.freshness_pill.is_animating()

    # Re-enable motion, test reverse high_dry=0 threshold projection, then force exception (wrong_product) -> instant halt!
    w.reduce_motion_btn.setChecked(False)
    w.on_snapshot({
        'sample': Sample(temp_raw=400, adc_raw=90, flags=1, seconds=5, pump_left=150, dry_limit=120, wet_limit=80, high_dry=0, ticks=300),
        'stale': False, 'received_at': time.time(), 'last_monotonic': time.monotonic(),
        'quality_code': 'live', 'quality_label': '实时', 'quality_live': True,
        'statistics': {'frames': 2}, 'demo': False,
    })
    app.processEvents()
    assert w.adc_gauge._dry_raw == 135 and w.adc_gauge._wet_raw == 175
    assert w.device_schematic.is_animating()

    # Exception-first: wrong_product / stale halts schematic & resets gauge immediately!
    w.on_snapshot({
        'sample': None, 'stale': True, 'received_at': None, 'last_monotonic': None,
        'quality_code': 'wrong_product', 'quality_label': '产品不匹配', 'quality_live': False,
        'wrong_product': True, 'statistics': {'frames': 2, 'wrong_product': 1}, 'demo': False,
    })
    app.processEvents()
    assert not w.device_schematic.is_animating()
    assert not w.alarm_ring.is_animating()
    assert not w.freshness_pill.is_animating()
    assert w.adc_gauge._adc is None
    assert w.pump_bar.value() == 0

    w.close()
    app.processEvents()


def test_office_v3_spotlight_carousel_drawers_and_empty_honesty(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    w = MainWindow(demo=False, auto_start_demo=False)
    w.resize(1366, 768)
    w.show()
    app.processEvents()

    # Empty/offline state: zero fabricated values, zero fabricated sparkline points, drawer collapsed
    assert w.mini_sparkline._values == []
    assert not w.drawer_panel.isVisible()
    assert w.peek_bar.isVisible()
    assert not w.spotlight._cycle_timer.isActive()

    # Toggle bottom trend drawer expand/collapse cleanly
    w.set_overview_drawer(True)
    app.processEvents()
    assert w.drawer_panel.isVisible() and not w.peek_bar.isVisible()
    w.set_overview_drawer(False)
    app.processEvents()
    assert not w.drawer_panel.isVisible() and w.peek_bar.isVisible()

    # Click-to-promote any board into Spotlight & verify exactly 3 other preview tiles remain visible
    w.spotlight.select_board(2, manual=True)
    app.processEvents()
    assert w.spotlight._active_board == 2
    assert sum(1 for t in w.spotlight.tiles.values() if t.isVisible()) == 3
    assert not w.spotlight.tiles[2].isVisible()

    # Embedded right Bluetooth keys drawer opens when MainWindow is visible and disarms on close
    w.open_remote_keys()
    app.processEvents()
    assert w.remote_drawer_frame.isVisible()
    assert w.remote_dialog.isVisible() and w.remote_dialog._embedded
    w.remote_dialog.close()
    app.processEvents()
    assert not w.remote_drawer_frame.isVisible()
    assert not w._remote_intent

    # Pinning halts auto-carousel cycling even when live
    w.on_snapshot({
        'sample': Sample(temp_raw=389, adc_raw=113, soil=2, mode=1, flags=0, ticks=100),
        'stale': False, 'received_at': time.time(), 'last_monotonic': time.monotonic(),
        'quality_code': 'live', 'quality_label': '实时', 'quality_live': True,
        'statistics': {'frames': 1}, 'demo': False,
    })
    app.processEvents()
    assert w.spotlight._cycle_timer.isActive()
    w.spotlight.pin_btn.setChecked(True)
    app.processEvents()
    assert not w.spotlight._cycle_timer.isActive()

    w.close()
    app.processEvents()
