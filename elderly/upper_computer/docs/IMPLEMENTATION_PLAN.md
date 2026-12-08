# CareBloom Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans task-by-task. This project has explicit user authorization to work directly on main; do not create a branch or worktree.

**Goal:** 交付独立适老化 Windows 应用与保留 V1.0.2 控制行为的 Elderly 单向遥测固件。

**Architecture:** 独立0x21四类帧，经后台串口、连续性判断、设备事件与SQLite服务驱动四页原生UI。原文件不改；遥测从固定SHA输入确定性生成，UART不接收命令。

**Tech Stack:** Python3.12（兼容3.11）、PySide6、PySerial、PyQtGraph、SQLite、PyInstaller；SDCC/mcs51、GCC、uCsim。

2026-12-08 用户已明确回复“按此方案继续开发”，批准 PRODUCT、DESIGN、TECHNICAL_SPEC。下列步骤是内部执行与验证记录，不另设阶段许可。生产实现前已读 writing-plans 与 subagent-driven-development；由主执行者处理PC与整合，一个固件执行者处理独立固件目录，审查角色只读，避免多个实现者编辑同一文件。

## Task 1：冻结协议与原文件保护

**Files:** `docs/PROTOCOL.md`、`protocol/frame.py`、`tests/test_protocol.py`；固件独立目录 `elderly/firmware/telemetry/`。

- [x] 固定四种payload长度为32/27/11/19、类型1/2/3/4、事件码；精确字段按固件方案表写入PROTOCOL。
- [x] 先建立CRC、分包、粘包、错产品、坏长度和序号回绕测试，运行确认因模块未实现而失败。

```python
assert crc8(b"123456789") == 0xF4
parser = StreamParser(demo=False)
assert parser.feed(frame[:7]) == []
assert len(parser.feed(frame[7:] + frame)) == 2
assert StreamParser(demo=False).feed(demo_frame) == []
```

- [x] 实现有界解析器；错误Office帧单独计数，CRC错误滑动同步，8位序号不能冒充重启证明。
- [x] 执行 `python -m pytest tests/test_protocol.py -q`，预期全部通过；核对C输出向量与Python模型一致。

## Task 2：状态、连续性、历史与设备档案

**Files:** `services/care_state.py`、`services/continuity.py`、`services/monitor.py`、`database/store.py`、`app/paths.py`、`tests/test_services.py`、`tests/test_store.py`。

- [x] 先写低温确认、低温未解除、高温与泵并存、第3次等待、失联、多异常并存的状态断言；测试失败后实现中文解释。

```python
assert interpret(low_pending).key != "low"
assert interpret(low_at_13).key == "low"
assert any("正在补水" in item for item in interpret(high_and_pump).details)
assert interpret(third_cooldown).key == "cooldown"
assert interpret(normal, online=False).key == "offline"
```

- [x] 先写三帧积压、正常255→0、uptime回退重启、无有效数据3秒、墙钟回退的连续性测试，再实现同步与分段。
- [x] 先写源与设备隔离、重开、空值、1001事件稳定分页及CSV原始字段测试，再实现SQLite事务与索引。
- [x] 事件只由明确START/STOP配对；事件缺口、失联、重启后不配成完整区间；UTC和设备tick分别存储。

```python
assert incomplete_watering["end_tick"] is None
assert incomplete_watering["duration"] is None
assert reopened.sample_count() == saved_count
assert all(row["profile_id"] == active_profile for row in page.rows)
assert page.has_more
```

- [x] 运行 `python -m pytest tests/test_services.py tests/test_store.py -q`，记录通过数；校验查询计划、10万样本和全无效曲线点数有界。

## Task 3：串口与独立演示器

**Files:** `communication/worker.py`、`tools/simulator.py`、`tests/test_communication.py`、`tests/test_simulator.py`。

- [x] 先用注入串口测试打开不等于连接、后台线程不写MCU、3秒过期、重连清段、停止可退出。
- [x] 实现COM扫描、可选波特率、有限读批次、单调接收时间、重连与异常信号；主界面另有独立过期检查。
- [x] 建立20类明确DEMO场景，并以原控制规则核对确认时间、回差、次数、冷却与静音；快速切换不能混入真实库。

```python
assert len(SCENARIOS) >= 20
assert demo_sample.demo is True
assert fake_serial.writes == []
assert worker_stopped_without_terminate
```

