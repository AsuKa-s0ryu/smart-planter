"""Office remote rendering and intent gates; synthetic ACKs, no serial access."""
import os
from pathlib import Path
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea

from ui.remote_panel import MENU_LABELS, RemoteKeyDialog


@pytest.fixture(scope='module')
def app():
    application = QApplication.instance() or QApplication([])
    # Windows' offscreen plugin may expose no system fonts. Register the
    # installed fonts for meaningful Chinese layout checks in that case.
    if not QFontDatabase.families():
        for name in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf'):
            path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / name
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
    return application


@pytest.fixture
def dialog(app):
    widget = RemoteKeyDialog()
    widget.show()
    app.processEvents()
    yield widget
    widget.close()
    widget.deleteLater()
    app.processEvents()


def ready_state(state=0, **overrides):
    value = {
        'enabled': True, 'supported': True, 'ready': True, 'busy': False,
        'bound': True, 'live': True, 'fresh': True,
        'product': 'office', 'source': 'device',
        'context': {'raw': state << 3, 'state': state, 'mode': 0, 'mute': 1, 'pump': 0},
        'context_fresh': True,
        'last_result': None, 'clock_sync': {'status': 'idle'},
    }
    value.update(overrides)
    return value


def keys_enabled(dialog):
    return [button.isEnabled() for button in dialog.key_buttons.values()]


def test_initial_snapshot_fails_closed_and_is_modeless(dialog):
    assert not dialog.isModal()
    assert keys_enabled(dialog) == [False] * 4
    assert not dialog.sync_button.isEnabled()
    assert not dialog.enable_check.isChecked()
    assert not dialog.enable_check.isEnabled()
    assert '等待设备回执' in dialog.context_label.text()
    assert all(not b.autoDefault() and not b.isDefault() for b in dialog.key_buttons.values())


def test_capability_requires_explicit_enable_and_ack(dialog):
    dialog.set_state(ready_state(enabled=False, bound=False, supported=False, ready=False, context=None))
    assert dialog.enable_check.isEnabled()  # Real live source can request capability.
    assert not any(keys_enabled(dialog))
    assert '只读连接' in dialog.status_label.text()
    dialog.set_state(ready_state(supported=False, ready=False))
    assert '需要烧录 Office V0.2.7 蓝牙按键固件' in dialog.status_label.text()
    assert not any(keys_enabled(dialog))
    dialog.set_state(ready_state(context=None))
    assert not any(keys_enabled(dialog))
    assert not dialog.sync_button.isEnabled()


@pytest.mark.parametrize('overrides', [
    {'busy': True}, {'ready': False}, {'bound': False}, {'live': False},
    {'fresh': False}, {'source': 'demo'}, {'product': 'wrong_product'},
    {'context_fresh': False}, {'profile_confirmed': False},
    {'demo': True}, {'stale': True}, {'wrong_product': True},
    {'context': {'state': 22}},
])
def test_controller_and_source_gates_disable_all_commands(dialog, overrides):
    dialog.set_state(ready_state(**overrides))
    assert not any(keys_enabled(dialog))
    assert not dialog.sync_button.isEnabled()


def test_loss_of_real_source_disables_immediately(dialog):
    dialog.set_state(ready_state())
    assert all(keys_enabled(dialog))
    dialog.set_state(ready_state(fresh=False))
    assert not any(keys_enabled(dialog))
    assert not dialog.enable_check.isEnabled()
    assert '当前连接不可操作' in dialog.status_label.text()


def test_main_context_is_physical_state_without_predicted_changes(dialog):
    dialog.set_state(ready_state(context={'state': 0, 'mode': 1, 'mute': 0, 'pump': 1}))
    assert dialog.context_label.text() == '主界面'
    assert 'S1  浇水 / 停泵' == dialog.key_buttons[1].text()
    assert 'DESK / AUTO' in dialog.key_buttons[2].text()
    assert dialog.device_label.text() == '模式 AUTO  ·  声音 开启  ·  物理水泵 运行'
    assert '可能启动水泵' in dialog.pump_note.text()
    assert 'AUTO 仅停泵' in dialog.pump_note.text()
    assert '接受回执不代表物理输出已改变' in dialog.key_buttons[1].toolTip()
    assert '不会停止当前水泵或 AUTO' in dialog.disarm_note.text()
    assert dialog.sync_button.isEnabled()


