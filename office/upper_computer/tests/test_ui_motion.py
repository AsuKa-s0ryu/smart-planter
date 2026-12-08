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
