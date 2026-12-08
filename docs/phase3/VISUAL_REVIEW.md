# Smart Planter Phase 7 视觉与交互独立复审报告

> 复审日期：2026-12-08  
> 复审方法：真实 PySide6 窗口多状态/多页面/多分辨率/高 DPI 渲染截图逐张目视审查 + 问题定位与源码修复 + 多轮复拍验证 + 35 秒动态交互实录。  
> 产物存档目录（D 盘）：
> - 截图轮次存档：`D:\温度计PCB\smart_planter_phase3_work\visual_review\{round1,round2,round3_final}\{office,elderly}\`
> - 动态演示录屏：`D:\温度计PCB\smart_planter_phase3_work\phase7_media\{Office_动态交互演示_DEMO.mp4,CareBloom_动态交互演示_DEMO.mp4}`

---

## 一、复审覆盖矩阵（每轮 25 张真实渲染截图）

### 1.1 Office 办公版（10 个核心场景）
1. `office_1366_overview_live_pump_alarm.png` — 1366×768 实时在线 + 水泵运行 + 闹钟响铃复合态
2. `office_1366_overview_reduce_motion.png` — 1366×768 开启「减弱动效」模式
3. `office_1366_overview_fault.png` — 1366×768 传感器故障异常态（动效暂停、故障节点标红）
4. `office_1366_overview_stale_expired.png` — 1366×768 数据过期态（状态清晰降级）
5. `office_1366_overview_wrong_product.png` — 1366×768 接入 `0x21` 老年人版设备时的跨产品拦截提示
6. `office_1366_trends.png` — 1366×768 数据趋势页（1Hz 真实采样 + 45 秒通信中断真实 NaN 断线验证）
7. `office_1366_watering.png` — 1366×768 浇水记录与分页导出页
8. `office_1366_parameters.png` — 1366×768 2×2 只读设备参数分组页
9. `office_1366_diagnostics.png` — 1366×768 通信、协议与数据库诊断矩阵页
10. `office_1920_overview_live.png` — 1920×1080 大屏自适应排版验证

### 1.2 安心养护｜CareBloom 老年人版（15 个核心场景）
1. `elderly_1366_home_normal.png` — 1366×768 舒适正常态
2. `elderly_1366_home_watering.png` — 1366×768 正在自动补水态（水滴动效 + 倒计时）
3. `elderly_1366_home_cooldown.png` — 1366×768 补水后渗透等待态
4. `elderly_1366_home_cold_protection.png` — 1366×768 低温保护态（静态护盾 + 清晰安抚提示）
5. `elderly_1366_home_high_watering.png` — 1366×768 高温提醒与自动补水并发态
6. `elderly_1366_home_retry_lock.png` — 1366×768 3 次补水上限锁定态（指引长按 S2）
7. `elderly_1366_home_sensor_fault.png` — 1366×768 传感器异常态（静止标示）
8. `elderly_1366_home_offline.png` — 1366×768 离线/未连接态
9. `elderly_1366_care_flow_active_3of3.png` — 1366×768 自动养护过程页（3/3 周期进行中）
10. `elderly_1366_care_flow_paused.png` — 1366×768 自动养护过程页（保护暂停态）
11. `elderly_1366_reminders.png` — 1366×768 提醒与养护记录时间线页
12. `elderly_1366_help_keys.png` — 1366×768 实体按键图解与使用帮助页
13. `elderly_1920_home_normal.png` — 1920×1080 大屏缩放验证
14. `elderly_910x510_dpi150_home.png` — 150% DPI 等效逻辑分辨率验证
15. `elderly_680x420_dpi200_home.png` — 200% DPI 极限逻辑视口验证

---

## 二、三轮独立审查发现的问题与闭环修复记录

### Round 1 审查发现与修复（共 9 项缺陷全部闭环）

| 编号 | 所属产品 | 缺陷现象（Round 1 实拍定位） | 根因与修复措施 |
| :--- | :--- | :--- | :--- |
| VR-01 | Office | 1366×768 实时总览右侧 `DeviceSchematicWidget` 与下方 9 行状态明细垂直重叠 | 将右侧状态明细重构为紧凑 2 列键值网格，并收紧示意图高度区间至 `166..228px` |
| VR-02 | Office | 趋势图右侧 Y 轴标签过长出现边缘轻微裁切 | 精简 Y 轴标签为 `'土壤 ADC'` 并调整右侧轴边距，确保零裁切 |
| VR-03 | Office | 演示脚本切换页面时侧边栏导航焦点状态未与目标页同步 | 统一通过导航点击/同步接口更新按钮 `checked` 与视觉高亮状态 |
| VR-04 | Office | 趋势页首轮种子数据点间隔 `>3s` 触发了合法的 `>3.0s` NaN 断线逻辑，导致未形成连续曲线对比 | 使用真实 1Hz 采样节拍构造演示历史并在中间注入明确 45 秒通信中断，同时展示连续平滑与真实断线 |
| VR-05 | Elderly | 200% DPI (`680×420`) 下顶栏横向控件挤压导致按钮与标题文字压扁 | 将 `main_window.py` 顶栏改造为响应式 `QGridLayout`，宽度 `<960px` 自动重排为双行 |
| VR-06 | Elderly | 首页次级详情卡片重复打印了主提醒横幅的完整句子，造成信息冗余 | 在 `pages.py` 中去重首页次级详情与主横幅文案，突出单一行动指引 |
| VR-07 | Elderly | Qt QSS 同时设置大圆角 `border-radius: 10px` 与厚左边框 `border-left: 5px` 产生左上/左下弧形缺口 | 在 `theme.py` 中为带左色条的卡片显式设置 `border-top-left-radius: 3px; border-bottom-left-radius: 3px;`，色条笔直利落 |
| VR-08 | Elderly | `PhysicalKeyGuideWidget` 按键标签胶囊窄屏下发生异常折行 | 在 `care_widgets.py` 胶囊标签上强制 `setWordWrap(False)` 并预留足够内边距 |
| VR-09 | Elderly | 高温提醒与自动补水同时发生时，植物场景左上角仅显示单一徽章 | 在 `plant_scene.py` 增加并发态判断，清晰呈现「高温 · 正在补水」组合徽章 |

### Round 2 审查发现与 Round 3 终审修复（共 3 项细节彻底打磨）

| 编号 | 所属产品 | 缺陷现象（Round 2 实拍定位） | 修复措施与 Round 3 验证结果 |
| :--- | :--- | :--- | :--- |
| VR-10 | Office | `DeviceSchematicWidget` 底部节点框距画布底端说明文字间距略紧 | 调整垂直锚点比例（`pot_top=0.27`, `bus_y=0.65`, 节点高度 `30px`），Round 3 实拍留白均衡、层次清晰 |
| VR-11 | Office | 2 列网格中「闹钟阶段」值 `'响铃中 · 第1轮 · 剩 00:28'` 在 1366 宽度下偶发尾部省略 | 在 `main_window.py` 为「闹钟阶段」分配独占整行槽位，Round 3 实拍完整无截断 |
| VR-12 | Elderly | `680×420` (200% DPI) 极小高度视口下双行顶栏仍占较多垂直高度，压缩下方主内容区 | 为顶栏关键控件设置 `QSizePolicy.Fixed`，并在 `height < 480` 时自动应用紧凑边距与间距；Round 3 实拍首屏主状态横幅与核心读数完全可见、无挤压 |

---

## 三、35 秒真实动态交互录屏复审

使用真实 Qt 窗口逐帧渲染 + FFmpeg H.264 编码生成两套完整动态交互演示视频（均已通过 `ffprobe` 校验流完整性）：

| 视频文件 | 分辨率与帧率 | 总帧数 / 时长 | 体积 | 实录覆盖场景 |
| :--- | :--- | :--- | :--- | :--- |
| `Office_动态交互演示_DEMO.mp4` | 1366×768 · 15 fps · H.264 | 525 帧 / 35.0 s | 456,855 B (0.44 MB) | 实时总览（水流脉冲 + 闹钟响铃）→ 开启「减弱动效」即时静止 → 故障异常停动 → 趋势页（含 45s 真实断线）→ 浇水记录 → 只读参数 → 诊断矩阵 |
| `CareBloom_动态交互演示_DEMO.mp4` | 1366×768 · 15 fps · H.264 | 525 帧 / 35.0 s | 532,339 B (0.51 MB) | 温暖正常态 → 正在补水（水珠 + 倒计时）→ 渗透等待 → 低温保护静止护盾 → 自动养护进度页 → 提醒时间线 → S1–S4 实体按键交互 → 一键「静态无动效」 |

---

## 四、视觉复审结论

- **Round 3 终审通过率**：25 / 25 截图全部通过目视检查，零重叠、零文字裁切、零圆角伪影、零未实现硬件虚标。
- **双产品辨识度**：Office 的精密仪器工作站气质与 CareBloom 的日光暖米适老化陪伴气质界限分明，互不混淆。
- **结论**：**Phase 7 视觉与交互复审 PASS**，允许进入 Phase 8 全量技术回归验收。
