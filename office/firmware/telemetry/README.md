# Office V0.2.6 单向遥测扩展（保留 V0.2.5 / V0.2.4 镜像）

在原始 V0.2.4 基础上提供只读 UART 遥测扩展，不接收 PC 远程控制命令，不修改任何原始固件、控制头文件、EEPROM 格式、PCB 或已发布历史 HEX。**尚未通过实物 HC-05 无线与电路板联调验收（HARDWARE PENDING）。**

## 推荐发布镜像（V0.2.6）与历史镜像对比

| 镜像文件 | 版本 | 主晶振 / 12T | 模块 UART 设置 | 代码区 | 8KB 余量 | 链接栈 | 实测最深 SP（含 `nv_save`） |
|---|---|---|---:|---:|---:|---:|---:|
| `release/v026/office_v26_telemetry_11M0592_9600.hex` | **V0.2.6（推荐）** | 11.0592MHz | 9600 / 8N1 | 8052 B | **140 B** | `0xC9`（**55 B**） | `0xDE`（余 33 B） |
| `release/v026/office_v26_telemetry_12MHz_2400.hex` | **V0.2.6（推荐）** | 12MHz | 2400 / 8N1 | 8065 B | **127 B** | `0xC9`（**55 B**） | `0xDF`（余 32 B） |
| `release/office_v25_telemetry_11M0592_9600.hex` | V0.2.5（保留基线） | 11.0592MHz | 9600 / 8N1 | 8177 B | 15 B | `0xDE`（34 B） | `0xF3` |
| `release/office_v25_telemetry_12MHz_2400.hex` | V0.2.5（保留基线） | 12MHz | 2400 / 8N1 | 8190 B | 2 B | `0xDE`（34 B） | `0xF3` |

## V0.2.6 关键整改（O-05 / O-06 / FW-NEW-05 / FW-NEW-06）

1. **消除 `PUMP` / `pump_left` 快照竞态（O-05）**：`telemetry.h` 采用无锁 3 次有界重读（先读 `PUMP` → 读 `pump_left` → 重读 `PUMP` + `pump_left` 一致校验），零 `EA` 屏蔽，消除 Timer0 硬截止期间的 TOCTOU 撕裂；已由主机 4 边界抢占注入测试与 SDCC 汇编门禁（`pump_reads=2, pump_left_byte_loads=4, ea_untouched=True`）双重验证。
2. **Flash 与栈空间深度优化（O-06）**：引入零字节 `runtime.s`（强制 `XSEG/PSEG/XISEG/XINIT == 0`）、`--norestartseqatomics --opt-code-size`、结构精简及安全复用 `0x0B..0x1F`（链接门禁严格断言 `OSEG` 止于 `0x0B` 之前且 `.mem` `0x0B..0x1F` 全为空闲）。12MHz 余量由 2 B 提升至 **127 B**，可用栈由 34 B 提升至 **55 B**，0 B 外部 XRAM，遥测代码 0 条 `MOVX`。
3. **深栈哨兵实测（FW-NEW-05 / FW-NEW-06）**：uCsim `s51` 覆盖 `nv_save` 写 EEPROM + UART 轮询 + Timer0 截止复合路径，实测最高 SP 为 `0xDE` / `0xDF`，栈顶哨兵 `0xF8..0xFF` 完好无损；仿真补丁迁至 `0x3000` 远离 8KB 代码边界。
4. **原始控制 100% 保持**：同一工具链下 56 个 V0.2.4 原始函数符号汇编逐项一致，`test_office_v21.c` 与 `test_nv_v23.c` 全部通过。

## 硬件提醒

用户实体板为 12MHz / HC-05（当前 9600 / RXD 保护待确认），烧录 12MHz 2400bps 镜像前请按硬件验收清单确认 RXD 电平保护、离板 AT 配置并回读 2400bps。详细构建与 SHA-256 记录见 `release/v026/BUILD_REPORT.json`。
