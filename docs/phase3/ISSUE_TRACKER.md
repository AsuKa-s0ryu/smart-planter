# Phase 3 问题总跟踪台账（Issue Tracker）

基线提交：`f8940c718c02048e06446cb15cafebefc0c24e17`  
Phase 4 门禁更新日期：2026-12-08  
状态定义：`OPEN` | `IN_PROGRESS` | `FIXED` | `PARTIAL` | `NOT_REPRODUCED` | `BLOCKED` | `HARDWARE_PENDING` | `NOT_APPLICABLE`

---

## 一、Office 技术整改清单（O-01 ～ O-14）

| 编号 | 优先级 | 问题摘要 | 验证证据与整改说明 | 状态 |
|---|---|---|---|---|
| O-01 | P0 | 独立 GUI 单调时钟过期保护（>3s 自动失效，不依赖后台线程） | `worker.py` 上报 `last_monotonic`；`main_window.py` 新增 250ms 独立 `QTimer` 看门狗；`test_o01_gui_independent_watchdog_expires_when_worker_blocked` 通过 | `FIXED` |
| O-02 | P1 | 串口积压、批量到达与数据新鲜度状态机（16 位 ticks 回绕、syncing/live/backlog/continuity_anomaly/stale） | 新增 `services/continuity.py` 完整状态机，积压批次标记 `quality='backlog'` 且不刷新实时新鲜度；`test_o02_o03_*` 通过 | `FIXED` |
| O-03 | P1 | 重启、同序号重复/不同内容、ticks 回绕、重连残留半包及连续性分段 | `frame.py` 区分真实重复与同序号内容变化；重连调用 `reset_input_buffer()`；`test_o02_o03_*` 通过 | `FIXED` |
| O-04 | P1 | 识别合法 Elderly (`0x21`) 帧并提示切换至安心养护上位机（独立计数、不入库、恢复清除） | `frame.py` 对齐真实 Elderly `0x21` 线格式（`raw[3]∈{32,27,11,19}`、`raw[5]&0x7F`、CRC8），经真实 8052 V1.0.4 双频机器码 UART 捕获实测通过（`test_o04_*`） | `FIXED` |
| O-05 | P1 | Office 固件 `pump_left` 与物理 `PUMP` 快照一致性（消除 Timer0 截止竞态） | V0.2.6 `telemetry.h` 无锁 3 次有界重读且零 `EA` 修改；主机 4 边界抢占注入 + SDCC 汇编门禁（`pump_reads=2, pump_left_byte_loads=4, ea_untouched=True`）通过 | `FIXED` |
| O-06 | P0 | Office 固件 Flash（8177/8190B）、内部 RAM 与栈（34B）深度优化 | V0.2.6：11.0592MHz `8052/8192B`（余 140B），12MHz `8065/8192B`（余 127B），栈 `0xC9`（55B），`nv_save` 哨兵最高 SP `0xDE/0xDF`，0B XRAM，遥测 0 MOVX | `FIXED` |
| O-07 | P1 | 浇水观测时间语义（单调时钟算持续时间、抗 Windows 墙钟跳变、不伪造起止与原因） | `monitor.py` 改用单调时钟差计算 `observed_mono_seconds`，识别墙钟跳变并记录 `time_quality`；`test_o07_*` 通过 | `FIXED` |
| O-08 | P1 | Office 独立设备档案（创建/重命名/确认绑定/COM 与蓝牙元数据/独立库/备份归档/旧库安全迁移） | `paths.py` `DeviceProfiles` + `ui/dialogs.py` `ProfileManagerDialog` 强制端口确认、切空档案清空 COM、安全备份迁移旧单库；`test_o08_*` 通过 | `FIXED` |
| O-09 | P1 | 历史数据库并发与查询（独立只读连接、禁止读线程写迁移、批量事务、取消、分页锚点、查询代次、截断提示） | `store.py` 真只读 URI（`?mode=ro` + `PRAGMA query_only=ON`），兼容未迁移 legacy v1/v2 只读库，键集分页与截断提示；`test_o09_*`、`test_phase4_audit_*` 通过 | `FIXED` |
| O-10 | P1 | 原子流式 CSV 导出（目标目录临时文件+flush+fsync+原子替换、支持取消、多表导出与质量元数据） | `store.py::export_csv` 支持 4 类表原子流式导出及中断保留原文件；`test_o10_*` 通过 | `FIXED` |
| O-11 | P1 | 可写数据目录与导出路径修复（AppLocalDataLocation 回退、可写检测、迁移提示、禁止强建程序目录 exports） | `paths.py` 可写探针与回退；`main_window.py` 导出目录指向可写 `data_root/exports`；`run.bat` 移除强制 `OFFICE_DATA_DIR` 覆写 | `FIXED` |
| O-12 | P2 | 曲线点数硬预算、极值保留、后台聚合、缺失段悬停“无有效采样”不远距离吸附、10万/百万规模测试 | `series.py` 预算除数 `hard_cap // 10` 防右端截断；`store.py::history_series_aggregated` 实测 100 万采样 3.79s；悬停间隙判别与 Y 轴自动缩放恢复已验 | `FIXED` |
| O-13 | P1 | 异步查询代次与 UI 状态竞争（快切来源/设备/日期、导出错误隔离、横幅与停止状态统一） | `_query_gen`/`_export_gen`/`_worker_gen` 严格隔离，趋势查询不覆写总览表，导出失败独立提示；`test_o13_*` 通过 | `FIXED` |
| O-14 | P2 | 完整展示 Office 已有遥测（闹钟 `phase_left`、静音 `flags&4`、本地菜单 `flags&8`、`ticks`、`noise_bytes`） | `frame.py` 与 `main_window.py` 完整解析并展示全部 5 项；`test_o14_*` 通过 | `FIXED` |

