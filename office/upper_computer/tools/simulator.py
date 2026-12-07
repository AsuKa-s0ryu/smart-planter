"""DEMO ONLY. Send to the peer port of a virtual null-modem pair, never to a board."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import argparse
import math
import time

from protocol.frame import DEMO_FLAG, Sample, bcd, encode


def demo_sample(index: int, at: float | None = None) -> Sample:
    moment = datetime.fromtimestamp(time.time() if at is None else at)
    rtc = tuple(bcd(v) for v in (moment.second, moment.minute, moment.hour, moment.day,
                               moment.month, moment.isoweekday(), moment.year % 100))
    phase = index % 90
    pump = 22 <= phase < 27
    adc = max(35, min(220, int(108 + 39 * math.sin(index / 28) - (35 if phase >= 27 else 0))))
    temp_fault = 62 <= phase < 67
    adc_fault = 72 <= phase < 75
    return Sample(seq=index & 255, temp_raw=round((24.2 + 1.3 * math.sin(index / 50)) * 16),
                  temp_status=4 if temp_fault else 1, adc_valid=int(not adc_fault), adc_raw=adc,
                  soil=0 if adc_fault else 1 if adc >= 120 else 3 if adc <= 80 else 2,
                  rtc=rtc, mode=1, flags=DEMO_FLAG | (3 if pump else 0), auto_count=min(255, index // 90 + int(phase >= 27)),
                  pump_left=(27 - phase) * 100 if pump else 0,
                  cooldown=max(0, 600 - phase + 27) if phase >= 27 else 0,
                  seconds=5, ticks=(index * 100) & 65535,
                  nv_status=1 if phase < 8 else 0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', help='仅连接到虚拟串口对的发送端；不连接真实设备')
    parser.add_argument('--baud', type=int, default=2400)
    parser.add_argument('--frames', type=int, default=0, help='0=持续运行')
    parser.add_argument('--corrupt-every', type=int, default=0)
    parser.add_argument('--drop-every', type=int, default=0)
    parser.add_argument('--output', help='保存带演示标志的二进制帧文件')
    args = parser.parse_args()
    if not args.port and not args.output:
        parser.error('指定 --port 或 --output；GUI内置演示无需此工具')
    if args.frames < 0 or args.corrupt_every < 0 or args.drop_every < 0:
        parser.error('帧数与错误注入间隔不能为负数')
    if args.output and not args.port and args.frames == 0:
        parser.error('仅保存文件时必须指定 --frames 正整数，避免无限快速写文件')
    print('演示模式：全部帧带DEMO标志；上位机真实连接模式会拒收。')
    import serial
    connection = serial.Serial(args.port, args.baud, write_timeout=1) if args.port else None
    output = open(args.output, 'wb') if args.output else None
    try:
        index = 0
        deadline = time.monotonic()
        while not args.frames or index < args.frames:
            frame = bytearray(encode(demo_sample(index)))
            if args.corrupt_every and (index + 1) % args.corrupt_every == 0:
                frame[-1] ^= 1
            if not args.drop_every or (index + 1) % args.drop_every:
                if connection:
                    # Exercise half-packet handling too.
                    connection.write(frame[:13])
                    connection.write(frame[13:])
                if output:
                    output.write(frame)
            index += 1
            if connection:
                deadline += 1
                time.sleep(max(0, deadline - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        if connection:
            connection.close()
        if output:
            output.close()


if __name__ == '__main__':
    main()
