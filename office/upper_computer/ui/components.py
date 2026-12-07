from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QVBoxLayout, QLabel, QTableWidget,
                              QAbstractItemView, QHeaderView, QTableWidgetItem)


def label(text: str, name: str = '') -> QLabel:
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    return widget


def panel(title: str = '') -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName('panel')
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(10)
    if title:
        layout.addWidget(label(title, 'section'))
    return frame, layout


class Metric(QFrame):
    def __init__(self, title: str, description: str):
        super().__init__()
        self.setObjectName('metric')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 12, 17, 12)
        layout.setSpacing(2)
        layout.addWidget(label(title, 'muted'))
        self.value = label('—', 'metricValue')
        layout.addWidget(self.value)
        self.detail = label(description, 'metricDetail')
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        self.setMinimumHeight(104)


def table(headers: list[str]) -> QTableWidget:
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setAlternatingRowColors(True)
    widget.setShowGrid(False)
    widget.verticalHeader().hide()
    widget.verticalHeader().setDefaultSectionSize(29)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    widget.horizontalHeader().setStretchLastSection(True)
    widget.setMinimumHeight(85)
    return widget


def fill_table(widget: QTableWidget, rows: list[list[str]]) -> None:
    widget.setUpdatesEnabled(False)
    widget.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            item.setToolTip(str(value))
            widget.setItem(r, c, item)
    widget.setUpdatesEnabled(True)


def severity(widget: QLabel, level: str) -> None:
    if widget.property('severity') != level:
        widget.setProperty('severity', level)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