---

## 二、Elderly 技术整改清单（E-01 ～ E-13）

| 编号 | 优先级 | 问题摘要 | 验证证据与整改说明 | 状态 |
|---|---|---|---|---|
| E-01 | P1 | 异常退出后会话生命周期与状态恢复（写锁持有者将未闭合提醒置待确认、未闭合浇水置不完整，只读窗口不写库） | 新增 `sessions` 表与 `recover_abrupt_exit()`；未连接重开时非阻塞尝试写锁恢复并在只读视图保护性降级未闭会话；`test_e01_*` 双项通过 | `FIXED` |
| E-02 | P1 | 提醒生命周期与历史时间语义（`first_seen_utc`/`last_confirmed_utc`/`cleared_utc`/来源/证据、区间相交查询、去 1Hz 冗余写库） | schema v3 升级保留 v1/v2 数据；60s 去重；区间相交查询支持跨多日提醒；离散通知独立落库；`test_e02_*` 通过 | `FIXED` |
| E-03 | P1 | `elderly/upper_computer/protocol/frame.py` 完整 0x21 协议语义校验（覆盖 Status/Parameters/DeviceEvent/Progress 且允许合法瞬态） | 覆盖 4 类帧完整范围/枚举/一致性校验，接受 V1.0.3/V1.0.4 真实 8052 机器码及合法物理/逻辑瞬态；23 项参数化越界用例通过 | `FIXED` |
| E-04 | P1 | 浇水事件配对与连续性修复（防 backlog 误判完整、修复 `_ingest_event`/`_break` 顺序与重复断段、uptime 一致性、65535 饱和） | `monitor.py` 修复重叠 START、重复 `_break`、积压配对防护、正向 tick 差核验与孤立 STOP `segment`；`test_e04_*` 通过 | `FIXED` |
| E-05 | P1 | 今日养护统计口径完善（开泵事件数/完整数/不完整数/本轮次数/监测覆盖时长/通信缺口、跨午夜与墙钟跳变） | `history.py::_compute_today_stats()` 过滤 `quality='live'` 统计覆盖时长与分段，支持跨午夜/孤立 STOP；`test_e05_*` 通过 | `FIXED` |
| E-06 | P1 | Elderly 固件事件缓存与调度优化（修复 `FW-NEW-01`、2 槽事件 FIFO 减少短脉冲丢事件、保留硬限时与丢失计数） | V1.0.4 升级 2 槽环形 FIFO `tm_slot[2][8]` + `tm_q`；s51 实测手动 START + Timer2 截止 `start=1, stop=1, lost=0`，满槽 `lost=1` | `FIXED` |
| E-07 | P0 | Elderly 固件资源、固定内存布局 `0x0B` 与链接门禁加固（`OSEG` 防重叠、`ljmp` 栈扫描、双频 ≤8KB、MOVX=0） | V1.0.4：11.0592MHz `8086/8192B`（余 106B），12MHz `8099/8192B`（余 93B），栈 `0xC8`（56B），整像 `MOVX=0`，`.map` `OSEG=[0x8,2]<0x0B` + `ljmp` 门禁通过 | `FIXED` |
| E-08 | P2 | 保护与养护流程一致性（保护暂停态禁止绿灯流程、保留故障具体原因与冷却倒计时、第 3 次等待展示 `3/3`、完整保留同时提醒） | `care_state.py` 新增 `paused` 字段，`paused` 时 `phase=-1` 且虚线灰态，保留冷却/具体故障/S2 与 `3/3`；`test_e08_*` 通过 | `FIXED` |
| E-09 | P1 | 连接错误去重与横幅自动恢复（防持续错误产品每秒建新分段与反复翻提醒、自动重连后清除旧横幅、写库失败不崩线程） | `monitor.py::disconnect(fault_key=...)` 去重；恢复有效数据自动清除错误横幅且不覆写错产品说明；`test_e09_*` 通过 | `FIXED` |
| E-10 | P2 | 设备档案完善（重命名/归档/备份、编辑端口/波特率/身份后重勾确认、切档案重置端口、蓝牙身份不匹配提示、损坏 JSON 恢复） | `paths.py` + `connection.py` 全量实现，损坏 JSON 自动备份不删库；`test_e10_*` 通过 | `FIXED` |
| E-11 | P1 | 初始化与资源释放加固（`mkdir` 入 `try`、修 `UnboundLocalError`/SQLite 句柄泄漏、中文错误提示、关闭超时保护） | `worker.py` `had_failure`/`setStaleLockTime(0)`/`try-finally` + `store.py` 防泄漏 + `main_window.py` 4s 关闭保护 | `FIXED` |
| E-12 | P2 | 演示场景切换代次隔离（快照/统计/历史查询携带场景代次，即时唤醒切换，清除旧场景状态残留） | `View.scenario_gen` + `_wake_event` 即时切换，丢弃陈旧代次信号；`test_e12_*` 通过 | `FIXED` |
| E-13 | P2 | 适老化可访问性加固（Tab 顺序、3px 焦点环、完整中文可访问名、200% DPI/窄视口重排、非纯色选中标识与多色状态图标） | `main_window.py` 显式 Tab 顺序 + 640×380 最小尺寸；`theme.py` 3px 焦点环与非纯色选中框；`pages.py` 5 步窄屏重排与分色状态图标 | `FIXED` |

