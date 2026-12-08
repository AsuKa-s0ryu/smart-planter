"""Linked dual-axis trend charts for Office: fixes Y-lock, per-plot hover, and gap honesty (O-12, O-NEW-01, O-NEW-05)."""
from __future__ import annotations

from bisect import bisect_left
from datetime import datetime
import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
import pyqtgraph as pg

from charts.series import chart_series


class TrendCharts(QWidget):
    DEFAULT_HINT = '温度 / ADC 独立坐标    ·    虚线：干 / 湿阈值    ·    滚轮缩放，拖动平移'

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[dict] = []
        self.times: list[float] = []
        self.series_data: dict[str, list] = {}
        self.markers: list[tuple] = []
        self._aggregated = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.temperature = pg.PlotWidget(axisItems={'bottom': pg.DateAxisItem()})
        self.adc = pg.PlotWidget(axisItems={'bottom': pg.DateAxisItem()})
        self.temperature.setLabel('left', '温度', units='°C')
        self.adc.setLabel('left', '土壤原始值', units='ADC')
        self.adc.setYRange(0, 255, padding=0.03)
        self.adc.setXLink(self.temperature)
        for graph in (self.temperature, self.adc):
            graph.setBackground('#fffef9')
            graph.showGrid(x=False, y=True, alpha=0.12)
            graph.setMenuEnabled(False)
            graph.getPlotItem().hideButtons()
            graph.getAxis('left').setWidth(58)
            graph.getAxis('bottom').setHeight(26)
            for axis in ('left', 'bottom'):
                graph.getAxis(axis).setPen('#bccbbb')
                graph.getAxis(axis).setTextPen('#5e7165')
            graph.setMinimumHeight(100)
            layout.addWidget(graph, 1)

        self.temp_curve = self.temperature.plot(pen=pg.mkPen('#2e6c50', width=2), connect='finite')
        self.adc_curve = self.adc.plot(pen=pg.mkPen('#557e69', width=2), connect='finite')
        self.dry_curve = self.adc.plot(pen=pg.mkPen('#aa7826', width=1, style=Qt.PenStyle.DashLine), connect='finite')
        self.wet_curve = self.adc.plot(pen=pg.mkPen('#93aa91', width=1, style=Qt.PenStyle.DashLine), connect='finite')

        self.crosshairs = []
        for graph in (self.temperature, self.adc):
            line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('#7f9987', width=1))
            line.hide()
            graph.addItem(line, ignoreBounds=True)
            self.crosshairs.append(line)

        self.hint = QLabel(self.DEFAULT_HINT)
        self.hint.setObjectName('muted')
        layout.addWidget(self.hint)
        self.empty = pg.TextItem('暂无采样数据', color='#728476', anchor=(0.5, 0.5))
        self.temperature.addItem(self.empty)
        self.empty.setPos(0, 0)

        # Bind each PlotWidget's scene mouse event explicitly to its own graph (fixes O-NEW-05).
        self.proxies = [
            pg.SignalProxy(self.temperature.scene().sigMouseMoved, rateLimit=25,
                           slot=lambda args: self.hover_on(self.temperature, args)),
            pg.SignalProxy(self.adc.scene().sigMouseMoved, rateLimit=25,
                           slot=lambda args: self.hover_on(self.adc, args)),
        ]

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
            # Re-enable Y auto-range whenever valid temperature arrives (fixes O-NEW-01 [15,35] lock!).
            self.temperature.enableAutoRange(axis='y', enable=True)
        elif not has_points:
            self.temperature.setYRange(15, 35)

        if reset or not has_points:
            self.temperature.setXRange(start, end, padding=0)

        for graph, item in self.markers:
            graph.removeItem(item)
        self.markers.clear()
        for event in events[:50]:
            color = '#b95147' if event['kind'] == 'fault' else '#759485' if event['kind'] == 'watering' else '#c19c58'
            for graph in (self.temperature, self.adc):
                item = pg.InfiniteLine(pos=event['at'], angle=90, movable=False,
                                       pen=pg.mkPen(color, width=1, style=Qt.PenStyle.DotLine))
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
        # Never snap across large communication gaps (O-12).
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
            self.hint.setText(f'{ts_label}    无有效采样（通信缺口或该时段无记录）')
            return

        for line in self.crosshairs:
            line.setPos(nearest_t)
            line.show()

        if self.rows and index < len(self.rows):
            row = self.rows[index]
            t_v, a_v = row['temperature'], row['adc_raw']
            if t_v is None and a_v is None:
                self.hint.setText(f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}    无有效采样（传感器无效）")
                return
            temp = '无效' if t_v is None else f'{t_v:.2f} °C'
            adc = '无效' if a_v is None else f'{a_v} ADC'
            q = row.get('quality', 'live')
            q_tag = '  [积压历史]' if q == 'backlog' else ''
            self.hint.setText(
                f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}    温度 {temp}    土壤 {adc}    "
                f"{'水泵运行' if row['pump'] else '水泵停止'}{q_tag}"
            )
        else:
            t_v = self.series_data['temperature'][index]
            a_v = self.series_data['adc'][index]
            if math.isnan(t_v) and math.isnan(a_v):
                self.hint.setText(f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}    无有效采样（后台聚合区间缺口）")
                return
            temp = '无效' if math.isnan(t_v) else f'{t_v:.2f} °C'
            adc = '无效' if math.isnan(a_v) else f'{a_v:.0f} ADC'
            self.hint.setText(f"{datetime.fromtimestamp(nearest_t):%m-%d %H:%M:%S}    温度 {temp}    土壤 {adc}    [长区间聚合]")
