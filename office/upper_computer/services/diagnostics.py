from protocol.frame import Sample

TEMPERATURE = ['正在转换', '传感器正常', '未检测到传感器', '转换未完成 / 忙', 'CRC或温度范围异常']
SOIL = ['异常', '干燥', '正常', '湿润']
RTC = ['时间数据异常', '时钟已停止', '正在确认走时', '时钟正常', '时钟未走时']
EEPROM = ['有效配置', '默认配置 · 无有效保存记录', '24C02读取异常', '参数保存失败']
ALARM = ['待机', '响铃', '静默等待']


def hardware_status(sample: Sample) -> list[tuple[str, str, str]]:
    return [
        ('DS18B20', TEMPERATURE[sample.temp_status], 'ok' if sample.temp_valid else 'warn' if sample.temp_status == 0 else 'error'),
        ('ADC0832 · CH0', '采样正常' if sample.adc_valid else '通信校验失败', 'ok' if sample.adc_valid else 'error'),
        ('DS1302', RTC[sample.rtc_status] if sample.device_time else RTC[sample.rtc_status] + ' · 设备时间不可用',
         'ok' if sample.device_time else 'warn' if sample.rtc_status == 2 else 'error'),
        ('24C02', EEPROM[sample.nv_status], 'ok' if sample.nv_status == 0 else 'warn' if sample.nv_status == 1 else 'error'),
    ]