@pytest.mark.parametrize('item', range(10))
def test_all_original_menu_items_and_contextual_key_labels(dialog, item):
    dialog.set_state(ready_state(item + 1))
    assert dialog.context_label.text() == f'菜单 · {MENU_LABELS[item]}'
    assert '下一项' in dialog.key_buttons[1].text()
    assert '上一项' in dialog.key_buttons[2].text()
    assert '返回主界面' in dialog.key_buttons[4].text()
    assert not dialog.sync_button.isEnabled()
    assert ('启动测试' if item == 8 else '进入诊断' if item == 9 else '确认 / 编辑') in dialog.key_buttons[3].text()


@pytest.mark.parametrize('state,title,action', [
    (11, '设置时钟 · 编辑小时', '下一步：分钟'),
    (12, '设置时钟 · 编辑分钟', '保存时分'),
    (13, '设置闹钟 · 编辑小时', '下一步：分钟'),
    (14, '设置闹钟 · 编辑分钟', '保存时分'),
])
def test_hour_minute_editor_renders_acknowledged_draft(dialog, state, title, action):
    dialog.set_state(ready_state(context={'state': state, 'hour': 23, 'minute': 7}))
    assert dialog.context_label.text() == title
    assert '23:07' in dialog.draft_label.text()
    assert '草稿未保存' in dialog.context_detail.text()
    assert action in dialog.key_buttons[3].text()
    assert '取消编辑' in dialog.key_buttons[4].text()
    assert '增加 +' in dialog.key_buttons[1].text()
    assert '减少 −' in dialog.key_buttons[2].text()
    assert not dialog.sync_button.isEnabled()


@pytest.mark.parametrize('state,value,expected', [
    (15, 1, '闹钟开启'), (16, 5, '5 s'), (17, 30, '30 min'),
    (18, 120, '120 ADC'), (19, 80, '80 ADC'), (20, 0, 'ADC 低值为干燥'),
])
def test_generic_editors_render_ack_value_without_local_controller(dialog, state, value, expected):
    dialog.set_state(ready_state(context={'state': state, 'value': value}))
    assert expected in dialog.draft_label.text()
    assert '确认保存' in dialog.key_buttons[3].text()
    assert '取消编辑' in dialog.key_buttons[4].text()


def test_diagnostic_is_labeled_read_only_and_only_original_keys_remain(dialog):
    dialog.set_state(ready_state(21))
    assert dialog.context_label.text() == '系统诊断'
    assert '诊断页为只读' in dialog.context_detail.text()
    assert all('无操作' in dialog.key_buttons[n].text() for n in (1, 2, 3))
    assert '返回主界面' in dialog.key_buttons[4].text()


def test_click_emits_original_key_once_and_locks_until_next_ack(dialog, app):
    received = []
    dialog.key_pressed.connect(received.append)
    dialog.set_state(ready_state())
    QTest.mouseClick(dialog.key_buttons[2], Qt.MouseButton.LeftButton)
    assert received == [2]
    assert not any(keys_enabled(dialog))
    assert not dialog.sync_button.isEnabled()
    assert 'DESK' in dialog.device_label.text()  # No predicted toggle.
    dialog.key_buttons[2].click()
    assert received == [2]
    dialog.set_state(ready_state(context={'state': 0, 'mode': 1}))
    assert all(keys_enabled(dialog))
    assert 'AUTO' in dialog.device_label.text()


