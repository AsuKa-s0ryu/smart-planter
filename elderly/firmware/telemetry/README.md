# Elderly V1.0.4 单向遥测扩展（保留 V1.0.3 / V1.0.2 镜像）

本目录由固定 SHA-256 的原始 V1.0.2 生成独立派生单向遥测固件；原 C 源码、控制头文件、原始 V1.0.2 HEX、历史 V1.0.3 HEX、Office 工程与两块 PCB 文件均严格只读。没有串口接收、ACK、远程泵控制、DS1302 或 24C02 事务。**尚未通过实物 HC-05 / 探头 / 按键 / 水泵验收（HARDWARE PENDING）。**

## 推荐发布镜像（V1.0.4）与历史镜像对比

| 镜像文件 | 版本 | 晶振 | 模块/PC 标称串口 | ROM | 8KB 余量 | 链接栈 | 链接 MOVX | 事件队列 |
|---|---|---:|---:|---:|---:|---|---:|---|
| `release/v104/elderly_v104_telemetry_11M0592_9600.hex` | **V1.0.4（推荐）** | 11.0592MHz | 9600 / 8N1 | 8086 B | **106 B** | `0xC8`（**56 B**） | **0** | **2 槽环形 FIFO** |
| `release/v104/elderly_v104_telemetry_12MHz_2400.hex` | **V1.0.4（推荐）** | 12MHz | 2400 / 8N1 | 8099 B | **93 B** | `0xC8`（**56 B**） | **0** | **2 槽环形 FIFO** |
| `release/elderly_v103_telemetry_11M0592_9600.hex` | V1.0.3（保留基线） | 11.0592MHz | 9600 / 8N1 | 7937 B | 255 B | `0xBE`（66 B） | 0 | 1 槽 |
| `release/elderly_v103_telemetry_12MHz_2400.hex` | V1.0.3（保留基线） | 12MHz | 2400 / 8N1 | 7950 B | 242 B | `0xBE`（66 B） | 0 | 1 槽 |

## V1.0.4 关键整改（FW-NEW-01..04 / E-06 / E-07）

1. **修复关键屏障缺陷（FW-NEW-01 [CRITICAL]）**：在 `tm_event()` 与 `tm_capture()` 中使用 `volatile u8 g;` 防止 SDCC 4.6.5 将读取 `_ticks` 前的 `g = tm_guard` 优化消除；`verify_assembly.py::audit_guard_barrier_order()` 严格校验前读指令位于 `_ticks` 之前、后校验位于 `_ticks` 之后。
2. **2 槽事件环形 FIFO（E-06）**：`tm_slot[8]` 升级为 `tm_slot[2][8]` + 1 字节紧缩队列指针 `tm_q`，在 2400bps Status+Progress 发送窗口内连续发生手动开泵与 Timer2 定时截止时，实测 `s51` 机器码仿真 `start_frames=1, stop_frames=1, lost_events=0`；满 2 槽溢出时仍准确递增 `lost_events` 且不阻塞硬限时保护。
3. **固定 RAM 与栈静态门禁加固（E-07 / FW-NEW-02）**：`verify_assembly.py` 新增解析 `.map` 链接区 `OSEG` 边界（`0x08..0x09 < 0x0B`，零重叠）及 `ljmp` 尾调用图扫描；双频 `s51` 实测最高 SP 为 `0xDA`（余 37 B）/ `0xDD`（余 34 B），整像链接 `MOVX == 0`，外部 XRAM 0 B。
4. **初始化与开机停止码修正（FW-NEW-03 / FW-NEW-04）**：`telemetry_init()` 使用原子 `now() - 100u` 初始化发送时戳；开机未浇水时 `stop_code == 0`（仅真正无归因物理停泵上报 `23`），与主机真值模型及 PC 解析器完全一致。
5. **100 万 tick 差分与原控制回归**：`tests/test_all.py`（含与 V1.0.2 的 1,000,000 tick 逐字节控制/LCD/IO 差分及 50B/s 过载洪泛测试）全部通过。

详细构建参数、RAM 分布审计与 SHA-256 见 `release/v104/BUILD_REPORT.json`。
