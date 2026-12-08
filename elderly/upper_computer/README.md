# 安心养护｜CareBloom — Elderly Plant Care（V2.1 蓝牙按键版）

独立的 Elderly Windows 10/11 适老化桌面上位机：日光暖米色界面、大号高对比字体、温暖植物实况看板与实体按键图解，先看养护结论与下一步行动，再看温度、土壤状态、自动养护流程、提醒时间线与使用帮助。严格保留原 Elderly V1.0.2 控制与保护规则，配套推荐 **V1.0.5 Remote** 蓝牙按键与遥测固件（协议 `0x21`，内置 2 槽事件 FIFO 与原子快照屏障），绝不使用办公版的 DS1302、闹钟或 24C02 EEPROM 模型。

> **2026-12-09 更新**：按用户要求沿用 Office 已调好的同一 HC-05 模块与串口参数。新增「今日养护 → 蓝牙按键与设备设置」，覆盖 S1/S2/S3/S4 和两种长按动作。需要先烧录 V1.0.5；本次交付 HEX，不自动烧录。固件编译、主机对照、机器码及上位机验证不等于上板带载验收。完整说明见 [蓝牙按键与烧录](docs/REMOTE_CONTROL.md)。

## 运行

独立打包程序为 `CareBloom.exe`（位于最终交付目录，不提交至 Git），无需 Python、云服务或单独安装数据库。双击进入真实设备入口，未连接时首页显示「当前未知」；支持一键开启「静态无动效」模式、100%–200% 高 DPI 响应式布局、数据留存管理与本地离线诊断包导出。

源码运行：

1. 双击 `run.bat`。本机自动复用已有 `D:\Codex\venvs\smart-planter-office`；也可通过 `CAREBLOOM_PYTHON` 指向兼容Python环境。
2. 一键演示用 `run_demo.bat`。顶部始终显示“演示数据 · 非真实设备”，可选择21类场景。演示和真实历史分库。
3. 没有兼容依赖时运行 `setup.bat`：只安装requirements中所列依赖。本机已有依赖可用则不重复安装；新环境默认在D盘。

```powershell
python run.py
python run.py --demo --scenario low
python run.py --data-dir D:\CareBloom数据
```

Python 3.11或兼容版本可用；本次实际验证Python3.12.4、PySide6-Essentials6.8.3、PySerial3.5、PyQtGraph0.13.7、NumPy2.2.6。默认连接只读监测；在「今日养护」主动启用蓝牙按键后，可使用原设备按键路径操作浇水、静音、设置与软件时钟。旧版 V1.0.3/V1.0.4 仍可监测，遥控能力握手未通过时禁用按键。

## 连接真实设备

1. 核对板卡主晶振和12T设置，选用独立遥测HEX；原V1.0.2没有本协议UART发送，不能直接输出新上位机数据。
2. 蓝牙模块与 Office 共用且参数已由用户调好，本次无需重新配置。12MHz使用2400bps；新版11.0592MHz同样使用2400bps；旧版V1.0.3/V1.0.4才使用9600bps。
3. 沿用已配对的 Windows 经典 SPP 端口。烧录时隔离共用下载串口的蓝牙 TX，烧录后恢复连接。
4. 点击“连接设备”，选择或新建设备档案，扫描／手填SPP COM端口、选择速率。确认端口确实属于这块花盆后开始接收。
5. “端口已打开”只表示等待。收到有效Elderly帧并观察至少约2秒连续数据，才显示正常接收。错误Office设备会提示使用Office上位机；CRC错误另行统计。

超过3秒没有当前有效状态、串口间断或数据积压会回到当前未知，首页不继续显示绿色正常；恢复后重新同步。遥测连续性不能绝对证明隐藏的固定延迟或检测所有同形短复位，边界见[协议](docs/PROTOCOL.md)。

## 四个页面

| 页面 | 内容 |
|---|---|
| 安心首页 | 异常／整体养护结论、下一步、温度与土壤状态、自动养护阶段、最近收到的确认事件 |
| 今日养护 | 蓝牙按键、设备设置与软件时钟；检测→确认干燥→补水→等待吸收→重新检查；本轮次数、等待、分页浇水证据；展开后查看趋势 |
| 提醒记录 | 低温、高温、传感器、次数限制与通信提醒；进入、更新、解除／未知，不每秒重复新增 |
| 使用帮助 | 蓝牙和四键说明、实际参数只读、软件时钟与断电说明、折叠工程诊断、CSV导出 |

顶部记录区间支持今天、近1/6/24小时和自定义。每页最多100条，显示是否还有下一页；在后续页阅读时不被自动刷新跳回第一页。曲线有温度和ADC两个独立量纲，支持拖动／滚轮缩放及悬停，细线保留有效最小／最大值，缺失组不连均值线。干湿虚线为**当前参数参考**，不冒充历史配置。长区间超过分段预算时明确提示，原始CSV不受曲线预算限制。

界面使用系统微软雅黑系列、20px正文、至少16px次要信息和大按钮。100/125/150%下保持逻辑字号，通过重排与滚动适配。1366×768、1920×1080截图见[截图目录](docs/screenshots/)，截图元数据明确实际DPR及离屏验证范围。尚未做真实老年人可用性或NVDA屏幕阅读器验收。

## 原控制与真实性

