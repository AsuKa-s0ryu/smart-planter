# Phase 3 问题总跟踪台账（Issue Tracker）

基线提交：`f8940c718c02048e06446cb15cafebefc0c24e17`  
状态定义：`OPEN` | `IN_PROGRESS` | `FIXED` | `PARTIAL` | `NOT_REPRODUCED` | `BLOCKED` | `HARDWARE_PENDING` | `NOT_APPLICABLE`

---

## 一、Office 技术整改清单（O-01 ～ O-14）

| 编号 | 优先级 | 问题摘要 | 基线复核 | 状态 |
|---|---|---|---|---|
| O-01 | P0 | 独立 GUI 单调时钟过期保护（>3s 自动失效，不依赖后台线程） | 确认存在：`worker.py:101-107` 未传 `last_monotonic`，`main_window.py` 无独立 watchdog `QTimer` | OPEN |
| O-02 | P1 | 串口积压、批量到达与数据新鲜度状态机（16 位 ticks 回绕、syncing/live/backlog/continuity_anomaly/stale） | 确认存在：`worker.py:88-100` 无 batch/积压识别，`ticks` 未使用 | OPEN |
| O-03 | P1 | 重启、同序号重复/不同内容、ticks 回绕、重连残留半包及连续性分段 | 确认部分存在：`frame.py:197-201` 仅按 `delta==0` 丢弃且先加 `frames`，未清串口输入缓冲 | OPEN |
| O-04 | P1 | 识别合法 Elderly (`0x21`) 帧并提示切换至安心养护上位机（独立计数、不入库、恢复清除） | 确认存在：`frame.py:177-180` 仅识别 `0x11`，把 `0x21` 计入 `header_errors` | OPEN |
| O-05 | P1 | Office 固件 `pump_left` 与物理 `PUMP` 快照一致性（消除 Timer0 截止竞态） | 确认存在：`office/firmware/telemetry/telemetry.h:42,49,51` 两次读取 `PUMP` 存在 TOCTOU | OPEN |
| O-06 | P0 | Office 固件 Flash（8177/8190B）、内部 RAM 与栈（34B）深度优化 | 确认存在：12MHz 仅余 2B，栈 34B，`nv_save` 路径最坏达 30B | OPEN |
| O-07 | P1 | 浇水观测时间语义（单调时钟算持续时间、抗 Windows 墙钟跳变、不伪造起止与原因） | 确认存在：`store.py:103` 用墙钟 `at - start` 可致负持续；未检测连续泵周期切换 | OPEN |
| O-08 | P1 | Office 独立设备档案（创建/重命名/确认绑定/COM 与蓝牙元数据/独立库/备份归档/旧库安全迁移） | 确认存在：`paths.py:16-17` 单库 `office_device.sqlite3`，无档案管理 | OPEN |
| O-09 | P1 | 历史数据库并发与查询（独立只读连接、禁止读线程写迁移、批量事务、取消、分页锚点、查询代次、截断提示） | 确认存在：`HistoryQuery` 每次读建写库并执行 `SCHEMA`/`commit()`；`watering` 静默 LIMIT 1000 | OPEN |
| O-10 | P1 | 原子流式 CSV 导出（目标目录临时文件+flush+fsync+原子替换、支持取消、多表导出与质量元数据） | 确认存在：`store.py:130-142` 直接覆盖目标文件且仅导出采样表 | OPEN |
| O-11 | P1 | 可写数据目录与导出路径修复（AppLocalDataLocation 回退、可写检测、迁移提示、禁止强建程序目录 exports） | 确认存在：`paths.py:10-13` 默认程序目录无回退；`main_window.py:517` 硬建 `application_dir()/exports` | OPEN |
| O-12 | P2 | 曲线点数硬预算、极值保留、后台聚合、缺失段悬停“无有效采样”不远距离吸附、10万/百万规模测试 | 确认存在：`series.py:19-20` 无效点绕过上限；`widget.py:61` GUI 线程处理；`hover` 无距离阈值 | OPEN |
| O-13 | P1 | 异步查询代次与 UI 状态竞争（快切来源/设备/日期、导出错误隔离、横幅与停止状态统一） | 确认存在：`on_history` 无代次校验，无条件覆盖总览表，`history_failed` 无来源过滤 | OPEN |
| O-14 | P2 | 完整展示 Office 已有遥测（闹钟 `phase_left`、静音 `flags&4`、本地菜单 `flags&8`、`ticks`、`noise_bytes`） | 确认部分缺失：上述 5 项均未展示或未解析为属性 | OPEN |

---

## 二、Elderly 技术整改清单（E-01 ～ E-13）

