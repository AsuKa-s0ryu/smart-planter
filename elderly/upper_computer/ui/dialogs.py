"""CareBloom local data management, verified backup, safe pruning & offline diagnostic ZIP dialog (C-01, C-06)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QMessageBox, QVBoxLayout,
)

from app.logging_setup import export_diagnostic_bundle
from app.paths import log_dir
from database.store import Store
from ui.components import button, label, panel


class DataManagementDialog(QDialog):
    def __init__(
        self,
        root: Path,
        db_path: Path,
        profile_id: str,
        profile_name: str,
        demo: bool,
        diagnostics_snapshot: dict,
        profiles_summary: list[dict],
        is_receiving_fn,
        parent=None,
    ):
        super().__init__(parent)
        self.root = Path(root)
        self.db_path = Path(db_path)
        self.profile_id = profile_id
        self.profile_name = profile_name
        self.demo = demo
        self.diagnostics_snapshot = diagnostics_snapshot
        self.profiles_summary = profiles_summary
        self.is_receiving_fn = is_receiving_fn

        self.setWindowTitle("本地历史维护、备份与诊断包")
        self.setMinimumSize(560, 380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        layout.addWidget(label(f"当前档案：{profile_name}（{'演示库' if demo else '真实设备库'}）", "heading"))
        info_panel, info_box = panel()
        self.stats_label = label("正在读取本地存储概况…")
        info_box.addWidget(self.stats_label)
        self.integrity_label = label("完整性状态：尚未校验", "secondary")
        info_box.addWidget(self.integrity_label)
        layout.addWidget(info_panel)

        form = QFormLayout()
        self.sample_days = QComboBox()
        for text, days in (("保留全部原始采样", 0), ("保留最近 90 天原始采样（更早转为分钟聚合）", 90),
                           ("保留最近 30 天原始采样（更早转为分钟聚合）", 30), ("保留最近 7 天原始采样（更早转为分钟聚合）", 7)):
            self.sample_days.addItem(text, days)
        self.sample_days.setCurrentIndex(1)
        self.sample_days.setAccessibleName("原始采样保留期限")
        self.frame_days = QComboBox()
        for text, days in (("保留全部原始帧", 0), ("保留最近 30 天原始帧", 30), ("保留最近 14 天原始帧", 14), ("保留最近 7 天原始帧", 7)):
            self.frame_days.addItem(text, days)
        self.frame_days.setCurrentIndex(2)
        self.frame_days.setAccessibleName("原始帧保留期限")
        form.addRow("采样保留策略", self.sample_days)
        form.addRow("原始帧保留策略", self.frame_days)
        layout.addLayout(form)

        self.preview_label = label("提示：清理前会先生成并通过完整性校验的 SQLite 完整备份；浇水记录与提醒记录永不自动删除。", "secondary")
        layout.addWidget(self.preview_label)

        row1 = QHBoxLayout()
        self.btn_check = button("校验数据库完整性")
        self.btn_backup = button("立即在线备份")
        self.btn_preview = button("预览可清理条数")
        row1.addWidget(self.btn_check)
        row1.addWidget(self.btn_backup)
        row1.addWidget(self.btn_preview)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.btn_prune = button("备份后归档清理")
        self.btn_diag = button("导出离线诊断包 (.zip)", primary=True)
        self.btn_close = button("关闭")
        row2.addWidget(self.btn_prune)
        row2.addWidget(self.btn_diag)
        row2.addWidget(self.btn_close)
        layout.addLayout(row2)

        self.btn_check.clicked.connect(self._check_integrity)
        self.btn_backup.clicked.connect(self._backup_now)
        self.btn_preview.clicked.connect(self._preview)
        self.btn_prune.clicked.connect(self._prune_with_backup)
        self.btn_diag.clicked.connect(self._export_diag)
        self.btn_close.clicked.connect(self.accept)

        self._refresh_stats()

    def _open_store(self, *, read_only: bool) -> Store | None:
        if not self.db_path.exists():
            self.stats_label.setText("当前档案尚未产生历史数据库文件。")
            return None
        return Store(self.db_path, self.profile_id, demo=self.demo, read_only=read_only)

    def _refresh_stats(self):
        store = None
        try:
            store = self._open_store(read_only=True)
            if store is None:
                return
            st = store.storage_stats()
            mb = st["size_bytes"] / (1024 * 1024)
            self.stats_label.setText(
                f"数据库大小：{mb:.2f} MB\n"
                f"原始采样：{st['samples']:,} 条；分钟聚合：{st['minute_aggregates']:,} 条；原始帧：{st['wire_frames']:,} 条\n"
                f"浇水记录：{st['watering']:,} 条；提醒记录：{st['reminders']:,} 条；设备事件：{st['events']:,} 条"
            )
        except Exception as exc:
            self.stats_label.setText(f"读取存储概况失败：{exc}")
        finally:
            if store is not None:
                store.close()

    def _check_integrity(self):
        store = None
        try:
            store = self._open_store(read_only=True)
            if store is None:
                QMessageBox.information(self, "数据库校验", "当前档案尚未创建数据库。")
                return
            ok, details = store.integrity_check()
            self.integrity_label.setText("完整性状态：校验通过 (ok)" if ok else f"完整性状态：异常 ({details[0]})")
            if ok:
                QMessageBox.information(self, "数据库校验", "SQLite 完整性校验通过 (PRAGMA integrity_check = ok)。")
            else:
                QMessageBox.warning(self, "数据库异常", f"完整性校验报告异常：\n{details[:5]}")
        except Exception as exc:
            QMessageBox.warning(self, "校验失败", str(exc))
        finally:
            if store is not None:
                store.close()

    def _backup_now(self):
        if not self.db_path.exists():
            QMessageBox.information(self, "在线备份", "当前档案尚无历史数据，无需备份。")
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_dir = self.root / "backups"
        default_dir.mkdir(parents=True, exist_ok=True)
        target, _ = QFileDialog.getSaveFileName(
            self, "保存数据库完整备份", str(default_dir / f"carebloom_{self.profile_id}_{stamp}.sqlite3"), "SQLite (*.sqlite3)"
        )
        if not target:
            return
        store = None
        try:
            store = self._open_store(read_only=True)
            out = store.backup_to(Path(target))
            QMessageBox.information(self, "备份完成", f"已完成在线备份并通过完整性校验：\n{out}")
        except Exception as exc:
            QMessageBox.warning(self, "备份失败", str(exc))
        finally:
            if store is not None:
                store.close()

    def _preview(self):
        store = None
        try:
            store = self._open_store(read_only=True)
            if store is None:
                return
            s_days = int(self.sample_days.currentData())
            f_days = int(self.frame_days.currentData())
            info = store.preview_retention(s_days, f_days)
            self.preview_label.setText(
                f"预计将归档并清理：{info['samples_to_prune']:,} 条旧采样（转为分钟聚合保留趋势）、"
                f"{info['wire_frames_to_prune']:,} 条旧原始帧。\n"
                f"永久保留：{info['watering_preserved']:,} 条浇水记录、{info['reminders_preserved']:,} 条提醒记录。"
            )
        except Exception as exc:
            QMessageBox.warning(self, "预览失败", str(exc))
        finally:
            if store is not None:
                store.close()

    def _prune_with_backup(self):
        if self.is_receiving_fn():
            QMessageBox.information(self, "请先断开接收", "为确保写入锁安全，请先点击主窗口「断开连接」，再执行归档清理。")
            return
        if not self.db_path.exists():
            QMessageBox.information(self, "归档清理", "当前档案尚无历史数据库。")
            return
        s_days = int(self.sample_days.currentData())
        f_days = int(self.frame_days.currentData())
        if s_days == 0 and f_days == 0:
            QMessageBox.information(self, "无需清理", "当前策略为保留全部数据，未执行删除。")
            return
        lock = QLockFile(str(self.db_path) + ".writer.lock")
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            QMessageBox.warning(
                self,
                "数据库正在被占用",
                "另一个 CareBloom 窗口正持有此历史库的写入锁，已禁止并发归档清理。请先停止或关闭那个窗口。",
            )
            return
        store = None
        try:
            store = self._open_store(read_only=False)
            preview = store.preview_retention(s_days, f_days)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = self.root / "backups" / f"pre_prune_{self.profile_id}_{stamp}.sqlite3"
            reply = QMessageBox.question(
                self,
                "确认备份后清理",
                f"预计将归档并清理：{preview['samples_to_prune']:,} 条旧采样（转为分钟聚合保留趋势）、"
                f"{preview['wire_frames_to_prune']:,} 条旧原始帧。\n"
                f"永久保留：{preview['watering_preserved']:,} 条浇水记录、{preview['reminders_preserved']:,} 条提醒记录。\n\n"
                f"执行前将先验证完整备份至：\n{backup_path}\n是否继续？",
            )
            if reply != QMessageBox.Yes:
                return
            res = store.prune_with_backup(backup_path, s_days, f_days)
            QMessageBox.information(
                self,
                "归档清理完成",
                f"已先验证备份：{res['backup']}\n"
                f"生成分钟聚合：{res['aggregated_minutes']:,} 条\n"
                f"清理旧采样：{res['deleted_samples']:,} 条；清理旧原始帧：{res['deleted_wire_frames']:,} 条\n"
                "清理后完整性校验通过。",
            )
            self._refresh_stats()
        except Exception as exc:
            QMessageBox.warning(self, "清理失败", f"未完成清理，原数据保持安全：\n{exc}")
        finally:
            if store is not None:
                store.close()
            if lock.isLocked():
                lock.unlock()

    def _export_diag(self):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target, _ = QFileDialog.getSaveFileName(
            self, "导出离线诊断包", str(self.root / f"CareBloom_诊断包_{stamp}.zip"), "ZIP (*.zip)"
        )
        if not target:
            return
        try:
            out = export_diagnostic_bundle(
                Path(target),
                log_dir(self.root),
                self.diagnostics_snapshot,
                self.profiles_summary,
            )
            QMessageBox.information(
                self, "诊断包已导出", f"已离线导出诊断包（不含个人私有历史库，不上传云端）：\n{out}"
            )
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", str(exc))
