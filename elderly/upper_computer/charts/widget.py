"""CareBloom V3.0 warm porcelain trend charts with dual synced crosshairs, honest gaps & soft gradient fills."""
import bisect
from datetime import datetime
import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget


class TrendCharts(QWidget):
    def __init__(self, *, compact: bool = False):
        super().__init__()
        self._compact = bool(compact)
        self.series = None
        self._finite_x: list[float] = []
        self._finite_idx: list[int] = []
        self.markers = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)
        self.hint = QLabel("选择区间后可查看趋势。未记录或失联时段保持断开，不虚构曲线。")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("font-size: 13px; color: #5D6E62;")
        top_bar.addWidget(self.hint, 1)
        legend = QLabel("● 温度(℃)   ● 土壤原始ADC   -- 干湿参考")
        legend.setStyleSheet("font-size: 12px; font-weight: 600; color: #4A5F52;")
        top_bar.addWidget(legend)
        layout.addLayout(top_bar)

        self.plots = []
        self.lines = []
        self.envelopes = []
        self.cursors = []
        min_h = 112 if self._compact else 212
        plot_specs = (
            ("温度", "℃", "#2E7D56", (46, 125, 86, 26)),
            ("土壤原始ADC", "0–255", "#D47E2C", (212, 126, 44, 24)),
        )
        for name, unit, color, fill_rgba in plot_specs:
            plot = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem(orientation="bottom")}, background="#FFFDF9")
            plot.setMinimumHeight(min_h)
            plot.setLabel("left", name, units=unit, color="#33483B")
            plot.setLabel("bottom", "电脑收到时间", color="#5D6E62")
            plot.showGrid(x=True, y=True, alpha=0.11)
            plot.setMenuEnabled(False)
            plot.getPlotItem().getViewBox().setBorder(pg.mkPen("#EAE2D4", width=1))
            font = QFont("Microsoft YaHei UI")
            font.setPixelSize(12 if self._compact else 14)
            for axis in ("left", "bottom"):
                plot.getAxis(axis).setPen("#B8B2A4")
                plot.getAxis(axis).setTextPen("#4A5D50")
                plot.getAxis(axis).setTickFont(font)
            line = plot.plot(
                pen=pg.mkPen(color, width=2.4),
                connect="finite",
                symbol="o",
                symbolSize=3.5 if self._compact else 4.5,
                symbolBrush=color,
                symbolPen=None,
                fillLevel=0.0 if name == "土壤原始ADC" else None,
                fillBrush=pg.mkBrush(*fill_rgba) if name == "土壤原始ADC" else None,
            )
            envelope = pg.ErrorBarItem(pen=pg.mkPen(color, width=1))
            plot.addItem(envelope)
            cursor = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#7A8A7E", style=Qt.DotLine, width=1.2))
            plot.addItem(cursor)
            cursor.hide()
            self.plots.append(plot)
            self.lines.append(line)
            self.envelopes.append(envelope)
            self.cursors.append(cursor)
            plot.scene().sigMouseMoved.connect(lambda point, p=plot: self._hover(p, point))
            layout.addWidget(plot)

        self.cursor = self.cursors[0]
        self.plots[1].setXLink(self.plots[0])
        self.thresholds = [
            pg.InfiniteLine(
                angle=0,
                pen=pg.mkPen(color, style=Qt.DashLine, width=1.4),
                label=name + " {value:.0f}",
                labelOpts={"position": position, "color": color, "fill": "#FFFDF9"},
            )
            for name, color, position in (("干燥阈值", "#B84C35", 0.2), ("湿润阈值", "#2E6B52", 0.78))
        ]
        for line in self.thresholds:
            threshold_font = QFont("Microsoft YaHei UI")
            threshold_font.setPixelSize(12 if self._compact else 14)
            line.label.setFont(threshold_font)
            line.setToolTip("当前设备阈值投影到原始ADC坐标；不是历史配置或含水率百分比。")
            self.plots[1].addItem(line)
            line.hide()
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
            plot.setLabel("bottom", text, color="#5D6E62")

    def clear(self):
        self.series = None
        self._finite_x.clear()
        self._finite_idx.clear()
        for line, envelope, cursor in zip(self.lines, self.envelopes, self.cursors):
            line.setData([], [])
            envelope.setData(x=np.array([]), y=np.array([]), top=np.array([]), bottom=np.array([]))
            cursor.hide()
        for plot, marker in self.markers:
            plot.removeItem(marker)
        self.markers.clear()
        for threshold in self.thresholds:
            threshold.hide()
        self.hint.setText("该来源或设备尚无可显示的历史数据（未记录真实数据时不绘制曲线）。")

    def show_series(self, series, *, parameters=None, events=()):
        self.clear()
        self.series = series
        pairs = sorted((t, i) for i, t in enumerate(series.x) if math.isfinite(t))
        self._finite_x = [p[0] for p in pairs]
        self._finite_idx = [p[1] for p in pairs]

        x = np.asarray(series.x)
        for i, (values, minimum, maximum) in enumerate(
            ((series.temperature, series.tmin, series.tmax), (series.adc, series.amin, series.amax))
        ):
            y, lo, hi = np.asarray(values), np.asarray(minimum), np.asarray(maximum)
            self.lines[i].setData(x, y)
            center = (lo + hi) / 2
            self.envelopes[i].setData(x=x, y=center, top=hi - center, bottom=center - lo, beam=0)
        if parameters:
            for line, value in zip(self.thresholds, parameters.raw_thresholds):
                line.setValue(value)
                line.label.setText(line.label.format.format(value=value))
                line.show()
        self.hint.setText(
            series.notice + (" 干／湿虚线为当前设备参数参考，不代表历史配置。" if parameters else " 当前阈值尚未读取。")
        )
        self.plots[1].setYRange(0, 255, padding=0.03)
        if self._finite_x:
            self.plots[0].setXRange(self._finite_x[0], self._finite_x[-1] + 1, padding=0.02)
        for event in list(events)[:100]:
            if event["code"] not in {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 19, 20, 21, 23}:
                continue
            color = "#2E6B52" if event["code"] <= 5 else "#C4533B"
            for plot in self.plots:
                marker = pg.InfiniteLine(event["utc"], angle=90, pen=pg.mkPen(color, style=Qt.DotLine))
                marker.setToolTip(event["title"] + "（电脑收到时间）")
                plot.addItem(marker)
                self.markers.append((plot, marker))

    def _hover(self, plot, point):
        if not self.series or not self._finite_x or not plot.sceneBoundingRect().contains(point):
            return
        coordinate = plot.getViewBox().mapSceneToView(point).x()
        pos = bisect.bisect_left(self._finite_x, coordinate)
        best = None
        for cand in (pos - 1, pos):
            if 0 <= cand < len(self._finite_x):
                dist = abs(self._finite_x[cand] - coordinate)
                if best is None or dist < best[0]:
                    best = (dist, self._finite_idx[cand])
        if best is None:
            return
        dist, index = best
        max_snap = max(3.0, self.series.bucket_seconds * 1.5)
        if dist > max_snap:
            for cursor in self.cursors:
                cursor.hide()
            plot.setToolTip("此时间点处于失联／未监测间隙，无有效采样。")
            return
        for cursor in self.cursors:
            cursor.setValue(self.series.x[index])
            cursor.show()
        from ui.components import local_time
        t, a = self.series.temperature[index], self.series.adc[index]
        temperature = (
            f"本组含缺失；有效范围 {self.series.tmin[index]:g}～{self.series.tmax[index]:g}℃"
            if not math.isfinite(t) and math.isfinite(self.series.tmin[index]) else
            "无效／缺失" if not math.isfinite(t) else f"{t:.2f}℃"
        )
        adc = (
            f"本组含缺失；有效范围 {self.series.amin[index]:g}～{self.series.amax[index]:g}"
            if not math.isfinite(a) and math.isfinite(self.series.amin[index]) else
            "无效／缺失" if not math.isfinite(a) else f"{a:.1f}"
        )
        plot.setToolTip(
            f"{local_time(self.series.x[index])}附近分组均值\n"
            f"温度 {temperature}；原始ADC {adc}\n"
            f"组宽约{self.series.bucket_seconds:g}秒；最小／最大值见细线。"
        )
