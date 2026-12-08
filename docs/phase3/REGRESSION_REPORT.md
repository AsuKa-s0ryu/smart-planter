# Smart Planter 全量技术回归验收报告 (Phase 8)

> 回归时间：2026-12-08（执行于 Phase 6 UI/UX 深度重构与 Phase 7 三轮视觉修复提交 `f157742` 之后）  
> 目标：证实 UI/UX 深度升级及动态交互实现未重新引入任何通信、协议、数据库、状态机、固件或受保护原始文件回退。

---

## 一、回归验收总表

| 验收维度 | 测试套件 / 命令 | 实测结果 | 耗时 | 结论 |
| :--- | :--- | :--- | :---: | :---: |
| **Office 上位机全量单测** | `office/upper_computer`：`pytest -q` | **97 passed, 0 failed** | 38.64 s | **PASS** |
| **CareBloom 上位机全量单测** | `elderly/upper_computer`：`pytest -q` | **94 passed, 0 failed** | 15.10 s | **PASS** |
| **Office 主机 C 控制/NV/遥测单测** | `test_office_v21.c` / `test_nv_v23.c` / `test_telemetry.c` (GCC 13.2.0 `-O2 -Wall -Wextra`) | **3 / 3 全部 PASS** | < 2 s | **PASS** |
| **Office 固件 V0.2.6 门禁与仿真** | `generate.py --check` + `build.py` (SDCC 4.6.5) + `verify_assembly.py` + `simulate.py` (`s51`) | 56 函数零改动、无锁 O-05 原子快照通过、双频 HEX 与发布包 SHA-256 逐字节一致 | ~20 s | **PASS** |
| **Elderly 固件 V1.0.4 门禁与仿真** | `generate.py --check` + `tests/test_all.py` + `build.py` + `verify_assembly.py` + `simulate.py` (`s51`) | 100 万 tick 差分化对比零差异、2 槽 FIFO `start=1,stop=1,lost=0`、372 帧主机线协议交叉解码通过、双频 IHX 与发布包逐字节一致 | ~25 s | **PASS** |
| **27 个受保护原始文件哈希核验** | `elderly/upper_computer/tools/verify_originals.py` | `protected_files: 27, differences: [], passed: true` | < 1 s | **PASS** |
| **10 万帧 / 100 万采样加速压测** | `D:\温度计PCB\smart_planter_phase3_work\stress_bench\stress_results.json`（Phase 4 以来数据库/解析零改动） | Office 613.7 fps / 1M 查询 3.79 s；CareBloom 752.5 fps / 1M 查询 2.489 s；SQLite `integrity_check=ok` | 296 s | **PASS** |
| **双产品动效性能与录屏核验** | `record_phase7_demos.py` + `ffprobe` | Office 减动效/隐藏 0 动效定时器；CareBloom 静态/低温/隐藏 0 动效定时器；双 35 s H.264 MP4 完整无损 | ~35 s | **PASS** |
| **实物硬件与真实 HC-05 联调** | `HW-01` (Office) / `HW-02` (Elderly) | 本机未接入实物电路板 | — | **`HARDWARE_PENDING`** |

---

## 二、固件双频重建逐字节一致校验记录（Bit-for-Bit Reproducibility）

| 发布固件 | 晶振 / 波特率 | 仓库发布 SHA-256 | Phase 8 重新编译 SHA-256 | 一致性 |
| :--- | :---: | :--- | :--- | :---: |
| `office_v26_telemetry_11M0592_9600.hex` | 11.0592 MHz / 9600 | `66475a8d5b01f01bd6b3dd5ca38718032253fac90e613150df32c97643d1eb91` | `66475a8d5b01f01bd6b3dd5ca38718032253fac90e613150df32c97643d1eb91` | **MATCH** |
| `office_v26_telemetry_12MHz_2400.hex` | 12 MHz / 2400 | `280e5ce7103aa76e15b1e162b82db1c954a597ac8647e17ad87513565a35c11b` | `280e5ce7103aa76e15b1e162b82db1c954a597ac8647e17ad87513565a35c11b` | **MATCH** |
| `elderly_v104_telemetry_11M0592_9600.hex` (`ihx`) | 11.0592 MHz / 9600 | `d86ff6c6068a0c851c5c05597b196a277518745ab160133748f32e751cc4e44b` | `d86ff6c6068a0c851c5c05597b196a277518745ab160133748f32e751cc4e44b` | **MATCH** |
| `elderly_v104_telemetry_12MHz_2400.hex` (`ihx`) | 12 MHz / 2400 | `c32ea52d32aef7cbf8a815a120a63d6324c83838b7dd9a5795a4d53999f9b385` | `c32ea52d32aef7cbf8a815a120a63d6324c83838b7dd9a5795a4d53999f9b385` | **MATCH** |

---

## 三、加速压力与长时间运行基准实测数据

> 注：以下为 PC 端 10 万帧加速注入与 100 万采样 SQLite 聚合检索基准（非真实多日硬件实测，已明确标记 `accelerated_simulation=true`）。

| 指标 | Office (`office_device.sqlite3`) | 安心养护｜CareBloom (`elderly_device.sqlite3`) |
| :--- | :---: | :---: |
| 连续加速注入帧数 | 100,000 帧 | 100,000 帧 |
| 注入吞吐率 | 613.7 frames/s（162.945 s） | 752.5 frames/s（132.897 s） |
| 百万采样历史聚合耗时 | **3.79 s**（1,000,000 行 → 2,409 点） | **2.489 s**（1,000,000 行 → 1,210 点） |
| 点数硬预算控制 | 严格生效 (`budget_respected=true`) | 严格生效 (`budget_respected=true`) |
| 聚合峰值 Python 堆增量 | 1.01 MB | 1.04 MB |
| SQLite 完整性校验 | `integrity_check = ok` | `integrity_check = ok` |
| 连续 50 次启停 / 异常退出锁回收 | 零僵尸锁、零线程强杀 (`terminate()`) | 零僵尸锁、零线程强杀 (`terminate()`) |

---

## 四、回归结论

1. 所有 191 项 PC 自动化测试（Office 97 项 + CareBloom 94 项）、双固件主机 C 与 8052 机器码仿真测试、以及 27 项受保护文件加密哈希核验**全部通过**。
2. 允许进入 Phase 9 独立 EXE 打包、中文路径实机启动验证、最终交付包组装与 GitHub `main` 同步。
3. 明确重申：软件与机器码仿真测试通过**不代表**真实 HC-05 无线通信、RXD 电平、传感器探头及水泵负载已完成现场验收。
