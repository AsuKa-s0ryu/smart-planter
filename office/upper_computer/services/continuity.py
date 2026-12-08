"""Office continuity, 16-bit tick wraparound, backlog/time-compression, and freshness tracker (O-02, O-03, C-02, C-03)."""
from __future__ import annotations

from dataclasses import dataclass

TICK_MOD = 65536
EXPECTED_STEP_TICKS = 100  # 1.00s at 10ms tick rate.
STALE_SECONDS = 3.0
WALL_JUMP_THRESHOLD = 5.0


@dataclass(frozen=True)
class Quality:
    code: str   # offline | waiting | syncing | live | backlog | continuity_anomaly | stale | wrong_product | error
    label: str
    live: bool = False


class ContinuityTracker:
    """Distinguish real-time arrival, serial backlog bursts, 16-bit tick wraparound, and short reboots."""

    def __init__(self):
        self.last_ticks: int | None = None
        self.ticks_active: bool = False
        self.last_mono: float | None = None
        self.last_wall: float | None = None
        self.last_live_mono: float | None = None
        self.confirm_needed: int = 0
        self.quality: Quality = Quality('offline', '尚未连接设备', False)

    def reset(self, code: str = 'offline', label: str = '链路中断或尚未同步') -> None:
        self.last_ticks = None
        self.ticks_active = False
        self.last_mono = None
        self.last_wall = None
        self.confirm_needed = 0
        self.quality = Quality(code, label, False)

    def observe(
        self,
        ticks: int,
        mono: float,
        wall: float,
        parser_discontinuity: bool = False,
        same_seq_changed: bool = False,
        backlog: bool = False,
    ) -> tuple[Quality, list[str]]:
        """Evaluate one valid Office frame and return (Quality, anomaly_reasons)."""
        reasons: list[str] = []
        discontinuity = parser_discontinuity
        wall_jump = False

        if self.last_mono is not None and mono - self.last_mono > STALE_SECONDS:
            discontinuity = True
            reasons.append('超过3秒没有有效数据')

        if self.last_mono is not None and self.last_wall is not None:
            dt_mono = mono - self.last_mono
            dt_wall = wall - self.last_wall
            if abs(dt_wall - dt_mono) > WALL_JUMP_THRESHOLD:
                wall_jump = True
                reasons.append('检测到电脑系统时间跳变，持续时间改用单调时钟')

        if ticks != 0:
            self.ticks_active = True
        tick_compressed = False
        if self.ticks_active and self.last_ticks is not None and self.last_mono is not None and not discontinuity:
            # 16-bit 10ms tick wraps every 655.36s; unsigned delta handles normal wrap seamlessly.
            dt_ticks = (ticks - self.last_ticks) & 0xFFFF
            dt_mono = max(0.0, mono - self.last_mono)
            # Check for impossible tick progression (short MCU reboot aliasing seq+1, or out-of-order).
            # Normal 1Hz telemetry advances ~90..350 ticks between continuous frames (allowing up to 3s).
            if dt_ticks == 0 or dt_ticks > 450:
                discontinuity = True
                reasons.append(f'设备计时间断或疑似重启（tick 差值 {dt_ticks}，无法确认连续性）')
            else:
                # Detect time compression / serial backlog even across separate reads:
                # device ticks advanced >= 80 ticks (0.8s) yet PC monotonic interval < 0.25s.
                if dt_ticks >= 80 and dt_mono < 0.25:
                    tick_compressed = True

        if same_seq_changed:
            discontinuity = True
            reasons.append('同帧序号但内容变化，疑似设备重启或乱序')

        is_backlog = backlog or tick_compressed

        self.last_ticks = ticks
        self.last_mono = mono
        self.last_wall = wall

        if is_backlog:
            # Backlogged frames are saved historically with quality='backlog', never refreshing live!
            # Require 2 consecutive non-backlog continuous real-time frames to re-confirm live.
            self.confirm_needed = 2
            self.quality = Quality('backlog', '串口积压数据到达，正在重新同步实时状态', False)
            if tick_compressed and '串口积压' not in ' '.join(reasons):
                reasons.append('串口积压或时间压缩到达，不刷新当前实时结论')
            return self.quality, reasons

        if discontinuity:
            self.confirm_needed = 0
            # Keep single real-time frame responsive when no backlog occurred, while signaling break.
            self.last_live_mono = mono
            self.quality = Quality('continuity_anomaly', '连续性重建中（已开启新分段）', True)
            return self.quality, reasons

        if self.confirm_needed > 0:
            self.confirm_needed -= 1
            if self.confirm_needed > 0:
                self.quality = Quality('syncing', '积压恢复确认中，等待连续实时帧', False)
                return self.quality, reasons

        self.last_live_mono = mono
        label = '实时接收中（已记录系统校时）' if wall_jump else '有效数据实时接收中'
        self.quality = Quality('live', label, True)
        return self.quality, reasons

    def is_expired(self, mono: float) -> bool:
        if self.last_live_mono is None:
            return True
        if not self.quality.live:
            return True
        return (mono - self.last_live_mono) > STALE_SECONDS