def test_enable_and_disable_emit_intent_but_never_enable_commands_optimistically(dialog):
    received = []
    dialog.enabled_changed.connect(received.append)
    dialog.set_state(ready_state(enabled=False, bound=False, ready=False, context=None))
    dialog.enable_check.click()
    assert received == [True]
    assert not any(keys_enabled(dialog))
    dialog.set_state(ready_state())
    dialog.enable_check.click()
    assert received == [True, False]
    assert not any(keys_enabled(dialog))


def test_clock_sync_is_accurately_labeled_and_emits_once_from_main(dialog):
    received = []
    dialog.sync_clock_requested.connect(lambda: received.append('sync'))
    dialog.set_state(ready_state())
    assert dialog.sync_button.text() == '校准时分到电脑'
    assert '秒归零' in dialog.clock_note.text()
    assert '保留日历' in dialog.clock_note.text()
    dialog.sync_button.click()
    dialog.sync_button.click()
    assert received == ['sync']
    assert not any(keys_enabled(dialog))
    dialog.set_state(ready_state(clock_sync={'status': 'running', 'message': '校准：设置分钟 07'}))
    assert '设置分钟 07' in dialog.result_label.text()


def test_enter_never_uses_hidden_default_and_space_enter_require_button_focus(dialog, app):
    received = []
    dialog.key_pressed.connect(received.append)
    dialog.set_state(ready_state())
    dialog.enable_check.setFocus()
    app.processEvents()
    QTest.keyClick(dialog.enable_check, Qt.Key.Key_Return)
    assert received == []
    dialog.key_buttons[3].setFocus()
    app.processEvents()
    QTest.keyClick(dialog.key_buttons[3], Qt.Key.Key_Return)
    assert received == [3]
    dialog.set_state(ready_state())
    dialog.key_buttons[4].setFocus()
    app.processEvents()
    QTest.keyClick(dialog.key_buttons[4], Qt.Key.Key_Space)
    assert received == [3, 4]


def test_small_window_scrolls_instead_of_clipping_controls_and_uses_office_tokens(dialog, app):
    dialog.set_state(ready_state(context={'state': 12, 'hour': 8, 'minute': 45}))
    dialog.resize(400, 340)
    app.processEvents()
    scroll = dialog.findChild(QScrollArea)
    assert scroll.verticalScrollBar().maximum() > 0
    assert scroll.horizontalScrollBar().maximum() == 0
    assert all(button.width() >= 120 for button in dialog.key_buttons.values())
    assert '#f5f4ee' in dialog.styleSheet()
    assert '#1f513f' in dialog.styleSheet()
    assert 'font-size:13px' in dialog.styleSheet()
    assert dialog.close_button.isVisible()


def test_device_messages_are_plain_text_and_set_state_emits_no_commands(dialog):
    received = []
    dialog.key_pressed.connect(received.append)
    dialog.enabled_changed.connect(received.append)
    dialog.sync_clock_requested.connect(lambda: received.append('sync'))
    dialog.set_state(ready_state(message='<b>not rich text</b>', last_result={'message': '设备拒绝：上下文已改变'}))
    assert received == []
    assert dialog.status_label.textFormat() == Qt.TextFormat.PlainText
    assert '<b>not rich text</b>' in dialog.status_label.text()
    assert '上下文已改变' in dialog.result_label.text()


class _FakeReceiver(QObject):
    """Signal-level integration fixture; never creates a serial transport."""
    snapshot = Signal(object)
    state = Signal(str, str)
    failure = Signal(str)
    remote_update = Signal(object)
    finished = Signal()

    def __init__(self, path, demo, port, baud, reconnect, parent):
        super().__init__(parent)
        self.demo, self.port, self.baud = demo, port, baud
        self.enable_calls, self.keys, self.clocks = [], [], []
        self.stop_calls = 0

    def enqueue_remote_enabled(self, enabled, binding_confirmed=False):
        self.enable_calls.append((enabled, binding_confirmed))
        return True

    def enqueue_key(self, key, expected_context):
        self.keys.append((key, expected_context))
        return True

    def enqueue_clock_sync(self, hour, minute, target_epoch=None):
        self.clocks.append((hour, minute, target_epoch))
        return True

    def start(self):
        self.state.emit('connected', 'DEMO fixture · 合成连接，不访问串口')

    def stop(self):
        self.stop_calls += 1

    def isRunning(self):
        return False


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    import ui.main_window as module
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    monkeypatch.setattr(module, 'Receiver', _FakeReceiver)
    monkeypatch.setattr(module, 'available_ports', lambda: [])
    monkeypatch.setattr(module.MainWindow, 'refresh_history', lambda self: None)
    widget = module.MainWindow(demo=False, auto_start_demo=False)
    yield widget
    widget.receiver = None
    widget.close()
    app.processEvents()
    widget.deleteLater()


