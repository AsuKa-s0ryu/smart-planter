# Smart Planter 8052 遥测固件资源与机器码审计报告

> 编译器：SDCC 4.6.5 `#17356` (`-mmcs51 --model-small --opt-code-size --iram-size 256 --code-size 8192`)  
> 仿真器：uCsim `s51` (C52 目标)  
> 保护基线：原始稳定固件 **Office V0.2.4** 与 **Elderly V1.0.2**（源码与 HEX）保持零修改；此前发布的 **V0.2.5** 与 **V1.0.3** 遥测 HEX 完整保留用于回退对比。

---

## 一、双产品固件版本演进与资源对比（STC89C52: 8192 B Flash / 256 B IRAM / 0 B XRAM）

### 1.1 Office 办公版（协议 `0x11`，单向 `SCON=0x40, REN=0`）

| 指标 | 原版 V0.2.4（无遥测） | V0.2.5（整改前遥测） | **V0.2.6（本次推荐发布）** | 变化与风险说明 |
| :--- | :---: | :---: | :---: | :--- |
| 11.0592 MHz / 9600bps Flash | 7708 B (余 484 B) | 8177 B (余 15 B) | **8052 B (余 140 B)** | 释放 **+125 B** Flash 余量，彻底脱离 15 B 悬崖 |
| 12 MHz / 2400bps Flash | 7721 B (余 471 B) | 8190 B (余 2 B) | **8065 B (余 127 B)** | 释放 **+125 B** Flash 余量，彻底脱离 2 B 悬崖 |
| 内部栈起始 (`SSEG`) / 可用栈深 | `0xB5` / 75 B | `0xDE` / 34 B | **`0xC9` / 55 B** | 栈可用空间提升 **+21 B** (+61.8%) |
| `nv_save`+UART+停泵复合路径最高 SP | — | 未覆盖（原估仅余 ~4 B） | **`0xDE` (11.0592M) / `0xDF` (12M)** | 实测仍余 **33 B / 32 B** 栈哨兵完好 |
| 外部 RAM (`XSEG/XISEG/PSEG`) | 0 B | 0 B | **0 B** | 零外部 RAM 依赖 |
| 遥测路径 `MOVX` 指令数 | 0 | 0 | **0** | 仅原版泛型指针辅助保留且不涉遥测 |
| `OSEG` 边界 vs `tm_state` | `0x08..0x0A` (3 B) | `0x08..0x0A` | `0x08..0x0A` vs `0x0B..0x1F` | `.map` 自动门禁零重叠 |
| O-05 `pump_left`/物理 `PUMP` 快照一致 | — | 存在 Timer0 截止竞态 | **无锁 3 次有界重读，零 `EA` 修改** | 4 边界抢占注入 + 汇编双读门禁 (`ea_untouched=true`) PASS |
| 保留原始函数数 | — | — | **56 / 56 函数字节/语义零修改** | 仅 3 处可逆观测挂钩 |

### 1.2 安心养护｜CareBloom 老年人版（协议 `0x21`，单向 `SCON=0x40, REN=0`）

| 指标 | 原版 V1.0.2（无遥测） | V1.0.3（整改前遥测） | **V1.0.4（本次推荐发布）** | 变化与风险说明 |
| :--- | :---: | :---: | :---: | :--- |
| 11.0592 MHz / 9600bps Flash | 5760 B (余 2432 B) | 7937 B (余 255 B) | **8086 B (余 106 B)** | 纳入 2 槽事件 FIFO 与 `volatile` 屏障后稳定低于 8192 B |
| 12 MHz / 2400bps Flash | 5773 B (余 2419 B) | 7950 B (余 242 B) | **8099 B (余 93 B)** | 稳定低于 8192 B（注：低于 8 KB 硬线，未达 7680 B 理想预留线，已如实标明） |
| 内部栈起始 (`SSEG`) / 可用栈深 | `0x92` / 110 B | `0xBE` / 66 B | **`0xC8` / 56 B** | 2 槽 FIFO 新增 10 B `ISEG` 后仍保留 56 B 栈深 |
| `s51` 仿真观测最高 SP / 剩余哨兵 | — | — | **`0xDA` (余 37 B) / `0xDD` (余 34 B)** | 已含 `ljmp` 尾调用追踪与启动/ISR 压栈审计 |
| 外部 RAM (`XSEG/XISEG/PSEG`) | 0 B | 0 B | **0 B** | 零外部 RAM 依赖 |
| 整个链接映像 `MOVX` 指令数 | 8 (泛型指针库) | 0 | **0** | 整像零 `MOVX` |
| `OSEG` 边界 vs 保留态 `0x0B..0x1F` | `0x08..0x0A` | 未查链接库 `OSEG` | **`0x08..0x09` (2 B)，距 `0x0B` 留 1 B** | `.map` 链接后自动门禁验证零重叠 |
| `FW-NEW-01` 原子屏障 (`tm_guard`) | — | SDCC 优化消除了读屏障 | **`volatile u8 g;` + 汇编次序门禁** | `pre_guard < first_tick < post_guard` 逐条汇编审计 PASS |
| E-06 短脉冲事件缓存 | — | 仅单槽，易丢配对 STOP | **2 槽环形 FIFO (`tm_slot[2][8]`)** | `s51` 实测 `START + Timer2 截止`: `start=1,stop=1,lost=0`；满槽准确记 `lost=1` |
| 控制/UI/ISR 行为一致性 | — | — | **1,000,000 tick 差分零差异** | 每个状态字节、泵/LED/蜂鸣器与 LCD 逐拍一致 |

