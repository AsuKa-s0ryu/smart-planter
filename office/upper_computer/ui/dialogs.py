"""Office device profile management and long-term data retention / diagnostic dialogs (O-08, C-01, C-06)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout,
)

from app.logging_setup import export_diagnostic_bundle
from app.paths import DeviceProfiles, exports_dir, log_dir
from database.store import Store


class ProfileManagerDialog(QDialog):
    """Manual user-confirmed device profile manager (COM / local UUID are NOT hardware unique IDs)."""

    def __init__(self, profiles: DeviceProfiles, current_port: str = '', current_baud: int = 2400, parent=None):
        super().__init__(parent)
        self.profiles = profiles
        self.current_port = current_port
        self.current_baud = current_baud
        self.selected_profile_id = profiles.active_id()
        self.setWindowTitle('办公版设备档案管理')
        self.resize(620, 440)

        root = QVBoxLayout(self)
        note = QLabel(
            '说明：COM 端口与本地档案 ID 均不是单片机硬件唯一标识。更换实体花盆或 HC-05 蓝牙模块时，'
            '请在此手动选择或新建对应的设备档案，避免不同花盆的历史数据混合在同一数据库中。'
        )
        note.setWordWrap(True)
        root.addWidget(note)

        self.list_widget = QListWidget()
        self.list_widget.currentItemChanged.connect(self._on_select)
        root.addWidget(self.list_widget, 1)

        form = QFormLayout()
        self.endpoint_edit = QLineEdit()
        self.endpoint_edit.setPlaceholderText('例如 COM7（仅作人工记录参考）')
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(['2400', '9600', '4800', '19200', '38400', '115200'])
        self.bt_hint_edit = QLineEdit()
        self.bt_hint_edit.setPlaceholderText('可选：蓝牙名称或设备地址备注（如 HC-05-OfficeA）')
        self.confirm_check = QCheckBox('我已确认当前选中的设备档案与连接的办公版实体花盆一致')
        form.addRow('记录端口', self.endpoint_edit)
        form.addRow('波特率', self.baud_combo)
        form.addRow('蓝牙备注', self.bt_hint_edit)
        form.addRow('', self.confirm_check)
        root.addLayout(form)

        # Changing any binding field resets confirmation checkbox so user explicitly re-confirms.
        self.endpoint_edit.textEdited.connect(lambda _: self.confirm_check.setChecked(False))
        self.baud_combo.currentTextChanged.connect(lambda _: self.confirm_check.setChecked(False))
        self.bt_hint_edit.textEdited.connect(lambda _: self.confirm_check.setChecked(False))

        actions = QHBoxLayout()
        btn_new = QPushButton('新建档案')
        btn_rename = QPushButton('重命名')
        btn_archive = QPushButton('归档')
        btn_backup = QPushButton('备份数据库')
        self.btn_migrate = QPushButton('安全迁移旧版库')
        btn_new.clicked.connect(self._create)
        btn_rename.clicked.connect(self._rename)
        btn_archive.clicked.connect(self._archive)
        btn_backup.clicked.connect(self._backup)
        self.btn_migrate.clicked.connect(self._migrate_legacy)
        for b in (btn_new, btn_rename, btn_archive, btn_backup, self.btn_migrate):
            actions.addWidget(b)
        root.addLayout(actions)

        footer = QHBoxLayout()
        footer.addStretch()
        btn_cancel = QPushButton('取消')
        btn_apply = QPushButton('保存并设为当前档案')
        btn_apply.setObjectName('primary')
        btn_cancel.clicked.connect(self.reject)
        btn_apply.clicked.connect(self._apply)
        footer.addWidget(btn_cancel)
        footer.addWidget(btn_apply)
        root.addLayout(footer)

        self._reload()

    def _reload(self):
        self.profiles.refresh()
        self.list_widget.clear()
        for p in self.profiles.list_profiles(include_archived=False):
            ep = p.get('endpoint') or '未记录端口'
            bt = f" · {p['bluetooth_hint']}" if p.get('bluetooth_hint') else ''
            item = QListWidgetItem(f"{p['name']}  ({ep} · {p.get('baud', 2400)} bps{bt})")
            item.setData(256, p['id'])
            self.list_widget.addItem(item)
            if p['id'] == self.selected_profile_id:
                self.list_widget.setCurrentItem(item)
        if self.list_widget.currentRow() < 0 and self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
        self.btn_migrate.setVisible(self.profiles.has_legacy_unmigrated_db())

    def _current_id(self) -> str | None:
        item = self.list_widget.currentItem()
        return item.data(256) if item else None

    def _on_select(self, current, _previous):
        if not current:
            return
        pid = current.data(256)
        self.selected_profile_id = pid
        p = self.profiles.get(pid)
        self.endpoint_edit.setText(p.get('endpoint', ''))
        idx = self.baud_combo.findText(str(p.get('baud', 2400)))
        if idx >= 0:
            self.baud_combo.setCurrentIndex(idx)
        self.bt_hint_edit.setText(p.get('bluetooth_hint', ''))
        self.confirm_check.setChecked(bool(p.get('confirmed', False)))

    def _create(self):
        name, ok = QInputDialog.getText(self, '新建设备档案', '请输入新设备档案名称（例如：工位A绿萝）：')
        if not ok or not name.strip():
            return
        try:
            created = self.profiles.create(name.strip(), self.current_port, self.current_baud)
            self.selected_profile_id = created['id']
            self._reload()
        except Exception as exc:
            QMessageBox.warning(self, '新建失败', str(exc))

    def _rename(self):
        pid = self._current_id()
        if not pid:
            return
        cur = self.profiles.get(pid)['name']
        name, ok = QInputDialog.getText(self, '重命名设备档案', '新的档案名称：', text=cur)
        if not ok or not name.strip():
            return
        try:
            self.profiles.rename(pid, name.strip())
            self._reload()
        except Exception as exc:
            QMessageBox.warning(self, '重命名失败', str(exc))

    def _archive(self):
        pid = self._current_id()
        if not pid:
            return
        cur = self.profiles.get(pid)['name']
        ans = QMessageBox.question(self, '归档档案', f'确认将档案“{cur}”归档隐藏？\n已有 SQLite 历史文件不会被删除。')
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            self.profiles.archive(pid, True)
            self.selected_profile_id = self.profiles.active_id()
            self._reload()
        except Exception as exc:
            QMessageBox.warning(self, '归档失败', str(exc))

    def _backup(self):
        pid = self._current_id()
        if not pid:
            return
        db_file = self.profiles.db_path(pid, demo=False)
        if not db_file.exists():
            QMessageBox.information(self, '尚无数据', '该设备档案尚未产生本地数据库文件。')
            return
        default_dir = exports_dir(self.profiles.root)
        default_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        dest, _ = QFileDialog.getSaveFileName(
            self, '备份设备数据库', str(default_dir / f'{pid}_backup_{stamp}.sqlite3'), 'SQLite 数据库 (*.sqlite3)'
        )
        if not dest:
            return
        store = None
        try:
            store = Store(db_file, 'device', read_only=True)
            saved = store.backup_to(dest)
            QMessageBox.information(self, '备份完成', f'已完成一致性备份并通过完整性校验：\n{saved}')
        except Exception as exc:
            QMessageBox.warning(self, '备份失败', str(exc))
        finally:
            if store is not None:
                store.close()

    def _migrate_legacy(self):
        pid = self._current_id()
        if not pid:
            return
        cur = self.profiles.get(pid)['name']
        ans = QMessageBox.question(
            self,
            '安全迁移旧版真实数据库',
            f'检测到旧版单库 office_device.sqlite3。\n是否将其安全备份并复制到当前档案“{cur}”？\n'
            '原旧版数据库文件将保持原样，不会删除或覆盖。',
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            dest, backup = self.profiles.migrate_legacy_db(pid)
            QMessageBox.information(
                self, '迁移成功', f'已备份旧库至：\n{backup}\n并复制到：\n{dest}'
            )
            self._reload()
        except Exception as exc:
            QMessageBox.warning(self, '迁移失败', str(exc))

    def _apply(self):
        pid = self._current_id()
        if not pid:
            return
        endpoint = self.endpoint_edit.text().strip()
        if endpoint and not self.confirm_check.isChecked():
            QMessageBox.warning(
                self,
                '请确认设备归属',
                f'已为档案填写端口 {endpoint}，请先勾选「我已确认当前选中的设备档案与连接的办公版实体花盆一致」后再保存。',
            )
            return
        try:
            self.profiles.bind(
                pid,
                endpoint,
                int(self.baud_combo.currentText()),
                self.bt_hint_edit.text().strip(),
                confirmed=self.confirm_check.isChecked(),
            )
            self.selected_profile_id = pid
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, '保存失败', str(exc))


class DataManagementDialog(QDialog):
    """Long-term storage retention, minute-rollup archiving, backup, integrity check & diagnostic bundle (C-01, C-06)."""

    def __init__(
        self,
        db_path: Path,
        source: str,
        data_root: Path,
        is_monitoring_active: bool,
        diagnostics_snapshot: dict,
        profiles_summary: list[dict],
        parent=None,
    ):
        super().__init__(parent)
        self.db_path = db_path
        self.source = source
        self.data_root = data_root
        self.is_monitoring_active = is_monitoring_active
        self.diagnostics_snapshot = diagnostics_snapshot
        self.profiles_summary = profiles_summary

        self.setWindowTitle('长期数据管理与本地故障诊断包')
        self.resize(560, 400)
        root = QVBoxLayout(self)

        self.stats_label = QLabel()
        self.stats_label.setWordWrap(True)
        root.addWidget(self.stats_label)

        form = QFormLayout()
        self.sample_retention = QComboBox()
        self.sample_retention.addItem('保留 30 天原始采样（之前聚合为分钟级趋势）', 30)
        self.sample_retention.addItem('保留 90 天原始采样（之前聚合为分钟级趋势）', 90)
        self.sample_retention.addItem('永久保留原始采样', 0)
        self.frame_retention = QComboBox()
        self.frame_retention.addItem('保留 7 天原始通信帧', 7)
        self.frame_retention.addItem('保留 30 天原始通信帧', 30)
        self.frame_retention.addItem('永久保留原始通信帧', 0)
        form.addRow('原始采样留存策略', self.sample_retention)
        form.addRow('原始帧留存策略', self.frame_retention)
        root.addLayout(form)

        policy_note = QLabel(
            '保护承诺：浇水记录与异常事件长期保留不被清理；清理前必先完成备份与完整性校验，'
            '备份失败绝不删除原记录；活跃监测期间禁止执行耗时归档整理，避免阻塞串口采集。'
        )
        policy_note.setWordWrap(True)
        root.addWidget(policy_note)

        row1 = QHBoxLayout()
        btn_check = QPushButton('完整性检查')
        btn_backup = QPushButton('立即备份数据库')
        btn_prune = QPushButton('预览并执行归档清理')
        btn_diag = QPushButton('导出本地诊断包 (.zip)')
        btn_check.clicked.connect(self._integrity)
        btn_backup.clicked.connect(self._backup)
        btn_prune.clicked.connect(self._prune)
        btn_diag.clicked.connect(self._export_diag)
        if is_monitoring_active:
            btn_prune.setEnabled(False)
            btn_prune.setToolTip('请先停止当前监测再执行归档清理，避免阻塞串口接收')
        for b in (btn_check, btn_backup, btn_prune, btn_diag):
            row1.addWidget(b)
        root.addLayout(row1)

        footer = QHBoxLayout()
        footer.addStretch()
        btn_close = QPushButton('关闭')
        btn_close.clicked.connect(self.accept)
        footer.addWidget(btn_close)
        root.addLayout(footer)

        self._refresh_stats()

    def _refresh_stats(self):
        store = None
        try:
            store = Store(self.db_path, self.source, read_only=True)
            s = store.storage_stats()
            mb = s['size_bytes'] / (1024 * 1024)
            self.stats_label.setText(
                f"当前数据库：{self.db_path}\n"
                f"文件大小：{mb:.2f} MB  |  原始采样：{s['samples']:,} 条  |  原始帧：{s['raw_frames']:,} 条\n"
                f"浇水记录：{s['watering']:,} 条  |  事件记录：{s['events']:,} 条  |  分钟聚合：{s['minute_aggregates']:,} 分钟"
            )
        except Exception as exc:
            self.stats_label.setText(f'读取数据库统计失败：{exc}')
        finally:
            if store is not None:
                store.close()

    def _integrity(self):
        store = None
        try:
            store = Store(self.db_path, self.source, read_only=True)
            ok, details = store.integrity_check()
            if ok:
                QMessageBox.information(self, '完整性检查通过', 'SQLite PRAGMA integrity_check 结果：ok')
            else:
                QMessageBox.warning(self, '完整性异常', '\n'.join(details))
        except Exception as exc:
            QMessageBox.warning(self, '检查失败', str(exc))
        finally:
            if store is not None:
                store.close()

    def _backup(self):
        if not self.db_path.exists():
            QMessageBox.information(self, '尚无数据', '当前数据源尚未创建数据库文件。')
            return
        default_dir = exports_dir(self.data_root)
        default_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        dest, _ = QFileDialog.getSaveFileName(
            self, '备份数据库', str(default_dir / f'office_{self.source}_{stamp}.sqlite3'), 'SQLite 数据库 (*.sqlite3)'
        )
        if not dest:
            return
        store = None
        try:
            store = Store(self.db_path, self.source, read_only=True)
            saved = store.backup_to(dest)
            QMessageBox.information(self, '备份成功', f'已生成并通过完整性校验：\n{saved}')
        except Exception as exc:
            QMessageBox.warning(self, '备份失败', str(exc))
        finally:
            if store is not None:
                store.close()

    def _prune(self):
        if self.is_monitoring_active:
            QMessageBox.warning(self, '监测运行中', '请先停止当前监测，再执行数据库归档清理。')
            return
        if not self.db_path.exists():
            QMessageBox.information(self, '尚无数据', '当前数据源尚无历史记录可归档。')
            return
        s_days = int(self.sample_retention.currentData())
        f_days = int(self.frame_retention.currentData())
        if s_days == 0 and f_days == 0:
            QMessageBox.information(self, '永久保留', '当前已选择永久保留，无需清理。')
            return
        lock = QLockFile(str(self.db_path) + '.lock')
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            QMessageBox.warning(
                self,
                '数据库正在被占用',
                '另一个监测窗口正持有此数据库的写入锁，已禁止并发归档清理。请先关闭或停止该窗口的监测。',
            )
            return
        store = None
        try:
            store = Store(self.db_path, self.source, read_only=False)
            preview = store.preview_retention(s_days or None, f_days or None)
            msg = (
                f"预计归档并清理原始采样：{preview['samples_to_prune']:,} 条（将先汇总为分钟级趋势）\n"
                f"预计清理原始通信帧：{preview['raw_frames_to_prune']:,} 条\n"
                f"将完整保留浇水记录：{preview['watering_preserved']:,} 条，事件记录：{preview['events_preserved']:,} 条。\n\n"
                "执行前将自动在 backups 目录生成完整校验备份。确认继续？"
            )
            ans = QMessageBox.question(self, '确认归档清理', msg)
            if ans != QMessageBox.StandardButton.Yes:
                return
            stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = self.data_root / 'backups' / f'pre_prune_{self.source}_{stamp}.sqlite3'
            result = store.prune_with_backup(backup_path, s_days or None, f_days or None)
            QMessageBox.information(
                self,
                '归档完成',
                f"备份文件：{result['backup']}\n"
                f"生成分钟聚合：{result['aggregated_minutes']:,} 分钟\n"
                f"清理原始采样：{result['deleted_samples']:,} 条，原始帧：{result['deleted_raw_frames']:,} 条\n"
                f"完整性检查：{'通过' if result['integrity_ok'] else '异常'}",
            )
            self._refresh_stats()
        except Exception as exc:
            QMessageBox.warning(self, '归档失败（原数据未删除）', str(exc))
        finally:
            if store is not None:
                store.close()
            if lock.isLocked():
                lock.unlock()

    def _export_diag(self):
        default_dir = exports_dir(self.data_root)
        default_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        dest, _ = QFileDialog.getSaveFileName(
            self, '导出本地故障诊断包', str(default_dir / f'office_diagnostics_{stamp}.zip'), 'ZIP 压缩包 (*.zip)'
        )
        if not dest:
            return
        try:
            saved = export_diagnostic_bundle(
                Path(dest),
                log_dir(self.data_root),
                self.diagnostics_snapshot,
                self.profiles_summary,
            )
            QMessageBox.information(self, '导出成功', f'已离线导出诊断包（不含云端上传）：\n{saved}')
        except Exception as exc:
            QMessageBox.warning(self, '导出失败', str(exc))