---

## 三、双产品共同技术整改清单（C-01 ～ C-07）

| 编号 | 优先级 | 问题摘要 | 验证证据与整改说明 | 状态 |
|---|---|---|---|---|
| C-01 | P1 | 长期数据库留存策略（采样 30/90/永久、原始帧 7/30/永久）、分钟级聚合、手动归档/备份/完整性校验与清理前数量确认 | 双产品 `Store` + `DataManagementDialog` 均具备预览确认、在线校验备份、分钟聚合（含 Office 真实 `param_changes`）及跨进程写锁保护 | `FIXED` |
| C-02 | P1 | 统一底层数据质量与真实性原则（严禁无效值变 0、严禁未标定 %、严禁流量/水位虚称） | 全链路核查无虚假 0/含水率/水位/流量，无效值保持 `NULL`/`—` | `FIXED` |
| C-03 | P1 | 统一时间系统（PC UTC / 本地显示 / PC 单调时钟 / MCU ticks / 设备时钟）及跨午夜/墙钟跳变测试 | 双产品均已覆盖墙钟回拨、跨午夜统计与 ticks 回绕回归测试 | `FIXED` |
| C-04 | P0 | 真实/演示与 Office/Elderly 全链路严格隔离复核（含 `--demo` 不污染真实档案） | 双产品 `0x11`↔`0x21` 交叉识别、数据库 `meta.product`/`source` 双向拒绝、`--demo` 不建真实档案均已通过测试 | `FIXED` |
| C-05 | P1 | 异常处理与线程生命周期压力验证（连续启停 50 次、查询/导出中关闭、端口占用、锁释放、无强杀线程） | Office/Elderly 各通过 50 次连续启停压测 + 10 万帧/100 万采样加速压测（零 `terminate()`，零锁泄漏） | `FIXED` |
| C-06 | P2 | 双产品本地轮转日志与本地故障诊断包导出（零云端上传） | 双产品 `app/logging_setup.py` 2MB×4 轮转日志 + 离线诊断 ZIP 导出测试通过 | `FIXED` |
| C-07 | P1 | 主动静态审查与动态压力发现的额外缺陷（见下表 `FW-NEW-*` / `O-NEW-*` / `E-NEW-*`） | 全部 35 项自主发现缺陷已完成修复与验证 | `FIXED` |

