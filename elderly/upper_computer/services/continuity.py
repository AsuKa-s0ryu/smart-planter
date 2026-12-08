"""Conservative source-time continuity, distinct from absolute link latency."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Quality:
    key: str
    label: str
    live: bool = False
    restarted: bool = False
    boundary: bool = False


class Continuity:
    def __init__(self):
        self.reset()

    def reset(self):
        self.tick = self.mono = None
        self.good = 0
        self.good_tick = self.good_mono = None
        self.quality = Quality("syncing", "等待设备数据并检查连续性")

    def observe(self, tick, mono, *, backlog=False, discontinuity=False):
        restarted = False
        reason = None
        if self.tick is not None:
            dt = ((tick - self.tick) & 0xFFFFFFFF) / 100
            elapsed = mono - self.mono
            if dt > 0x7FFFFFFF / 100:
                restarted, reason = True, "设备运行时间回退，已重新分段"
            elif elapsed < 0 or elapsed > 3:
                reason = "接收出现间断，重新检查数据连续性"
            elif dt <= 0 or abs(dt - elapsed) > max(.75, elapsed * .15):
                reason = "设备与接收时序不一致，正在重新同步"
        if discontinuity:
            reason = "数据帧序号跳变，正在重新同步"
        if backlog:
            reason = "收到积压数据，正在等待连续的新数据"
        if not reason and self.good_tick is not None:
            source_span = ((tick - self.good_tick) & 0xFFFFFFFF) / 100
            arrival_span = mono - self.good_mono
            if abs(source_span - arrival_span) > max(.75, arrival_span * .15):
                reason = "连续数据的设备时间被压缩或拉长，正在重新同步"
        if reason:
            self.good = 0
            self.good_tick = self.good_mono = None
            self.quality = Quality("restart" if restarted else "backlog" if backlog else "syncing", reason, restarted=restarted, boundary=True)
        else:
            if self.good_tick is None:
                self.good_tick, self.good_mono = tick, mono
            self.good += 1
            self.quality = Quality("live", "设备已连接，数据正常接收", True) if self.good >= 3 and mono - self.good_mono >= 2 else Quality("syncing", "正在检查连续的新数据（至少2秒）")
        self.tick, self.mono = tick, mono
        return self.quality

    def expired(self, mono):
        return self.mono is None or mono - self.mono > 3
