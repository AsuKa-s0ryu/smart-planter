# Office V2.1 / V0.2.7 蓝牙按键扩展

在原 V2.0 的监测、历史和诊断基础上新增“蓝牙按键”窗口。用户确认设备档案、连接真实 Office 并主动启用后，可执行与实体 S1—S4 相同的操作，以及通过原菜单校准小时和分钟。默认连接仍只读；不直接写水泵GPIO、不绕过原有控制判断。

必须烧录配套 `../firmware/remote/release/v027/` 固件，旧 V0.2.6 只能监测。12MHz/12T 配2400；11.0592MHz/12T 配9600。新旧 HEX 都保留。操作与伴随协议见 [REMOTE_CONTROL.md](docs/REMOTE_CONTROL.md)，资源和验证结果见 [REMOTE_DEVELOPMENT_REPORT.md](docs/REMOTE_DEVELOPMENT_REPORT.md)。

首次联调保持水泵负载断开，先对照LCD与回执验证。本次双向按键功能的实物验收以新固件烧录后的现场记录为准；此前 V0.2.6 的实际蓝牙接收不代表 V0.2.7 按键已完成实物验证。

以下为 V2.0 功能说明，其中仅单向／不发送命令的描述适用于未主动启用蓝牙按键的监测状态。

# Office 智能花盆监测台（V2.0）

Windows 本地只读监测工作站，面向办公桌植物微气候与设备遥测场景，支持实时温度 / 土壤 ADC、DESK / AUTO 模式、水泵状态拓扑与动态水流指示、DS1302 实时时钟与本地闹钟状态、历史趋势、浇水观测记录、2×2 只读参数面板及设备诊断矩阵。支持独立设备档案、长期数据留存管理、离线诊断包导出、减弱动效开关及原位原子 CSV 导出。数据保存在本地 SQLite，无需云服务或外部数据库，只服务 Office（协议 `0x11`），自动识别并拦截误连的 Elderly（协议 `0x21`）设备帧。

> **验收边界说明**：本软件（97 项自动化测试）、Office V0.2.6 遥测固件（8052 机器码与汇编门禁）及独立 EXE 均已完成可执行的软件/仿真验收；**真实 HC-05 无线联调、RXD 电平、探头与水泵带载仍需按现场清单执行（`HARDWARE_PENDING`）**。

## 直接运行

独立打包程序为 `OfficePlanterMonitor.exe`（位于对应最终交付目录，不提交至 Git）。源码目录下双击 `run.bat` 启动，`run_demo.bat` 启动独立演示。EXE 内含 Python/Qt 运行时，不要求另装 Python；支持 Windows 10 (1809+) / 11 x64。

程序会自动校验默认数据目录可写性并在只读安装目录下安全回退至用户本地数据目录；也可通过 `--data-dir D:\某目录` 或环境变量 `OFFICE_DATA_DIR` 指定独立目录。每个已确认的设备档案使用独立数据库，真实设备与演示库始终物理隔离：

- `office_device.sqlite3`：真实 Office 遥测历史（按设备档案隔离）。
- `office_demo.sqlite3`：内置演示 / 串口演示历史，始终与真实库隔离。
- 同一来源同时只允许一个监测写入窗口；后台历史查询使用真只读连接（`?mode=ro` + `query_only=ON`），异常退出后按进程存活状态安全回收写锁，绝不通过删库“恢复”。

Git 中提交源代码、文档、测试和双晶振发布 HEX（推荐 **V0.2.6**：`../firmware/telemetry/release/v026/`，保留 V0.2.5 与原版 V0.2.4）；EXE、虚拟环境、运行数据库和构建缓存不提交。

## 实物连接前先看这里

实物板卡为 **12 MHz / 12T、可拔插 HC-05（出厂多为 9600 bps）**。推荐烧录 **V0.2.6 遥测固件**（12 MHz 版 `8065 / 8192 B`，剩余 `127 B` Flash，`55 B` 栈深，已修复水泵快照竞态），其 12 MHz 构建配套模块 **2400 bps**；不可用 `TH1=0xFD` 冒称 12 MHz / 9600。原板 `EN` 接地，请先按 [HARDWARE.md](docs/HARDWARE.md) 与 [现场硬件验收清单](../../docs/phase3/HARDWARE_ACCEPTANCE.md) 完成 RXD 电平核实、离板 AT 配置回读、烧录隔离和配对验收。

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