---

## 二、关键固件安全缺陷修复说明

1. **`FW-NEW-01`（CRITICAL，Elderly `telemetry.h`）**：原 V1.0.3 的 `tm_event()` 中局部变量 `g = tm_guard` 被 SDCC 4.6.5 寄存器优化消除，导致与 `timer2_isr` 之间失去并发更新屏障。V1.0.4 改为 `volatile u8 g` 并在 `verify_assembly.py` 中新增 `audit_guard_barrier_order()`，硬性检查汇编输出中 `pre_guard_line_idx < first_tick_idx < post_guard_line_idx`，彻底杜绝编译器静默回退。
2. **`O-05`（P1，Office `telemetry.h`）**：原 V0.2.5 读取 `pump_left` 与 `PUMP` 存在与 Timer0 截止中断的撕裂竞态。V0.2.6 采用无锁 3 次有界重读策略（读取 `PUMP` 与 `pump_left` 高低字节并校验稳定），全程不关闭 `EA`，既保证了 0 微秒新增关中断抖动，又通过了 4 边界抢占测试与汇编检查。
3. **`FW-NEW-04`（Elderly 开机 `stop_code`）**：V1.0.4 修复了开机未曾浇水却误报 `stop_code=23` 的问题，开机归零为 `0`，仅在无归因物理停泵时上报 `23`，并与上位机 `frame.py` 及参考轨迹 `reference_trace.c` 保持完全同步。

---

## 三、发布 HEX 清单与使用边界

| 文件路径 | 适用板卡晶振 | 配套 HC-05 波特率 | 状态 |
| :--- | :---: | :---: | :--- |
| `office/firmware/telemetry/release/v026/office_v26_telemetry_11M0592_9600.hex` | 11.0592 MHz (12T) | 9600 bps | **Office 推荐（11.0592MHz）** |
| `office/firmware/telemetry/release/v026/office_v26_telemetry_12MHz_2400.hex` | 12 MHz (12T) | 2400 bps | **Office 推荐（12MHz 实物板）** |
| `elderly/firmware/telemetry/release/v104/elderly_v104_telemetry_11M0592_9600.hex` | 11.0592 MHz (12T) | 9600 bps | **CareBloom 推荐（11.0592MHz）** |
| `elderly/firmware/telemetry/release/v104/elderly_v104_telemetry_12MHz_2400.hex` | 12 MHz (12T) | 2400 bps | **CareBloom 推荐（12MHz 实物板）** |
| `office/firmware/office_v24_*.hex` / `elderly/firmware/elderly_v10_*.hex` | 对应原版晶振 | 无遥测 | **原始稳定回退基线（字节零改动）** |

> **重要工程边界**：12 MHz 晶振在 12T 模式下不能使用 `TH1=0xFD` 强行宣称 9600 bps（误差过大）；两款 12 MHz 遥测固件均采用标准 `TH1=0xF3` 产生 `2403.85 bps`（误差 `+0.16%`），上板前**必须**按硬件验收清单将可拔插 HC-05 离板配置为 `2400,0,0` 并核实 RXD 电平保护。
