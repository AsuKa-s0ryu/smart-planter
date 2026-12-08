# Smart Planter 动效与界面性能实测报告

> 实测日期：2026-12-08  
> 测量脚本：`D:\温度计PCB\smart_planter_phase3_work\record_phase7_demos.py`  
> 原始测量数据：`D:\温度计PCB\smart_planter_phase3_work\phase7_media\motion_perf_and_video_report.json`  
> 测试环境：Windows · Python 3.12.4 · PySide6 6.8.3 · 1366×768 逻辑窗口全帧软件光栅化 (`QWidget.grab()`) 采样。

---

## 一、核心性能指标实测汇总

| 应用 | 运行工况 | 活跃 `QTimer` 数 | 动效运行态 | 平均单帧渲染耗时 | 平均 CPU 耗时/帧 | Python 堆峰值增量 (`tracemalloc`) |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| **Office** | 水泵运行 + 闹钟响铃（全动效活跃） | 6（含 3 个核心业务/保鲜定时 + 3 个动效定时） | `schematic=True`, `alarm=True`, `freshness=True` | **13.63 ms** | 19.79 ms | **0.04 MB** |
| **Office** | 开启「减弱动效」开关 | **3**（0 个动效定时器） | `schematic=False`, `alarm=False`, `freshness=False` | **12.97 ms** | 16.67 ms | **0.02 MB** |
| **Office** | 窗口隐藏 / 最小化 | — | `schematic=False`, `alarm=False`, `freshness=False` | 0（动效完全挂起） | — | — |
| **CareBloom** | 自动补水（轻柔动效活跃） | **2**（1 个保鲜看门狗 + 1 个场景定时） | `scene=True` | **23.07 ms** | 17.19 ms | **0.02 MB** |
| **CareBloom** | 开启「静态无动效」模式 | **1**（仅保鲜看门狗，0 个动效定时） | `scene=False` | **13.19 ms** | 10.94 ms | **0.00 MB** |
| **CareBloom** | 低温保护激活态 | — | `scene=False`（保护态自动静止） | 0（零场景动画） | — | — |
| **CareBloom** | 窗口隐藏 / 最小化 | — | `scene=False` | 0（动效完全挂起） | — | — |

> 说明：表中「单帧渲染耗时」与「CPU 耗时/帧」均在基准测试中对整个 `1366×768` 主窗口执行了完整 `QWidget.grab()` 离屏位图抓取（用于同时验证无卡顿渲染与合成视频），实际桌面局部脏矩形重绘开销显著低于整窗抓取耗时。

---

## 二、关键工程约束核查结果

1. **定时器数量严格受控（零泄漏）**：
   - Office 在最高负载（水泵+闹钟+实时脉冲同时活跃）下仅运行 3 个界面动效 `QTimer`；关闭动效或最小化窗口时全部停止，回落至 0 个界面动效定时器。
   - CareBloom 仅使用 1 个低频场景定时器驱动全部植物与水滴状态，静态模式或最小化窗口下彻底归零。
2. **内存占用与零增长确认**：
   - 连续帧渲染期间，两套应用 Python 堆峰值增量仅为 `0.00 MB ~ 0.04 MB`，无 `QPainterPath` / `QPixmap` / 定时器对象累积泄漏。
3. **异常与保护优先（安全不炫技）**：
   - Office 传感器故障 / 数据过期 / 协议失配时自动停摆动态水流与脉冲动画，将注意力 100% 集中在红色/琥珀故障诊断信息上。
   - CareBloom 低温保护、故障或离线态自动终止摆动与水滴动画，静态展示护盾与明确文字指引。
4. **窗口不可见零空转**：
   - 两套主窗口与自定义绘制控件均正确重写 `hideEvent` / `showEvent` 与切换逻辑，窗口隐藏或切离非当前页时自动暂停关联动效定时器，不空耗笔记本电量与 CPU。
5. **自动化单测覆盖**：
   - Office `tests/test_ui_motion.py` 与 Elderly `tests/test_ui_motion.py` 已把「减弱动效/静态模式开关」「隐藏窗口停表」「故障/低温态自动静止」「实时遥测驱动动画」固化为回归断言。
