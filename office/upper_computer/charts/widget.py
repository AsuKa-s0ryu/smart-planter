"""Linked dual-axis trend charts for Office V2.0: legend bar, reset-zoom, structured readout & gap honesty."""
from __future__ import annotations

from bisect import bisect_left
from datetime import datetime
import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
import pyqtgraph as pg

from charts.series import chart_series


def _swatch(color: str, text: str, dashed: bool = False) -> QWidget:
    box = QWidget()
    h = QHBoxLayout(box)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(5)
    bar = QLabel()
    bar.setFixedSize(16, 4 if not dashed else 2)
    style = f'border-top:2px dashed {color};' if dashed else f'background:{color}; border-radius:2px;'
    bar.setStyleSheet(style)
    lbl = QLabel(text)
    lbl.setObjectName('muted')
    h.addWidget(bar)
    h.addWidget(lbl)
    return box


class TrendCharts(QWidget):
    DEFAULT_HINT = '移动鼠标至曲线上方查看采样明细 · 滚轮缩放，左键拖动平移，缺失段自动断开'

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[dict] = []
        self.times: list[float] = []
        self.series_data: dict[str, list] = {}
        self.markers: list[tuple] = []
        self._aggregated = False
        self._last_span: tuple[float, float] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Crisp inline legend strip + Reset Zoom action
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(12)
        top_bar.addWidget(_swatch('#1f513f', '温度 (°C)'))
        top_bar.addWidget(_swatch('#2f7260', '土壤原始 ADC'))
        top_bar.addWidget(_swatch('#b07219', '干燥阈值', dashed=True))
        top_bar.addWidget(_swatch('#6a9b7d', '湿润阈值', dashed=True))
        top_bar.addStretch()
        self.reset_zoom_btn = QPushButton('重置缩放')
        self.reset_zoom_btn.setObjectName('subtleBtn')
        self.reset_zoom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_zoom_btn.clicked.connect(self.reset_zoom)
        top_bar.addWidget(self.reset_zoom_btn)
        layout.addLayout(top_bar)

        self.temperature = pg.PlotWidget(axisItems={'bottom': pg.DateAxisItem()})
        self.adc = pg.PlotWidget(axisItems={'bottom': pg.DateAxisItem()})
        self.temperature.setLabel('left', '温度', units='°C')
        self.adc.setLabel('left', '土壤原始值', units='ADC')
        self.adc.setYRange(0, 255, padding=0.04)
        self.adc.setXLink(self.temperature)
        for graph in (self.temperature, self.adc):
            graph.setBackground('#fffef9')
            graph.showGrid(x=False, y=True, alpha=0.14)
            graph.setMenuEnabled(False)
            graph.getPlotItem().hideButtons()
            graph.getAxis('left').setWidth(56)
            graph.getAxis('bottom').setHeight(24)
            for axis in ('left', 'bottom'):
                graph.getAxis(axis).setPen('#c2cfc0')
                graph.getAxis(axis).setTextPen('#556b60')
            graph.setMinimumHeight(96)
            layout.addWidget(graph, 1)

        self.temp_curve = self.temperature.plot(pen=pg.mkPen('#1f513f', width=2.2), connect='finite')
        self.adc_curve = self.adc.plot(pen=pg.mkPen('#2f7260', width=2.0), connect='finite')
        self.dry_curve = self.adc.plot(pen=pg.mkPen('#b07219', width=1.2, style=Qt.PenStyle.DashLine), connect='finite')
        self.wet_curve = self.adc.plot(pen=pg.mkPen('#6a9b7d', width=1.2, style=Qt.PenStyle.DashLine), connect='finite')

        self.crosshairs = []
        for graph in (self.temperature, self.adc):
            line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('#6d8c78', width=1.1, style=Qt.PenStyle.DashLine))
            line.hide()
            graph.addItem(line, ignoreBounds=True)
            self.crosshairs.append(line)

        self.hint = QLabel(self.DEFAULT_HINT)
        self.hint.setObjectName('chartReadout')
        layout.addWidget(self.hint)

        self.empty = pg.TextItem('暂无采样数据', color='#728476', anchor=(0.5, 0.5))
        self.temperature.addItem(self.empty)
        self.empty.setPos(0, 0)

        self.proxies = [
            pg.SignalProxy(self.temperature.scene().sigMouseMoved, rateLimit=25,
                           slot=lambda args: self.hover_on(self.temperature, args)),
            pg.SignalProxy(self.adc.scene().sigMouseMoved, rateLimit=25,
                           slot=lambda args: self.hover_on(self.adc, args)),
        ]

    def reset_zoom(self) -> None:
        if self._last_span:
            self.temperature.setXRange(self._last_span[0], self._last_span[1], padding=0)
        self.temperature.enableAutoRange(axis='y', enable=True)
        self.adc.setYRange(0, 255, padding=0.04)

    def update_data(
        self,
        rows: list[dict],
        events: list[dict],
        start: float,
        end: float,
        reset: bool = False,
        precomputed_series: dict | None = None,
    ) -> None:
        self.rows = rows
        self._last_span = (start, end)
        self._aggregated = bool(precomputed_series and precomputed_series.get('aggregated'))
        data = precomputed_series if precomputed_series is not None else chart_series(rows)
        self.series_data = data
        if rows:
            self.times = [r['received_at'] for r in rows]
        else:
            self.times = list(data.get('time', []))

        self.temp_curve.setData(data['time'], data['temperature'])
        self.adc_curve.setData(data['time'], data['adc'])
        self.dry_curve.setData(data['time'], data['dry'])
        self.wet_curve.setData(data['time'], data['wet'])

        has_points = bool(data['time'])
        self.empty.setVisible(not has_points)
        if not has_points:
            self.hint.setText(self.DEFAULT_HINT)
            for line in self.crosshairs:
                line.hide()
        self.empty.setPos((start + end) / 2, 25)

        has_valid_temp = any(not math.isnan(v) for v in data['temperature'])
        if has_valid_temp:
            self.temperature.enableAutoRange(axis='y', enable=True)
        elif not has_points:
            self.temperature.setYRange(15, 35)

        if reset or not has_points:
            self.temperature.setXRange(start, end, padding=0)

        for graph, item in self.markers:
            graph.removeItem(item)
        self.markers.clear()
        for event in events[:50]:
            color = '#b63b35' if event['kind'] == 'fault' else '#4c8270' if event['kind'] == 'watering' else '#b07219'
            for graph in (self.temperature, self.adc):
                item = pg.InfiniteLine(
                    pos=event['at'], angle=90, movable=False,
                    pen=pg.mkPen(color, width=1.0, style=Qt.PenStyle.DotLine),
                )
                item.setToolTip(event['message'])
                graph.addItem(item, ignoreBounds=True)
                self.markers.append((graph, item))

    def hover(self, args) -> None:
        self.hover_on(self.temperature, args)

    def hover_on(self, graph: pg.PlotWidget, args) -> None:
        if not self.times:
            return
        position = args[0]
        if not graph.getPlotItem().vb.sceneBoundingRect().contains(position):
            return
        timestamp = graph.getPlotItem().vb.mapSceneToView(position).x()
        x_range = graph.getPlotItem().vb.viewRange()[0]
        view_span = max(1.0, abs(x_range[1] - x_range[0]))
        max_snap = max(3.5, min(view_span * 0.015, 60.0))
        if self._aggregated and self.series_data.get('bucket_seconds'):
            max_snap = max(max_snap, float(self.series_data['bucket_seconds']) * 1.2)

        index = min(bisect_left(self.times, timestamp), len(self.times) - 1)
        if index and abs(self.times[index - 1] - timestamp) < abs(self.times[index] - timestamp):
            index -= 1
        nearest_t = self.times[index]

        if abs(nearest_t - timestamp) > max_snap:
            for line in self.crosshairs:
                line.setPos(timestamp)
                line.show()
            try:
                ts_label = f'{datetime.fromtimestamp(timestamp):%m-%d %H:%M:%S}'
            except (OSError, OverflowError, ValueError):
                ts_label = '—'
            self.hint.setText(f'{ts_label}  |  无有效采样（通信缺口或该时段无记录）')
            return

        for line in self.crosshairs:
            line.setPos(nearest_t)
            line.show()

        if self.rows and index < len(self.rows):
            row = self.rows[index]
            t_v, a_v = row['temperature'], row['adc_raw']
            if t_v is None and a_v is None:
                self.hint.setText(f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}  |  无有效采样（传感器无效）")
                return
            temp = '无效' if t_v is None else f'{t_v:.2f} °C'
            adc = '无效' if a_v is None else f'{a_v} ADC'
            q = row.get('quality', 'live')
            q_tag = '  [积压历史]' if q == 'backlog' else ''
            self.hint.setText(
                f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}  |  温度 {temp}  ·  土壤 {adc}  ·  "
                f"{'水泵运行' if row['pump'] else '水泵停止'}{q_tag}"
            )
        else:
            t_v = self.series_data['temperature'][index]
            a_v = self.series_data['adc'][index]
            if math.isnan(t_v) and math.isnan(a_v):
                self.hint.setText(f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}  |  无有效采样（后台聚合区间缺口）")
                return
            temp = '无效' if math.isnan(t_v) else f'{t_v:.2f} °C'
            adc = '无效' if math.isnan(a_v) else f'{a_v:.0f} ADC'
            self.hint.setText(f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}  |  温度 {temp}  ·  土壤 {adc}  [长区间聚合]")