| 编号 | 优先级 | 问题摘要 | 基线复核 | 状态 |
|---|---|---|---|---|
| E-01 | P1 | 异常退出后会话生命周期与状态恢复（写锁持有者将未闭合提醒置待确认、未闭合浇水置不完整，只读窗口不写库） | 确认存在：无 `sessions` 表，无写锁启动恢复，未连接前误把崩溃遗留 `active=1` 展示为当前确认 | OPEN |
| E-02 | P1 | 提醒生命周期与历史时间语义（`first_seen_utc`/`last_confirmed_utc`/`cleared_utc`/来源/证据、区间相交查询、去 1Hz 冗余写库） | 确认存在：仅按 `updated_utc` 查询且 1Hz 刷写导致跨日/多日提醒漂移；非告警提醒永不清除并覆写旧行 | OPEN |
| E-03 | P1 | `elderly/upper_computer/protocol/frame.py` 完整 0x21 协议语义校验（覆盖 Status/Parameters/DeviceEvent/Progress 且允许合法瞬态） | 确认存在：`DeviceEvent` 无校验块，`Status`/`Parameters`/`Progress` 多项域值与一致性未校验 | OPEN |
| E-04 | P1 | 浇水事件配对与连续性修复（防 backlog 误判完整、修复 `_ingest_event`/`_break` 顺序与重复断段、uptime 一致性、65535 饱和） | 确认存在：`monitor.py:82-93,129-143,166` 存在多项严重缺陷 | OPEN |
| E-05 | P1 | 今日养护统计口径完善（开泵事件数/完整数/不完整数/本轮次数/监测覆盖时长/通信缺口、跨午夜与墙钟跳变） | 确认存在：`history.py:49-53` 仅统计完整记录且漏跨午夜与孤立 STOP，覆盖率为全库区间 | OPEN |
| E-06 | P1 | Elderly 固件事件缓存与调度优化（修复 `FW-NEW-01`、2 槽事件 FIFO 减少短脉冲丢事件、保留硬限时与丢失计数） | 确认存在：单槽 `tm_slot[8]` 在 2400bps Status+Progress 窗口内易丢短启停事件 | OPEN |
| E-07 | P0 | Elderly 固件资源、固定内存布局 `0x0B` 与链接门禁加固（`OSEG` 防重叠、`ljmp` 栈扫描、双频 ≤8KB、MOVX=0） | 确认存在：`0x0A` 仅余 1B 间隔且 `verify_assembly.py` 盲区漏检链接库 `OSEG` | OPEN |
| E-08 | P2 | 保护与养护流程一致性（保护暂停态禁止绿灯流程、保留故障具体原因与冷却倒计时、第 3 次等待展示 `3/3`、完整保留同时提醒） | 确认存在：`care_state.py`/`pages.py` 暂停时仍绿亮流程步，首页丢具体故障说明与 `3/3` | OPEN |
| E-09 | P1 | 连接错误去重与横幅自动恢复（防持续错误产品每秒建新分段与反复翻提醒、自动重连后清除旧横幅、写库失败不崩线程） | 确认存在：`worker.py:86-94,119-127` 反复 `disconnect()`，`banner` 永不自动隐藏 | OPEN |
| E-10 | P2 | 设备档案完善（重命名/归档/备份、编辑端口/波特率/身份后重勾确认、切档案重置端口、蓝牙身份不匹配提示、损坏 JSON 恢复） | 确认存在：`connection.py:111-115` 切档案残留旧 COM、编辑不重置确认、`paths.py` 无 JSON 损坏恢复 | OPEN |
| E-11 | P1 | 初始化与资源释放加固（`mkdir` 入 `try`、修 `UnboundLocalError`/SQLite 句柄泄漏、中文错误提示、关闭超时保护） | 确认存在：`worker.py:48,54-72` 与 `store.py:26-40,95-97` 多处资源泄漏 | OPEN |
| E-12 | P2 | 演示场景切换代次隔离（快照/统计/历史查询携带场景代次，即时唤醒切换，清除旧场景状态残留） | 确认存在：`main_window.py:336-357` 同线程切换无代次，旧信号可覆写新场景 | OPEN |
| E-13 | P2 | 适老化可访问性加固（Tab 顺序、3px 焦点环、完整中文可访问名、200% DPI/窄视口重排、非纯色选中标识与多色状态图标） | 确认存在：无 `setTabOrder`，`minSize 720×450` 超 200% 视口，所有图标全绿，缺少可访问名 | OPEN |

---

## 三、双产品共同技术整改清单（C-01 ～ C-07）

