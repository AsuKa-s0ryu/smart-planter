import bisect
from datetime import datetime
import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class TrendCharts(QWidget):
    def __init__(self):
        super().__init__()
        self.series = None
        self.markers = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.hint = QLabel("选择区间后可查看趋势。曲线不跨无效或失联区间连线。")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.plots = []
        self.lines = []
        self.envelopes = []
        for name, unit, color in (("温度", "℃", "#356349"), ("土壤原始ADC", "0–255", "#8A5B20")):
            plot = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem(orientation="bottom")}, background="#FFFDF6")
            plot.setMinimumHeight(255)
            plot.setLabel("left", name, units=unit, color="#24392E")
            plot.setLabel("bottom", "电脑收到时间", color="#24392E")
            plot.showGrid(x=True, y=True, alpha=.12)
            plot.setMenuEnabled(False)
            font = QFont("Microsoft YaHei UI")
            font.setPixelSize(16)
            for axis in ("left", "bottom"):
                plot.getAxis(axis).setPen("#56675A")
                plot.getAxis(axis).setTextPen("#24392E")
                plot.getAxis(axis).setTickFont(font)
            line = plot.plot(pen=pg.mkPen(color, width=2), connect="finite", symbol="o", symbolSize=4,
                             symbolBrush=color, symbolPen=None)
            envelope = pg.ErrorBarItem(pen=pg.mkPen(color, width=1))
            plot.addItem(envelope)
            self.plots.append(plot)
            self.lines.append(line)
            self.envelopes.append(envelope)
            plot.scene().sigMouseMoved.connect(lambda point, p=plot: self._hover(p, point))
            layout.addWidget(plot)
        self.plots[1].setXLink(self.plots[0])
        self.thresholds = [pg.InfiniteLine(angle=0, pen=pg.mkPen(color, style=Qt.DashLine),
                            label=name + " {value:.0f}",
                            labelOpts={"position": position, "color": color, "fill": "#FFFDF6"})
                           for name, color, position in (("干燥阈值", "#A94D36", .2), ("湿润阈值", "#356349", .75))]
        for line in self.thresholds:
            threshold_font = QFont("Microsoft YaHei UI")
            threshold_font.setPixelSize(16)
            line.label.setFont(threshold_font)
            line.setToolTip("当前设备阈值投影到原始ADC坐标；不是历史配置或含水率百分比。")
            self.plots[1].addItem(line)
            line.hide()
        self.cursor = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#56675A", style=Qt.DotLine))
        self.plots[0].addItem(self.cursor)
        self.cursor.hide()
        self.plots[0].getViewBox().sigXRangeChanged.connect(self._time_context)

    def _time_context(self, viewbox, span):
        if self.series is None:
            return
        try:
            start, end = (datetime.fromtimestamp(float(value)).astimezone() for value in span)
        except (ValueError, OSError, OverflowError):
            return
        text = f"电脑收到时间 · {start:%m-%d %H:%M:%S}～{end:%H:%M:%S}（本地）"
        if start.date() != end.date():
            text = f"电脑收到时间 · {start:%m-%d %H:%M}～{end:%m-%d %H:%M}（本地）"
        for plot in self.plots:
            plot.setLabel("bottom", text, color="#24392E")

    def clear(self):
        self.series = None
        for line, envelope in zip(self.lines, self.envelopes):
            line.setData([], [])
            envelope.setData(x=np.array([]), y=np.array([]), top=np.array([]), bottom=np.array([]))
        for plot, marker in self.markers:
            plot.removeItem(marker)
        self.markers.clear()
        for threshold in self.thresholds:
            threshold.hide()
        self.cursor.hide()
        self.hint.setText("该来源或设备尚无可显示的历史数据。")

    def show_series(self, series, *, parameters=None, events=()):
        self.clear()
        self.series = series
        x = np.asarray(series.x)
        for i, (values, minimum, maximum) in enumerate(((series.temperature, series.tmin, series.tmax), (series.adc, series.amin, series.amax))):
            y, lo, hi = np.asarray(values), np.asarray(minimum), np.asarray(maximum)
            self.lines[i].setData(x, y)
            center = (lo + hi) / 2
            self.envelopes[i].setData(x=x, y=center, top=hi - center, bottom=center - lo, beam=0)
        if parameters:
            for line, value in zip(self.thresholds, parameters.raw_thresholds):
                line.setValue(value)
                # InfLineLabel.valueChanged deliberately skips hidden labels.
                # The trend section is initially folded, so bind text now too.
                line.label.setText(line.label.format.format(value=value))
                line.show()
        self.hint.setText(series.notice + (" 干／湿虚线为当前设备参数参考，不代表历史配置。" if parameters else " 当前阈值尚未读取。"))
        self.plots[1].setYRange(0, 255, padding=.03)
        finite = [v for v in series.x if math.isfinite(v)]
        if finite:
            self.plots[0].setXRange(min(finite), max(finite) + 1, padding=.02)
        # Bounded marker count is separate from the finite graph point budget.
        for event in list(events)[:100]:
            if event["code"] not in {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 19, 20, 21}:
                continue
            color = "#356349" if event["code"] <= 5 else "#A94D36"
            for plot in self.plots:
                marker = pg.InfiniteLine(event["utc"], angle=90, pen=pg.mkPen(color, style=Qt.DotLine))
                marker.setToolTip(event["title"] + "（电脑收到时间）")
                plot.addItem(marker)
                self.markers.append((plot, marker))

    def _hover(self, plot, point):
        if not self.series or not plot.sceneBoundingRect().contains(point):
            return
        coordinate = plot.getViewBox().mapSceneToView(point).x()
        candidates = [(abs(t - coordinate), i) for i, t in enumerate(self.series.x) if math.isfinite(t)]
        if not candidates:
            return
        _, index = min(candidates)
        self.cursor.setValue(self.series.x[index])
        self.cursor.show()
        from ui.components import local_time
        t, a = self.series.temperature[index], self.series.adc[index]
        temperature = (f"本组含缺失；有效范围 {self.series.tmin[index]:g}～{self.series.tmax[index]:g}℃"
                       if not math.isfinite(t) and math.isfinite(self.series.tmin[index]) else
                       "无效／缺失" if not math.isfinite(t) else f"{t:.2f}℃")
        adc = "无效／缺失" if not math.isfinite(a) else f"{a:.1f}"
        plot.setToolTip(f"{local_time(self.series.x[index])}附近分组均值\n温度 {temperature}；原始ADC {adc}\n组宽约{self.series.bucket_seconds:g}秒；最小／最大值见细线。")