---

## 四、自主审查新增缺陷清单

### 固件新增（`FW-NEW-*`）
| 编号 | 严重度 | 位置与问题描述 | 整改与状态 | 状态 |
|---|---|---|---|---|
| FW-NEW-01 | **CRITICAL** | Elderly `telemetry.h`：`tm_event()` 中 `g=tm_guard` 被 SDCC 4.6.5 优化消除 | V1.0.4 使用 `volatile u8 g;` 并强化 `verify_assembly.py::audit_guard_barrier_order()` 顺序校验 | `FIXED` |
| FW-NEW-02 | HIGH | Elderly `verify_assembly.py`：漏检链接库 `OSEG` 与 `ljmp` 尾调用栈深 | 新增 `.map` `OSEG` 边界断言（`0x08..0x09 < 0x0B`）与 `ljmp` 调用图追踪 | `FIXED` |
| FW-NEW-03 | MEDIUM | Elderly `telemetry_init()` 未关中断读 16 位 `ticks` | 改为调用原子 `now() - 100u` | `FIXED` |
| FW-NEW-04 | MEDIUM | Elderly 开机未浇水即报 `stop_code=23` | V1.0.4 开机 `stop_code=0`，仅无归因物理停泵报 `23`，与 `frame.py`/`reference_trace.c` 一致 | `FIXED` |
| FW-NEW-05 | HIGH | Office 12MHz `nv_save()` 最坏栈深 30B/34B 未覆盖 | V0.2.6 栈增至 55B，`simulate.py` 实测 `nv_save`+UART+截止复合路径最高 SP `0xDE/0xDF`（哨兵完好） | `FIXED` |
| FW-NEW-06 | LOW | Office `simulate.py` 补丁紧贴 8KB 上限 `0x1FFE` | 已迁至 `0x3000` | `FIXED` |
| FW-NEW-07 | LOW | Elderly 构建脚本路径与 `host_scenarios.c` 微小漂移 | 已支持 `--work` 可配目录并与 V1.0.4 源码对齐（保留本地工具链便捷默认回退） | `FIXED` |