| 编号 | 优先级 | 问题摘要 | 状态 |
|---|---|---|---|
| C-01 | P1 | 长期数据库留存策略（采样 30/90/永久、原始帧 7/30/永久）、分钟级聚合、手动归档/备份/完整性校验与清理前数量确认 | OPEN |
| C-02 | P1 | 统一底层数据质量与真实性原则（严禁无效值变 0、严禁未标定 %、严禁流量/水位虚称） | OPEN |
| C-03 | P1 | 统一时间系统（PC UTC / 本地显示 / PC 单调时钟 / MCU ticks / 设备时钟）及跨午夜/墙钟跳变测试 | OPEN |
| C-04 | P0 | 真实/演示与 Office/Elderly 全链路严格隔离复核（含 `--demo` 不污染真实档案） | OPEN |
| C-05 | P1 | 异常处理与线程生命周期压力验证（连续启停 50 次、查询/导出中关闭、端口占用、锁释放、无强杀线程） | OPEN |
| C-06 | P2 | 双产品本地轮转日志与本地故障诊断包导出（零云端上传） | OPEN |
| C-07 | P1 | 主动静态审查与动态压力发现的额外缺陷（见下表 `O-NEW-*` / `E-NEW-*` / `FW-NEW-*`） | OPEN |

---

## 四、自主审查新增缺陷清单

### 固件新增（`FW-NEW-*`）
| 编号 | 严重度 | 位置与问题描述 | 状态 |
|---|---|---|---|
| FW-NEW-01 | **CRITICAL** | Elderly `telemetry.h:103-108`：`tm_event()` 中 `g=tm_guard` 被 SDCC 4.6.5 优化消除，导致非边沿事件失去防 32 位时间戳撕裂保护；`verify_assembly.py:164` 正则误放行 | OPEN |
| FW-NEW-02 | HIGH | Elderly `verify_assembly.py:33-59,81-104`：未检查 `.map` 中库函数 `OSEG` 与 `0x0B` 重叠，且 `stack_inspection` 漏跟 `ljmp` 尾调用 | OPEN |
| FW-NEW-03 | MEDIUM | Elderly `telemetry.h:215` / `planter_elderly_v103_telemetry.c:414-415`：`EA=1` 后未关中断读取 16 位 `ticks` 初始化 `tm_when` | OPEN |
| FW-NEW-04 | MEDIUM | Elderly `telemetry.h:66,184`：开机尚未浇水即上报 `stop_code=23`（未知停泵原因），与 `frame.py:29` 及 `reference_trace.c` 语义冲突 | OPEN |
| FW-NEW-05 | HIGH | Office 12MHz V0.2.5：`nv_save()` 路径最坏栈深 30B/34B（仅余 4B），未被 `simulate.py` 覆盖 | OPEN |
| FW-NEW-06 | LOW | Office `simulate.py:53-54`：在 `0x1FFE..0x1FFF` 打补丁，紧贴 8KB 上限，应迁至 `0x3000` | OPEN |
| FW-NEW-07 | LOW | Elderly `build.py`/`simulate.py`/`test_all.py` 硬编码绝对构建路径；`host_scenarios.c:124` 与生成 C 存在微小漂移 | OPEN |

### Office 上位机新增（`O-NEW-*`）
| 编号 | 严重度 | 位置与问题描述 | 状态 |
|---|---|---|---|
| O-NEW-01 | P1 | `charts/widget.py:72-75`：空数据设 `setYRange(15, 35)` 后永不恢复 Y 自动缩放，导致 `<15°C` 或 `>35°C` 曲线被裁切 | OPEN |
| O-NEW-02 | P0 | `communication/worker.py:91,112,119`：`connection.close()`/`store.close()` 未捕获异常，可中断重连并跳过 `lock.unlock()` 造成同进程永久锁死 | OPEN |
| O-NEW-03 | P2 | `protocol/frame.py:197-201`：重复帧在丢弃前已递增 `stats.frames` | OPEN |
| O-NEW-04 | P1 | `communication/worker.py:74-80`：重连打开串口后未调用 `reset_input_buffer()` | OPEN |
| O-NEW-05 | P2 | `charts/widget.py:57,92`：`hover()` 用共享槽按 `sceneBoundingRect` 错配 ADC 图坐标到温度图 | OPEN |
| O-NEW-06 | P2 | `ui/main_window.py:490-493`：数据趋势页查询无条件覆盖总览页事件表与最近浇水表 | OPEN |
| O-NEW-07 | P2 | `database/store.py:122-128`：`start_observed_at IS NULL` 的进行中/不完整浇水在长会话短区间查询中消失 | OPEN |
| O-NEW-08 | P2 | `services/monitor.py:33-37`：相邻 1s 快照泵保持开启但切换手动/自动或 `pump_left` 突增时被错误合并 | OPEN |
| O-NEW-09 | P2 | `ui/main_window.py:223-226`：趋势/浇水起止时间固定在启动时刻，不随导航刷新 | OPEN |
| O-NEW-10 | P2 | `services/diagnostics.py:12`：`temp_status==1` 但 `temp_raw` 越界时标红输出“传感器正常” | OPEN |
| O-NEW-11 | P2 | `ui/main_window.py:94-96,229-243`：5s 周期 `scan_ports()` 打断用户手输 COM，监测中未禁用扫描按钮 | OPEN |
| O-NEW-12 | P2 | `database/store.py:36,55-58`：`user_version=2` 在迁移执行前即被写入 | OPEN |
| O-NEW-13 | P2 | `ui/main_window.py:319-324,523`：导出失败误报“查询失败”；重连成功不清除旧警告横幅 | OPEN |
| O-NEW-14 | P3 | `ui/theme.py:19-23` QSS 优先级缺陷（`#primary:disabled`、`#nav:focus`）；`run.bat`/`setup.bat` 启动脚本细节 | OPEN |
| O-NEW-15 | P1 | `tests/test_firmware_protocol.py:15,49`：中文路径下 MinGW `gcc`/`ld` 写入 `-o` 失败（基线实测 4 项 FAIL） | OPEN |

