# Phase 3 工程基线报告（Baseline Report）

建立时间：2026-12-08  
仓库根目录：`D:\温度计PCB\smart-planter_仓库核对_20261207\repository`  
远端仓库：`https://github.com/AsuKa-s0ryu/smart-planter.git`  
基线分支与提交：`main` @ `f8940c718c02048e06446cb15cafebefc0c24e17`（工作区干净，与 `origin/main` 完全一致，未发现未提交的队友修改）

---

## 1. 仓库外备份与保护清单

- **Git 完整包备份**：`D:\温度计PCB\smart_planter_phase3_work\backups\smart-planter_phase3_before.bundle`（已通过 `git bundle verify`，包含 4 个 refs）。
- **受保护文件 SHA-256 清单**：`D:\温度计PCB\smart_planter_phase3_work\backups\protected_sha256_manifest.json`（共 27 项，全部存在且已登记 SHA-256）。
  - 原始硬件：`office/hardware/office_final.epro2`、`elderly/hardware/elderly_final.epro2`
  - 原始稳定固件与 HEX：Office V0.2.4（`planter_office_v24.c`、`office_control_v21.h`、`office_editor_v21.h`、`office_nv_v23.h`、`office_v24_11M0592.hex`、`office_v24_12MHz.hex` 及原测试/构建脚本）、Elderly V1.0.2（`planter_elderly_v10.c`、`elderly_control_v10.h`、`elderly_v10_11M0592.hex`、`elderly_v10_12MHz.hex` 及原测试/构建脚本）
  - 既有已发布遥测 HEX：Office V0.2.5 双频 HEX、Elderly V1.0.3 双频 HEX（修改固件后将保留旧 HEX 并独立发布新版本）

---

## 2. 本机工具链实测版本

| 工具 | 实测路径 | 实测版本 |
|---|---|---|
| Python（专用 venv） | `D:\Codex\venvs\smart-planter-office\Scripts\python.exe` | Python 3.12.4 |
| PySide6 | venv site-packages | 6.8.3 |
| pyqtgraph | venv site-packages | 0.13.7 |
| pyserial | venv site-packages | 3.5 |
| numpy | venv site-packages | 2.2.6 |
| pytest | venv site-packages | 9.2.0 |
| PyInstaller | venv site-packages | 6.22.3 |
| SDCC / s51 / sdas8051 / packihx | `D:\Codex\tools\sdcc-office\portable\sdcc\bin\sdcc.exe` | SDCC 4.6.5 #17356 (MINGW64) |
| GCC (Host C 测试) | `C:\Strawberry\c\bin\gcc.exe` | MinGW-W64 GCC 13.2.0 |
| FFmpeg (动态演示录制) | `D:\Codex\tools\ffmpeg-modern\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe` | FFmpeg 9.0.2 |
| Git | system PATH | git 2.54.0.windows.1 |

---

## 3. 接管基线测试实测结果（修改前）

| 测试项 | 实测结果 | 证据日志 / 备注 |
|---|---|---|
| Office PC pytest（82 项） | **78 passed, 4 failed** | `D:\温度计PCB\smart_planter_phase3_work\logs\baseline_office_pytest.log`；4 项失败均位于 `tests/test_firmware_protocol.py`，根因系 MinGW `gcc`/`ld` 在含中文目录（`D:\温度计PCB\...`）中无法写入 `-o` 目标路径（记录为 `O-NEW-15`） |
| Elderly PC pytest（55 项） | **55 passed, 0 failed**（9.00s） | `D:\温度计PCB\smart_planter_phase3_work\logs\baseline_elderly_pytest.log` |
| Elderly 遥测固件 `test_all.py` | **3 unittest + 百万 tick 差分 + 洪泛测试通过**（3.18s） | `D:\温度计PCB\smart_planter_phase3_work\logs\baseline_elderly_fw.log` |
| Office 基线真实 UI 截图 | **15 张截图成功（0 failures）** | `D:\温度计PCB\smart_planter_phase3_work\baseline_shots\office\`（`QT_QPA_PLATFORM=offscreen`） |
| Elderly 基线真实 UI 截图 | **12 张截图成功（1366×768 100%）** | `D:\温度计PCB\smart_planter_phase3_work\baseline_shots\elderly\`（`QT_QPA_PLATFORM=offscreen`） |

---

## 4. 固件资源与保护边界核对

### 4.1 Office 遥测固件 V0.2.5（协议 0x11）
- 11.0592MHz / 9600bps：Flash **8177 / 8192 B**（剩余 15 B），栈起始 `0xDE`，可用 **34 B**，冒烟观测最高 SP `0xF3`。
- 12MHz / 2400bps：Flash **8190 / 8192 B**（剩余 **2 B**），栈起始 `0xDE`，可用 **34 B**，冒烟观测最高 SP `0xF3`。
- 静态汇编分析发现未覆盖路径 `nv_save()` 最坏栈深达 **30 B / 34 B**（含 Timer0 ISR 6 B，余量仅 4 B，记为 `FW-NEW-05`）。
- 存在可观的合法无损资源回收空间：`--norestartseqatomics`（约 66 B 死代码与死 `MOVX`）、零字节 `runtime.s`（约 70 B 死 `XINIT/XRAMCLEAR`）、`--opt-code-size`、`telemetry.h` 等价重构，以及 `0x0B..0x1F` 21 B 空洞回收（可将栈从 34 B 提升至约 55 B）。

### 4.2 Elderly 遥测固件 V1.0.3（协议 0x21）
- 11.0592MHz / 9600bps：Flash **7937 / 8192 B**（剩余 255 B），栈起始 `0xBE`，可用 **66 B**，冒烟观测最高 SP `0xD3`，`MOVX = 0`。
- 12MHz / 2400bps：Flash **7950 / 8192 B**（剩余 242 B），栈起始 `0xBE`，可用 **66 B**，冒烟观测最高 SP `0xD0`，`MOVX = 0`。
- 深度汇编审计发现严重编译器优化缺陷 `FW-NEW-01`：`tm_event()` 中 `g = tm_guard` 被 SDCC 4.6.5 优化消除，导致非边沿事件（`BOOT_READY` / `MANUAL_REFUSED` / `SETTING_COMMIT`）失去防时间戳撕裂保护；`verify_assembly.py` 未检出，且未检查链接库 `OSEG` 与 `0x0B` 固定地址冲突（`FW-NEW-02`）。

---

## 5. 基线视觉现状摘要

- **Office**：现有 5 页（监测总览 / 数据趋势 / 浇水记录 / 设备参数 / 设备诊断）结构清晰但停留在基础原生控件样式：4 指标卡均等平铺、无等宽数字、图表区右侧事件虚线密集、右侧状态仅为静态文本键值对（缺少设备运行动态示意、ADC 刻度仪表、闹钟动态组件）、页间存在数据/控件状态耦合、无设备档案与数据管理页面。
- **Elderly（安心养护｜CareBloom）**：暖奶油白大字号方向正确，但视觉呈现以纯文字堆叠为主：首页缺乏动态植物养护主视觉、全部状态图标均渲染为单一绿色 `#356349`、故障与高温共用同色底、今日养护五阶段/提醒记录/帮助页四键均缺乏结构化视觉容器与交互式实体按键指引。
- **实物硬件验收边界**：两套装置均未接入本机实体硬件，真实 HC-05 联调、RXD 电平保护、12MHz 2400bps 离板 AT 配置回读、探头与水泵实物验收保持 `HARDWARE PENDING`。