### Office 上位机新增（`O-NEW-*`）
| 编号 | 严重度 | 问题摘要 | 状态 |
|---|---|---|---|
| O-NEW-01 | P1 | 空数据后 Y 轴自动缩放未解锁 | `FIXED` |
| O-NEW-02 | P0 | `connection.close()`/`store.close()` 异常中断重连与漏解文件锁 | `FIXED` |
| O-NEW-03 | P2 | 重复帧丢弃前误递增 `stats.frames` | `FIXED` |
| O-NEW-04 | P1 | 重连打开串口后未清空输入缓冲 | `FIXED` |
| O-NEW-05 | P2 | 图表 `hover()` 共享槽坐标错配 | `FIXED` |
| O-NEW-06 | P2 | 趋势查询无条件覆盖总览表 | `FIXED` |
| O-NEW-07 | P2 | 无 `start_observed_at` 的进行中浇水查询遗漏 | `FIXED` |
| O-NEW-08 | P2 | 相邻 1s 快照水泵周期切换被误合并（含 `pump_left` 上升检测） | `FIXED` |
| O-NEW-09 | P2 | 趋势/浇水起止时间固定在启动时刻 | `FIXED` |
| O-NEW-10 | P2 | `temp_status==1` 但 `temp_raw` 越界仍输出“传感器正常” | `FIXED` |
| O-NEW-11 | P2 | 5s 扫描打断手输 COM 且监测中未禁用扫描按钮 | `FIXED` |
| O-NEW-12 | P2 | `user_version` 在迁移前写入 | `FIXED` |
| O-NEW-13 | P2 | 导出失败误报查询失败；重连不清除旧警告横幅 | `FIXED` |
| O-NEW-14 | P3 | `theme.py` `#primary:disabled`/`#nav:focus` QSS 优先级与 `run.bat` 路径逻辑 | `FIXED` |
| O-NEW-15 | P1 | 中文路径下 MinGW `gcc`/`ld` 失败（基线 4 项 FAIL 全部修复） | `FIXED` |

### Elderly 上位机新增（`E-NEW-*`）
| 编号 | 严重度 | 问题摘要 | 状态 |
|---|---|---|---|
| E-NEW-01 | P1 | `Parameters` uptime 无符号回绕清空参数视图 | `FIXED` |
| E-NEW-02 | P1 | 重叠 START 顺序破坏 `_event_seq` 缺口检查 | `FIXED` |
| E-NEW-03 | P1 | 超时后首帧 Status 误二次 `_break()` 清空刚收到的 `Parameters` | `FIXED` |
| E-NEW-04 | P1 | 首页丢弃温度/土壤故障具体原因 | `FIXED` |
| E-NEW-05 | P1 | 瞬时通信提醒永不清除并覆写历史记录 | `FIXED` |
| E-NEW-06 | P2 | 打开端口尚未收帧即误触发 `expired` 断段 | `FIXED` |
| E-NEW-07 | P2 | 图表未过滤非 live 桶包络、ADC 混合桶悬停缺极值、O(N) 扫描 | `FIXED` |
| E-NEW-08 | P2 | 图表事件 20 条上限易被噪音挤占、ADC 图缺悬停竖线 | `FIXED` |
| E-NEW-09 | P2 | 非法自定义日期锁死翻页按钮、非首页翻页全局冻结首页刷新 | `FIXED` |
| E-NEW-10 | P2 | 快切真实/演示覆写 `_pending_action` 并截断标题 | `FIXED` |
| E-NEW-11 | P2 | `demo=True, auto_start=False` 初始主按钮误显“连接设备” | `FIXED` |
| E-NEW-12 | P2 | `HistoryList` 每 5s 销毁重建控件 | `FIXED` |
| E-NEW-13 | P2 | `reference_trace.c` `stop_code` 对齐与 `run.bat` 本地优先启动顺序 | `FIXED` |

---

## 五、实物硬件待验收项（HARDWARE PENDING）

| 编号 | 项目 | 当前状态 | 说明 |
|---|---|---|---|
| HW-01 | Office 真实 HC-05 SPP 蓝牙联调、RXD 电平保护、12MHz 2400bps 离板 AT 配置回读、传感器与水泵实测 | `HARDWARE_PENDING` | 本机未接入实物电路板，仅可执行软件与 8052 机器码仿真验证 |
| HW-02 | Elderly 真实 HC-05 SPP 蓝牙联调、RXD 电平保护、12MHz 2400bps 离板 AT 配置回读、探头/按键/保护/水泵实测 | `HARDWARE_PENDING` | 本机未接入实物电路板，仅可执行软件与 8052 机器码仿真验证 |
