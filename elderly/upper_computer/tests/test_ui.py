from dataclasses import replace
import time

import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from app.main import configure_fonts
from protocol.frame import Status
from services.continuity import Quality
from services.monitor import View
from ui.main_window import MainWindow
from database.store import Page
from app.paths import Profiles
from ui.connection import ConnectionDialog
from PySide6.QtGui import QPalette
from charts.widget import TrendCharts
from charts.series import Series
from protocol.frame import Parameters


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    configure_fonts(app)
    return app


def test_home_unknown_expiry_and_four_page_navigation(qapp, tmp_path):
    window = MainWindow(tmp_path, auto_start=False)
    window.resize(1366, 768)
    window.show()
    qapp.processEvents()
    assert window.home.height() <= window.home.heightForWidth(window.home.width()) + 2
    assert "未知" in window.home.title.text()
    view = View(Status(), None, None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s")
    window.show_snapshot(view)
    assert "正常" in window.home.title.text()
    window.show_snapshot(replace(view, received_mono=time.monotonic() - 4))
    assert "未知" in window.home.title.text()
    assert window.home.temperature.text() == "—"
    for i, button in enumerate(window.nav_buttons):
        button.click()
        qapp.processEvents()
        assert window.pages.currentIndex() == i
    texts = [w.text() for w in window.findChildren(QPushButton)]
    assert not any(t in texts for t in ["远程开泵", "远程停泵", "写入参数"])
    window.close()
    qapp.processEvents()


def test_small_logical_viewport_scrolls_and_keeps_large_font(qapp, tmp_path):
    window = MainWindow(tmp_path, auto_start=False)
    window.resize(910, 500)
    window.show()
    window.nav_buttons[3].click()
    qapp.processEvents()
    assert window.width() <= 920
    assert window.scroll.verticalScrollBar().maximum() > 0
    window.scroll.verticalScrollBar().setValue(window.scroll.verticalScrollBar().maximum())
    assert window.help_page.export_button.isVisible()
    assert window.help_page.export_button.minimumHeight() >= 48
    assert window.nav_buttons[0].focusPolicy().value != 0
    window.close()
    qapp.processEvents()


def test_older_range_query_cannot_repaint_new_selection(qapp, tmp_path):
    window = MainWindow(tmp_path, auto_start=False)
    old = (window.scope, window.query_epoch)
    window._reset_query()
    window._history_ready(old, {"watering": Page([], False, None, 0)})
    assert "watering" not in window._last_pages
    window.close()
    for _ in range(10):
        qapp.processEvents()


def test_source_switch_restores_export_controls(qapp, tmp_path):
    window = MainWindow(tmp_path, auto_start=False)
    window.help_page.export_button.setEnabled(False)
    window._clear_source()
    assert window.help_page.export_button.isEnabled()
    window.close()
    qapp.processEvents()


def test_connection_dialog_small_work_area_and_accessible_fields(qapp, tmp_path):
    profiles = Profiles(tmp_path)
    profiles.create("我的花盆")
    dialog = ConnectionDialog(profiles)
    dialog.resize(720, 450)
    dialog.show()
    qapp.processEvents()
    assert dialog.height() <= 450
    assert dialog.profile.accessibleName() == "设备档案"
    assert dialog.identity.palette().color(QPalette.PlaceholderText).name() == "#56675a"
    connect = next(b for b in dialog.findChildren(QPushButton) if b.text() == "连接并接收")
    assert connect.mapTo(dialog, connect.rect().bottomRight()).y() < dialog.height()
    dialog.close()
    qapp.processEvents()


@pytest.mark.parametrize("direction,expected", [(1, (180, 130)), (0, (75, 125))])
def test_threshold_text_tracks_actual_projected_adc(qapp, direction, expected):
    chart = TrendCharts()
    series = Series([1000, 1001], [25, 25], [150, 150], [25, 25], [25, 25], [150, 150], [150, 150], 2, 0, False, 1, "test")
    chart.show_series(series, parameters=Parameters(high_dry=direction))
    qapp.processEvents()
    for line, value in zip(chart.thresholds, expected):
        assert line.value() == value
        assert str(value) in line.label.toPlainText()
    chart.close()