- 温度显示1/16℃原值换算；无效／过期显示不可用。`temp_ok`、`soil_ok`、`warm_ready`、温度确认和目标均来自设备控制器，不用PC温度比较替代。
- ADC不是土壤含水率百分比。方向和阈值从设备读取，默认高值较干；没有校准时不显示真实含水率。
- 原版低温／高温30秒确认、2℃回差、2.5秒传感器新鲜度、10秒连续干燥、手动自动共同保护全部保留。
- 第3次后先等待吸收，实际retry_lock置位才显示补水限制。没有水位传感器，不能称检测到水箱缺水。
- S1手动／停止，S2短按详情／长按2秒检查确认，S3静音5分钟，S4长按2秒设置；S2不取消冷却，静音不取消保护。
- 软件时钟上电12:00:00，仅辅助参考；不访问DS1302或24C02，参数在RAM，重启恢复默认。

## 记录与时间

浇水由明确设备START／STOP事件及来源、设备tick配对，停止原因来自真实触发路径；不是根据“AUTO”字样推断手动／自动。设备tick分辨率10ms，PC收到UTC单独保存。只有同段、连续证据、来源及本次时限相符才标完整；缺一端、间断、溢出或重启时未知字段留空，不造时间。

V1.0.4 遥测固件采用 2 槽事件环形队列减少短脉冲漏报，队满时明确计丢失；无 ACK，MCU 已发不等于 PC 已收到。资源档主动发送码 1..14、22、23、32..40，保留但不主动发送 15..21；低温 / 高温 / 有效性 / 锁变化等由 PC 按有效快照观察生成提醒，并注明观察来源，不承诺捕获全部短变化。

“今日次数”仅统计本软件监测期间收到并能完整配对的事件，使用接收日期；不是全天设备总数或终身总数。统计与缺失说明一同保留。墙钟调整会分段，持续时间不取电脑墙钟差值。

默认数据位置本机为 `D:\温度计PCB\CareBloom数据`；其他电脑使用Qt每用户AppLocalDataLocation，也可用 `--data-dir` 或 `CAREBLOOM_DATA_DIR` 指定已验证可写目录。源码与EXE不依赖安装目录可写。显式目录失败时提示选择，不静默新建另一份历史。

```text
设备数据目录/
  device_profiles.json                 本地人工确认的设备档案
  profiles/<本地profile-id>/
    elderly_device.sqlite3            真实入口
  profiles/demo/
    elderly_demo.sqlite3              演示入口
```

本地profile-id不是硬件唯一ID，COM不是永久身份。档案更新有全局锁和原子写入，各库有独占写锁；数据格式版本为2，支持格式1的无损字段升级。Office数据库及其他来源／档案会被拒绝混用。

SQLite保存采样、原始值／有效性、参数与进度帧、原始wire及接收批次、设备事件、浇水与提醒。`utc`等列是UTC Unix秒；`mono`只用于当前PC会话的连续性；`uptime`是设备10ms tick。CSV为UTF-8 BOM，保留这些原始列及来源、档案、完整性；没有数据时不创建假记录。后台导出支持取消，临时文件完整写完才替换目标，取消／失败保留原CSV。

## 演示与串口模拟器

预置正常、10秒干燥、自动／手动泵、等待、湿限停止、低温确认／保护／解除、高温及高温泵、第三次等待、次数限制、S2确认、两种传感器故障、断线、重启、静音仍保护、错误产品及设置。19组状态由原版C控制核心生成855个快照，另外模拟通信中断／错产品；不是随意编造的状态组合。45秒轨迹重播会产生可见重新开始，不永久保持开泵。

可重建核对轨迹：

```powershell
python tools/generate_traces.py --build-dir D:\CareBloom验证\trace
```

外部虚拟串口模拟（需自己建立成对虚拟COM，不是实际蓝牙验收）：

```powershell
python -m tools.simulator --port COM8 --baud 2400 --scenario manual
python run.py --demo --demo-port COM9 --data-dir D:\CareBloom演示数据
```

发送器显式置DEMO标记；真实入口拒收，不能混入真实历史。

## 构建与测试

双击 `build_exe.bat`，或：

```powershell
python -m pip install -r requirements-dev.txt
python tools/build_exe.py --output D:\CareBloom交付 --work D:\CareBloom构建
python -m pytest tests -q -p no:cacheprovider
python tools/stress_check.py --samples 20000 --output D:\CareBloom验证\pressure
python tools/gui_check.py --output D:\CareBloom验证\screenshots
```

生成的独立文件名为 `CareBloom.exe`，有原创叶片几何图标。只打包应用代码与已核对演示轨迹，不包含个人数据库、虚拟环境、系统字体、缓存或密钥。

V1.0.5 固件构建与回归见 [remote/README.md](../firmware/remote/README.md)；保留旧 [telemetry/README.md](../firmware/telemetry/README.md) 供历史版本复现。新发布档为11.0592MHz/2400、12MHz/2400，两者低于8KB但未达预留512B目标；栈测试观察不是全路径证明。原V1.0.2源／HEX与PCB、全部Office文件保持不变。

最终证据与限制见 [TEST_REPORT.md](docs/TEST_REPORT.md)、[DEVELOPMENT_REPORT.md](docs/DEVELOPMENT_REPORT.md)、[Office只读复核](docs/OFFICE_REVIEW.md)。main提交与远端核对以交付记录为准，不把本地构建当成已push或实物通过。
