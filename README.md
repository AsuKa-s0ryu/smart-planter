# 智能花盆：办公桌版与老年人版

基于 STC89C52 的两个独立应用版本。硬件工程采用嘉立创EDA专业版 `.epro2` 格式，固件采用 SDCC/mcs51。

| 项目 | 办公桌版 office | 老年人版 elderly（安心养护｜CareBloom） |
|---|---|---|
| 原始稳定固件（零修改保留） | V0.2.4 (`office/firmware/`) | V1.0.2 (`elderly/firmware/`，源码文件名沿用 v10) |
| 推荐蓝牙遥测固件 | **V0.2.6**（协议 `0x11`，`office/firmware/telemetry/release/v026/`） | **V1.0.6 三秒蓝牙按键版**（协议 `0x21` + `C7/D7`，`elderly/firmware/remote_3s/release/v106/`） |
| 桌面上位机 | **Office 智能花盆监测台 V2.0** (`office/upper_computer/`) | **安心养护｜CareBloom V2.1** (`elderly/upper_computer/`) |
| 主要定位 | 办公桌面精密植物监测、时钟、本地闹钟与历史趋势 | 居家适老化大字陪伴、默认自动养护、一键手动浇水与温度提醒 |
| 独立时钟 | DS1302 | 原理图中已删除，使用单片机软件计时 |
| 参数存储 | 24C02 EEPROM | 原理图中已删除，参数在 RAM 中，重启恢复默认值 |
| 老年人版删除模块的决定 | 不适用于此版 | 仅适用于此版 |

## 目录

- `office/hardware/`：办公版确定硬件工程（受保护只读）。
- `office/firmware/`：办公版原版 V0.2.4 与 `telemetry/` 遥测固件（推荐 V0.2.6，保留 V0.2.5）。
- `office/upper_computer/`：Office 智能花盆监测台 V2.0（PySide6 独立 Windows 上位机）。
- `elderly/hardware/`：老年人版 FINAL 硬件工程（受保护只读）。
- `elderly/firmware/`：保留老年人版原版与历史遥测固件；推荐 `remote_3s/` V1.0.6（默认/上限3秒）。
- `elderly/upper_computer/`：安心养护｜CareBloom V2.0（PySide6 适老化独立 Windows 上位机）。
- `docs/`：硬件状态、文件来源校验与 `docs/phase3/` 完整技术整改、视觉复审、固件资源及现场验收文档。

硬件工程按用户确认的归属存放。办公版原工程内部仍沿用“老年版本”的历史标题，该标题不作为区分两个产品的依据；原工程字节未改动，原始文件名与SHA-256见 `docs/source_manifest.json`。

## 烧录

先确认主晶振 Y1 的实际频率；11.0592MHz与12MHz的HEX不可混用，两个版本均要求12T。下载时隔离与下载口共用串口的蓝牙TX。

老年人版11.0592MHz示例，在本仓库根目录执行，串口按实际修改：

```bash
stcgal -p /dev/ttyUSB0 -b 9600 -o cpu_6t_enabled=false elderly/firmware/elderly_v10_11M0592.hex
```

办公室版示例：

```bash
stcgal -p /dev/ttyUSB0 -b 9600 -o cpu_6t_enabled=false office/firmware/office_v24_11M0592.hex
```

命令等待连接后，给板子断电再上电。其余晶振版本、按键和参数见各自固件目录的README。

## 老年人版默认功能

- V1.0.6 默认自动浇水，单次默认3秒、最多3秒，设置范围1–3秒；每次停泵后等待10分钟。湿度达标或保护触发时提前停泵。
- S1手动浇水／停止；自动与手动共用温度、限时与等待保护。
- 低温≤12°C持续30秒后保护并停泵；≥14°C持续30秒后解除。
- 高温≥32°C持续30秒后提醒；≤30°C持续30秒后解除。高温本身不额外触发浇水。
- 状态灯正常常亮，浇水约每秒闪一次，异常约每秒闪五次；静音不取消异常灯光。
- 不访问DS1302和24C02。软件时钟上电从12:00开始；时间和参数断电不保留。
- 土壤阈值、ADC方向和水泵出水量需按实物调整。板上没有水位传感器，不能把补水次数限制称为缺水检测。

## 工程状态

老年人版 FINAL 工程中的最新原理图已移除时钟和存储模块，但工程的PCB文档仍包含U7、U8、BT1、X1封装记录；三个旧专用上拉电阻也仍有记录。上传保留用户提供的原工程，不宣称PCB已同步完成或通过DRC。详见 `docs/hardware_status.md`。

代码编译与控制逻辑测试不等于实物验收。器件时序、土壤校准、水泵供电与实际出水量仍需上板确认。

## 编译与测试

安装 SDCC、packihx、GCC、Python3；老年人版机器码冒烟测试还需要uCsim的 `s51`。

```bash
cd office/firmware
./build.sh
./test.sh
```

```bash
cd elderly/firmware
./test.sh
```

固件当前使用SDCC；不承诺源码可直接由Keil C51编译。生成的中间文件排除在Git跟踪之外，两个频率的HEX作为交付固件保留。

本仓库用于个人项目归档。第三方基础工程来源说明见 `SOURCES.md`；未擅自为第三方资料指定开源许可证。

## Elderly 蓝牙按键（2026-12-09）

推荐独立 [V1.0.6 三秒 HEX 与固件源码](elderly/firmware/remote_3s/README.md)，保留旧版。自动和手动单次默认3秒且不能设置超过3秒；需用户烧录后生效。CareBloom 支持 S1 浇水/停止、S2 详情及长按检查恢复、S3 静音、S4 长按设置和菜单四键。默认关闭，设备能力回执通过后使用；按键继续遵守原有保护。沿用用户已经调好的 Office 蓝牙模块参数。详见 [使用与验证说明](elderly/upper_computer/docs/REMOTE_CONTROL.md)。
