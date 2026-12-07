# Office 智能花盆监测台

Windows本地只读监测软件，支持实时温度/土壤ADC、DESK/AUTO、水泵状态、历史趋势、浇水观察记录、只读参数和设备诊断。数据保存在SQLite，无需云服务或数据库安装。只服务Office，不开发或修改elderly。

## 直接运行

本机已打包程序位于`dist/OfficePlanterMonitor.exe`。双击本目录`run.bat`启动，`run_demo.bat`启动独立演示。EXE内含Python/Qt运行时，不要求另装Python；目标Windows10（1809及以上）/11 x64，平台依据见[Qt6.8支持说明](https://doc.qt.io/qt-6.8/windows.html)。本次在当前Windows主机验证，未在单独Windows10虚拟机重复测试。

推荐使用BAT，运行缓存留在本目录`runtime/`、数据留在`data/`。直接双击EXE时，数据默认在EXE同级`data/`；状态栏显示实际路径。可通过`--data-dir D:\某目录`或环境变量`OFFICE_DATA_DIR`指定同一目录，升级时保留数据库。移动启动方式前核对路径，避免把不同目录误当历史丢失。

- `office_device.sqlite3`：真实Office遥测历史。
- `office_demo.sqlite3`：内置演示/串口演示历史，始终与真实库隔离。
- 同一来源同时只允许一个监测写入窗口；异常退出后按进程存活状态处理锁文件，不通过删库“恢复”。

Git中提交源代码、文档、测试和新的双晶振HEX；EXE、依赖环境、运行数据库和构建缓存不提交。克隆仓库后可以自行按下文构建EXE，或使用本机交付的dist文件。

## 实物连接前先看这里

用户板子为**12MHz / 12T、HC-05，当前9600bps，可拔插**。新遥测版12MHz必须配套模块**2400bps**；不能沿用FD重装值冒称12MHz/9600。当前RXD电平保护不清楚，工程U10.6 EN接地，须先完成[HARDWARE.md](docs/HARDWARE.md)中的电平核实、离板AT回读、烧录隔离和配对验收。

原V0.2.4没有UART遥测，直接连接旧固件只会等待有效帧。新固件位于`../firmware/telemetry/`，原源码和HEX不覆盖。11.0592MHz构建可用9600，但不要烧到实际12MHz板上。

确认后Windows配对HC-05，找到对应SPP传出COM；软件选择“真实设备”、该COM、2400，点击连接。COM打开和蓝牙配对不代表已收到数据，以有效帧增长、实时读数和最近有效时间为准。软件不会远程开泵、停泵或修改参数，参数仍用LCD与按键修改。

## 五个页面

| 页面 | 用途 |
|---|---|
| 监测总览 | 四指标、最近30分钟/1小时/6小时双曲线、设备状态、事件与最近浇水 |
| 数据趋势 | 按电脑接收时间查询，快捷区间、滚轮缩放/拖动、联动悬停、阈值和浇水/故障事件，CSV导出 |
| 浇水记录 | 手动/自动、开始与结束观测、观测持续、当时温度/ADC；区分进行中、不完整和观测区间完整 |
| 设备参数 | 当前浇水参数、ADC阈值/方向、闹钟和RTC，只读 |
| 设备诊断 | DS18B20、ADC0832、DS1302、24C02、有效帧、CRC、序号/丢帧和最后接收时间 |

温度与ADC各自纵轴，ADC不是含水率百分比。低ADC代表干燥时，原始ADC图中的阈值转换为`255−归一化阈值`。无效测量为“—”，超过3秒无有效帧则实时指标失效，曲线保留历史并在间隙断开。EEPROM默认配置是提示，不等同于读取故障。

“本轮AUTO次数”来自设备c.count，进入AUTO会清零，不作为历史总次数。1秒快照可能漏掉完整的短浇水，电脑观测区间不能冒充精确实际持续或停止原因；未知字段留空，跨丢帧/断线/程序退出的记录不完整。RTC无效时设备时间为空，电脑接收时间仍保留UTC。

历史单次查询最多10万采样（超出明确提示缩短区间），浇水列表最多1000条、事件查询最多500条、图中最近50事件。长曲线保留分桶温度/ADC极值和断点，不把采样间隙连成连续曲线。CSV按所选时间范围流式导出采样，UTF-8 BOM、UTC接收时间、来源标记、无效值空白和完整原始字段JSON。

## 源代码运行与打包

Python3.11/3.12。使用隔离环境，只安装必要依赖：PySide6-Essentials（QtWidgets/SVG所需模块）、PySerial、PyQtGraph、NumPy；测试/打包另装pytest和PyInstaller。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe run.py
.venv\Scripts\python.exe run.py --demo
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe tools\verify_originals.py
.venv\Scripts\python.exe tools\build_exe.py
```

也可运行`setup.bat`创建运行环境，`setup.bat --dev`安装构建依赖，再运行`build_exe.bat`。已有独立环境时设`OFFICE_PYTHON`为其python.exe，run/build BAT可使用。系统没有py启动器时采用上述显式python命令。

本机开发环境为`D:\Codex\venvs\smart-planter-office`，不会提交/打包venv。独立EXE可执行`OfficePlanterMonitor.exe --self-check D:\验收\check.json`：使用专用演示数据库，保存启动结果与截图后退出，不连接真实设备。

## 通信模拟器

最方便的是`run_demo.bat`；它不占用COM。测试真实串口分包时，使用**已有**的虚拟串口对，在UI选择“串口演示”接收端。工具不安装驱动、不创建虚拟COM，不向实物板发送测试数据。

```powershell
python -m tools.simulator --port COM18 --baud 2400 --frames 120
python -m tools.simulator --port COM18 --baud 2400 --frames 120 --corrupt-every 7 --drop-every 11
python -m tools.simulator --output demo_frames.bin --frames 60
```

COM18只是示例，UI应选择它的测试配对端。所有模拟帧带DEMO标志，真实设备入口拒收，不会混入真实库。仅写文件必须指定有限帧数。

## 目录与文档

`app/`入口与路径，`ui/`原生窗口，`communication/`后台收帧/异步历史导出，`protocol/`Office协议，`services/`新鲜度/事件，`database/`SQLite，`charts/`双图，`tests/`回归，`tools/`模拟/构建/验证。

- [协议与字段](docs/PROTOCOL.md)
- [硬件、HC-05与实物验收](docs/HARDWARE.md)
- [实施方案](docs/TECHNICAL_PLAN.md)
- [测试报告](docs/TEST_REPORT.md)
- [开发交付报告](docs/DEVELOPMENT_REPORT.md)
- [设计规范](DESIGN.md)

本次软件测试、机器码仿真和EXE启动验证不能替代HC-05无线、电平、实物传感器和泵干扰验收。项目不附加未经确认的第三方基础工程许可证，延续根目录SOURCES.md。