### Elderly 上位机新增（`E-NEW-*`）
| 编号 | 严重度 | 位置与问题描述 | 状态 |
|---|---|---|---|
| E-NEW-01 | P1 | `services/monitor.py:166`：`Parameters` uptime 差值用无符号减法回绕为 `4.29e9`，正常 `Status→Progress→Parameters` 顺序下清空参数视图 | OPEN |
| E-NEW-02 | P1 | `services/monitor.py:129-141`：重叠 START 时先写入旧段再 `_break()` 清 `_event_seq` 并切新段，破坏后续 STOP 缺口检查 | OPEN |
| E-NEW-03 | P1 | `services/monitor.py:62,82-93`：超时断段后收到首个 Status 时 `line 91` 误二次 `_break()`，清空刚收到的 `Parameters` 与 `Continuity` | OPEN |
| E-NEW-04 | P1 | `services/care_state.py:40-49,60,75-77` & `ui/pages.py:76,82`：首页丢弃温度/土壤故障具体原因（探头未接/CRC/超时） | OPEN |
| E-NEW-05 | P1 | `services/monitor.py:68,78,88,103-106` & `store.py:145-154`：瞬时通信提醒永不清除并覆写历史记录 | OPEN |
| E-NEW-06 | P2 | `communication/worker.py:109-118` & `continuity.py:57-58`：打开端口或非 Status 帧后误立即触发 `expired` 断段 | OPEN |
| E-NEW-07 | P2 | `charts/series.py:57-58` & `charts/widget.py:126,133-138`：图表聚合未过滤非 live/无效桶，ADC 混合桶悬停丢极值，悬停 O(N) 扫描 | OPEN |
| E-NEW-08 | P2 | `communication/history.py:47` & `charts/widget.py:59-60`：图表事件仅取 20 条易被非养护事件挤占；ADC 图缺少悬停竖线 | OPEN |
| E-NEW-09 | P2 | `ui/main_window.py:412,507-517`：非法自定义日期锁死翻页按钮；非首页停留在第 2 页全局冻结首页自动刷新 | OPEN |
| E-NEW-10 | P2 | `ui/main_window.py:94,280-301`：快速切真实/演示可覆写 `_pending_action` 并截断窗口标题 | OPEN |
| E-NEW-11 | P2 | `ui/main_window.py:117,307-309,380`：`demo=True, auto_start=False` 初始主按钮错误显示“连接设备” | OPEN |
| E-NEW-12 | P2 | `ui/components.py:95-110`：`HistoryList` 每 5 秒销毁重建大量控件，造成界面抖动 | OPEN |
| E-NEW-13 | P2 | `tools/reference_trace.c` 与固件 `stop_code` 不一致；`.bat`/`paths.py` 硬编码开发机路径 | OPEN |

---

## 五、实物硬件待验收项（HARDWARE PENDING）

| 编号 | 项目 | 当前状态 | 说明 |
|---|---|---|---|
| HW-01 | Office 真实 HC-05 SPP 蓝牙联调、RXD 电平保护、12MHz 2400bps 离板 AT 配置回读、传感器与水泵实测 | `HARDWARE_PENDING` | 本机未接入实物电路板，仅可执行软件与 8052 机器码仿真验证 |
| HW-02 | Elderly 真实 HC-05 SPP 蓝牙联调、RXD 电平保护、12MHz 2400bps 离板 AT 配置回读、探头/按键/保护/水泵实测 | `HARDWARE_PENDING` | 本机未接入实物电路板，仅可执行软件与 8052 机器码仿真验证 |
