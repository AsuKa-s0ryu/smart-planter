"""Office hardware diagnostics and complete telemetry formatting (O-14, O-NEW-10)."""
from __future__ import annotations

from protocol.frame import Sample

TEMPERATURE = ['正在转换', '传感器正常', '未检测到传感器', '转换未完成 / 忙', 'CRC或温度范围异常']
SOIL = ['异常', '干燥', '正常', '湿润']
RTC = ['时间数据异常', '时钟已停止', '正在确认走时', '时钟正常', '时钟未走时']
EEPROM = ['有效配置', '默认配置 · 无有效保存记录', '24C02读取异常', '参数保存失败']
ALARM = ['待机', '响铃中', '静默等待']


def temp_detail(sample: Sample) -> str:
    if sample.temp_status == 1 and not sample.temp_valid:
        return '温度数值超出有效范围（-55~125 °C）'
    return TEMPERATURE[sample.temp_status]


def alarm_detail(sample: Sample) -> str:
    if not sample.alarm_on and sample.alarm_phase == 0:
        return '已关闭'
    if sample.alarm_phase == 0:
        return f'待机 · {sample.alarm_hour:02d}:{sample.alarm_minute:02d}'
    phase_name = ALARM[sample.alarm_phase]
    rem = f'{sample.phase_left // 60:02d}:{sample.phase_left % 60:02d}'
    mute_suffix = ' · 已静音' if sample.mute else ''
    return f'{phase_name} · 第{sample.alarm_round}轮 · 剩 {rem}{mute_suffix}'


def local_ui_detail(sample: Sample) -> str:
    parts = []
    parts.append('本地菜单设置中' if sample.menu_active else '主界面监测')
    if sample.mute:
        parts.append('蜂鸣器静音')
    return ' · '.join(parts)


def hardware_status(sample: Sample) -> list[tuple[str, str, str]]:
    t_text = temp_detail(sample)
    t_sev = 'ok' if sample.temp_valid else ('warn' if sample.temp_status == 0 else 'error')
    return [
        ('DS18B20', t_text, t_sev),
        ('ADC0832 · CH0', '采样正常' if sample.adc_valid else '通信校验失败', 'ok' if sample.adc_valid else 'error'),
        ('DS1302', RTC[sample.rtc_status] if sample.device_time else RTC[sample.rtc_status] + ' · 设备时间不可用',
         'ok' if sample.device_time else 'warn' if sample.rtc_status == 2 else 'error'),
        ('24C02', EEPROM[sample.nv_status], 'ok' if sample.nv_status == 0 else 'warn' if sample.nv_status == 1 else 'error'),
    ]