def start_fake_device(window, confirmed=True):
    if confirmed:
        window.profiles.bind(window.current_profile()['id'], 'COM-REMOTE', 2400, confirmed=True)
    window.port.setCurrentText('COM-REMOTE')
    window.toggle_connection()
    return window.receiver


def publish_live(window, remote=None, **overrides):
    from protocol.frame import Sample
    value = {
        'worker_id': window._worker_gen, 'sample': Sample(), 'demo': False,
        'stale': False, 'quality_live': True, 'quality_code': 'live',
        'last_monotonic': time.monotonic(), 'received_at': time.time(),
        'statistics': {'frames': 1}, 'wrong_product': False,
        'remote': ready_state() if remote is None else remote,
    }
    value.update(overrides)
    window.on_snapshot(value)


def arm_fake_remote(window):
    start_fake_device(window)
    publish_live(window)
    window.open_remote_keys()
    window.remote_dialog.enable_check.click()
    publish_live(window)
    assert all(keys_enabled(window.remote_dialog))
    return window.receiver


def test_main_window_adds_modeless_button_and_preserves_five_pages_default_read_only(window):
    worker = start_fake_device(window)
    publish_live(window)
    window.remote_button.click()
    assert window.pages.count() == 5 and len(window.nav) == 5
    assert window.remote_dialog.isVisible() and not window.remote_dialog.isModal()
    assert not any(keys_enabled(window.remote_dialog))
    assert worker.enable_calls == [] and worker.keys == [] and worker.clocks == []
    assert '默认只读' in window.connection_footer.text()
    assert '默认只读' in window.banner.text()


def test_main_window_requires_saved_profile_confirmation_and_never_binds_legacy_history(window):
    old_path = window.current_db_path()
    worker = start_fake_device(window, confirmed=False)
    publish_live(window)
    window.open_remote_keys()
    assert not window.remote_dialog.enable_check.isEnabled()
    assert '设备档案管理' in window.remote_dialog.status_label.text()
    window._remote_enable_changed(True)
    assert not window._remote_intent
    assert not any(enabled for enabled, _ in worker.enable_calls)
    assert not window.profiles.file.exists()
    assert window.current_db_path() == old_path


def test_main_window_routes_ack_raw_context_once_and_holds_busy_until_worker_observes_request(window):
    worker = arm_fake_remote(window)
    assert (True, True) in worker.enable_calls
    context = {'raw': 4, 'state': 0, 'mode': 1, 'mute': False, 'pump': False}
    worker.remote_update.emit(ready_state(context=context))
    window.remote_dialog.key_buttons[2].click()
    assert worker.keys == [(2, 4)]
    assert not any(keys_enabled(window.remote_dialog))
    # A queued pre-click GUI snapshot must not unlock a second operation.
    publish_live(window, remote=ready_state(context=context))
    assert not any(keys_enabled(window.remote_dialog))
    worker.remote_update.emit(ready_state(context=context, last_result={'status': 'accepted', 'seq': 8, 'message': '设备已确认'}))
    assert all(keys_enabled(window.remote_dialog))


