from __future__ import annotations

from bisect import bisect_left
from datetime import datetime
import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
import pyqtgraph as pg

from charts.series import chart_series


class TrendCharts(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.times = []
        self.markers = []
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
        self.hint = QLabel('温度 / ADC 独立坐标    ·    虚线：干 / 湿阈值    ·    滚轮缩放，拖动平移')
        self.hint.setObjectName('muted')
        layout.addWidget(self.hint)
        self.empty = pg.TextItem('暂无采样数据', color='#728476', anchor=(0.5, 0.5))
        self.temperature.addItem(self.empty)
        self.empty.setPos(0, 0)
        self.proxies = [pg.SignalProxy(g.scene().sigMouseMoved, rateLimit=25, slot=self.hover) for g in (self.temperature, self.adc)]

    def update_data(self, rows: list[dict], events: list[dict], start: float, end: float, reset: bool = False) -> None:
        self.rows, self.times = rows, [r['received_at'] for r in rows]
        data = chart_series(rows)
        self.temp_curve.setData(data['time'], data['temperature'])
        self.adc_curve.setData(data['time'], data['adc'])
        self.dry_curve.setData(data['time'], data['dry'])
        self.wet_curve.setData(data['time'], data['wet'])
        self.empty.setVisible(not rows)
        if not rows:
            self.hint.setText('温度 / ADC 独立坐标    ·    虚线：干 / 湿阈值    ·    滚轮缩放，拖动平移')
            for line in self.crosshairs:
                line.hide()
        self.empty.setPos((start + end) / 2, 25)
        if reset or not rows:
            self.temperature.setXRange(start, end, padding=0)
            if not rows:
                self.temperature.setYRange(15, 35)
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
        if not self.rows:
            return
        position = args[0]
        graph = next((g for g in (self.temperature, self.adc) if g.sceneBoundingRect().contains(position)), None)
        if graph is None:
            return
        timestamp = graph.getPlotItem().vb.mapSceneToView(position).x()
        index = min(bisect_left(self.times, timestamp), len(self.times) - 1)
        if index and abs(self.times[index - 1] - timestamp) < abs(self.times[index] - timestamp):
            index -= 1
        row = self.rows[index]
        for line in self.crosshairs:
            line.setPos(row['received_at'])
            line.show()
        temp = '无效' if row['temperature'] is None else f"{row['temperature']:.2f} °C"
        adc = '无效' if row['adc_raw'] is None else f"{row['adc_raw']} ADC"
        self.hint.setText(f"{datetime.fromtimestamp(row['received_at']):%m-%d %H:%M:%S}    温度 {temp}    土壤 {adc}    {'水泵运行' if row['pump'] else '水泵停止'}")