- [x] 运行通信、模拟器和隔离回归；错误产品场景应产生“检测到办公版设备”而非CRC错误。

## Task 4：四页原生UI与图表

**Files:** `ui/theme.py`、`ui/components.py`、`ui/main_window.py`、`ui/pages.py`、`charts/series.py`、`charts/widget.py`、`app/main.py`、`run.py`、`tests/test_ui.py`。

- [x] UI改动前读取impeccable craft-floor；以DESIGN为准，不复制Office UI。
- [x] 先写Qt离屏测试：无数据首页未知、失联清正常、源切换清视图、四页导航、窗口缩小后可滚动、表单无远程泵控件。
- [x] 实现顶部品牌、四大导航、完整状态区、温度与土壤、真实阶段和最近事件；历史、提醒、帮助与折叠诊断各司其职。
- [x] 将归约、历史与CSV移出GUI线程；独立250ms看门狗用原始接收单调时间，不被慢写库延后。

```python
window.show_snapshot(normal, received_mono=clock() - 4)
assert "未知" in window.home.title.text()
assert "远程开泵" not in window.visible_control_texts()
assert window.all_pages_reachable_by_keyboard()
```

- [x] 实际运行Qt与演示，修正字体、换行、焦点、滚动和并发退出；图表量纲分开，缺失段断开。

## Task 5：独立遥测固件与资源验证

**Files:** `elderly/firmware/telemetry/generate.py`、`telemetry.h`、派生C与控制头、`build.py`、`simulate.py`、`tests/`、`release/BUILD_REPORT.json`及双HEX。

- [x] 先写主机测试验证真实来源与每条停止路径、快照注入ISR、有界重读、TI背压、单槽溢出计数；失败后实现。
- [x] 生成器保护原SHA、唯一锚点、可重入；hook不改变原条件和状态赋值。Timer2仅增加时基高字与截止邮箱，不做发送或通用CRC。
- [x] 将原控制测试在外部副本分别针对原核心、派生核心编译运行，逐tick差分全部c字段并回归真实UI/ISR抽取断言。
- [x] 实编译两频率并记录ROM、idata、overlay、栈；检查无外部RAM及新增临界区周期。超8KB不发布HEX，不删保护换空间。
- [x] 用实际8052镜像截取UART，按PC协议校验；前台阻塞验证Timer2仍关泵，恢复后邮箱仅生成一次停止事件。测试循环放8KB外，不能覆盖合法程序。

```python
assert report["code_bytes"] <= 8192
assert report["external_ram_bytes"] == 0
assert decoded_status.product == 2
assert pump_pin_is_off_after_deadline
assert all_original_and_derived_control_states_equal
```

- [x] 主执行者先审规格覆盖，再安排独立质量审查；问题修复并重跑针对性验证后标完成。

## Task 6：打包、视觉验收、文档与main同步

**Files:** `run.bat`、`run_demo.bat`、`setup.bat`、`build_exe.bat`、`tools/build_exe.py`、`tools/gui_check.py`、`README.md`、`docs/HARDWARE.md`、`TEST_REPORT.md`、`DEVELOPMENT_REPORT.md`、截图与交付清单。

- [x] 使用已有依赖构建独立CareBloom EXE，产物保留D盘但不入Git；验证frozen真实启动与演示，不只检查文件存在。
- [x] 捕获并查看1366×768、1920×1080关键状态及四页；另测100/125/150%逻辑工作区、DPR、焦点、滚动。独立视觉评审修复后复看。
- [x] 汇总实际运行命令、通过数、资源、原SHA、未完成实物项及硬件风险；报告不复制Office的测试结果。
- [x] 执行完整相关测试、hash核对和 `git diff --check`。确认只有新增范围后提交main；fetch比较远端，正常push，不force。
- [x] push后重新读取远端提交和目录，记录实际SHA及核对范围；若网络或权限失败，保留本地成果并如实写未同步。

```powershell
git diff --check
git status --short
git fetch origin
git rev-parse HEAD origin/main
```

## 执行状态

软件与固件阶段已经执行，实际55项PC测试、原控制及机器码、压力与视觉复验见TEST_REPORT；本计划的接口示意以实际tests和Qt独立审查为准。实物仍待验收。Git发布最后两步已按实际push和233文件远端树核对完成，见GIT_DELIVERY.json。