def test_main_window_clock_uses_local_hour_minute_and_requires_main_context(window):
    worker = arm_fake_remote(window)
    before = time.localtime()
    window.remote_dialog.sync_button.click()
    after = time.localtime()
    assert worker.clocks[0][:2] in [(before.tm_hour, before.tm_min), (after.tm_hour, after.tm_min)]
    epoch = worker.clocks[0][2]
    assert isinstance(epoch, float) and abs(time.time() - epoch) < 1
    captured = time.localtime(epoch)
    assert worker.clocks[0][:2] == (captured.tm_hour, captured.tm_min)
    assert not any(keys_enabled(window.remote_dialog))


@pytest.mark.parametrize('kind', ['gui_timeout', 'wrong_product', 'stale', 'failure', 'stop', 'profile', 'disconnect'])
def test_main_window_revokes_armed_session_for_every_source_or_lifecycle_loss(window, kind):
    worker = arm_fake_remote(window)
    if kind == 'gui_timeout':
        window.last_valid_mono = time.monotonic() - 3.5
        window._gui_watchdog_tick()
    elif kind in ('wrong_product', 'stale'):
        publish_live(window, **{kind: True})
    elif kind == 'failure':
        window.on_failure('合成故障')
    elif kind == 'stop':
        window.toggle_connection()
    elif kind == 'profile':
        window.profiles.create('另一个实体设备', 'COM-OTHER')
        window._refresh_remote_ui()
    else:
        worker.state.emit('disconnected', '合成断线')
    assert not window._remote_intent
    assert not any(keys_enabled(window.remote_dialog))
    assert not window.remote_dialog.sync_button.isEnabled()
    assert (False, False) in worker.enable_calls
    assert '默认只读' in window.connection_footer.text()


def test_main_window_close_remote_panel_disarms_but_keeps_monitor_running(window):
    worker = arm_fake_remote(window)
    window.remote_dialog.close()
    assert window.receiver is worker and worker.stop_calls == 0
    assert not window._remote_intent
    assert worker.enable_calls[-1] == (False, False)
    window.open_remote_keys()
    assert not window.remote_dialog.enable_check.isChecked()
    assert not any(keys_enabled(window.remote_dialog))


def test_main_window_rejects_old_worker_and_generation_remote_signals(window):
    worker = arm_fake_remote(window)
    old_state = dict(window._remote_state)
    window.on_remote_update(ready_state(8), object(), window._worker_gen)
    window.on_remote_update(ready_state(9), worker, window._worker_gen - 1)
    assert window._remote_state == old_state
    window.remote_dialog.close()
    # A late ready snapshot cannot undo the explicit panel-close disarm.
    worker.remote_update.emit(ready_state())
    assert not window._remote_intent
    assert not any(keys_enabled(window.remote_dialog))


def test_main_window_demo_and_profile_endpoint_mismatch_never_arm(window):
    worker = start_fake_device(window)
    publish_live(window)
    window.profiles.bind(window.current_profile()['id'], 'COM-OTHER', 2400, confirmed=True)
    window.open_remote_keys()
    assert not window.remote_dialog.enable_check.isEnabled()
    window._remote_enable_changed(True)
    assert not any(enabled for enabled, _ in worker.enable_calls)
    window.profiles.bind(window.current_profile()['id'], 'COM-REMOTE', 2400, confirmed=True)
    window.demo = True
    publish_live(window, demo=True)
    window._remote_enable_changed(True)
    assert not any(enabled for enabled, _ in worker.enable_calls)


def test_main_window_old_firmware_remains_disabled_after_manual_enable(window):
    worker = start_fake_device(window)
    publish_live(window, remote=ready_state(enabled=False, supported=False, ready=False, bound=False, context=None))
    window.open_remote_keys()
    window.remote_dialog.enable_check.click()
    worker.remote_update.emit(ready_state(supported=False, ready=False, busy=True, context=None))
    assert not any(keys_enabled(window.remote_dialog))
    assert '需要烧录 Office V0.2.7' in window.remote_dialog.status_label.text()
    assert worker.keys == [] and worker.clocks == []
    # User can still revoke consent while a capability query is waiting.
    assert window.remote_dialog.enable_check.isEnabled()
    window.remote_dialog.enable_check.click()
    assert not window._remote_intent
