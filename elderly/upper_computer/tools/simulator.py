"""Explicit DEMO source. No fake measurements enter the device database."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import time

from protocol.frame import DeviceEvent, Parameters, Progress, Status, crc8, encode

SCENARIOS = {
    "normal": "正常自动养护", "dry": "持续干燥10秒确认", "auto": "自动浇水",
    "manual": "手动浇水", "cooldown": "等待土壤吸收", "wet_stop": "达到湿限提前停泵",
    "low_confirm": "低温30秒确认", "low": "低温保护", "low_release": "低温回差解除",
    "high": "高温提醒", "high_watering": "高温提醒与正常浇水", "third_wait": "第3次补水后等待",
    "limit": "补水次数限制", "ack": "设备S2检查确认后恢复", "temp_fault": "温度传感器故障",
    "soil_fault": "土壤读取故障", "offline": "蓝牙连接中断", "reboot": "设备重启",
    "mute": "静音期间保留保护", "wrong_product": "接收到Office产品", "setup": "本地设置暂停养护",
}


def load_traces():
    return json.loads((Path(__file__).with_name("controller_traces.json")).read_text(encoding="utf-8"))


class Simulator:
    def __init__(self, scenario="normal"):
        if scenario not in SCENARIOS:
            raise ValueError("未知演示场景")
        self.scenario, self.index, self.seq = scenario, 0, 0
        self.rows = load_traces()["scenes"].get(scenario, [])

    def _encode(self, record):
        frame = encode(record, self.seq, demo=True)
        self.seq = (self.seq + 1) & 255
        return frame

    def next_batch(self):
        if self.scenario == "offline":
            return b""
        if self.scenario == "wrong_product":
            body = bytes([0x11, 36, self.seq]) + bytes(36)
            self.seq = (self.seq + 1) & 255
            return b"\xa5\x5a" + body + bytes([crc8(body)])
        # A finite checked trace restarts visibly; it never holds the pump on forever.
        if self.index >= len(self.rows):
            self.index, self.seq = 0, 0
        row_index = max(0, self.index - 3) if self.scenario == "reboot" else self.index
        row = self.rows[row_index]
        sample = Status(*row["s"])
        progress = Progress(*row["p"])
        if self.scenario == "reboot" and self.index < 3:
            sample = replace(sample, uptime=100000 + self.index * 100)
            progress = replace(progress, uptime=sample.uptime)
        data = b""
        if self.index % 10 == 0:
            data += self._encode(Parameters(uptime=sample.uptime))
        data += self._encode(sample)
        data += self._encode(progress)
        if self.scenario == "reboot" and self.index == 3:
            data += self._encode(DeviceEvent(22, 3, 0, 0, 0))
        for event in row["e"]:
            data += self._encode(DeviceEvent(*event))
        self.index += 1
        return data


def main():
    parser = argparse.ArgumentParser(description="Elderly DEMO serial sender; never a real plant measurement")
    parser.add_argument("--port", required=True, help="paired virtual serial port for software testing")
    parser.add_argument("--baud", type=int, default=2400)
    parser.add_argument("--scenario", choices=SCENARIOS, default="normal")
    args = parser.parse_args()
    import serial
    print("DEMO ONLY: simulator frames carry the demo flag; use the demo receiver source.")
    with serial.Serial(args.port, args.baud, timeout=.1) as connection:
        simulator = Simulator(args.scenario)
        while True:
            connection.write(simulator.next_batch())
            time.sleep(1)


if __name__ == "__main__":
    main()
