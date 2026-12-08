# CareBloom 已实现设计记录

记录日期：2026-12-08。对象为 `elderly/upper_computer/` 的 PySide6 / Qt Widgets 原生 Windows 应用，模式为 Operate。

[PRODUCT.md](../PRODUCT.md)、[DESIGN.md](../DESIGN.md) 是实现前写定并经用户“按此方案继续开发”确认的产品与视觉权威。本记录从当前代码提取实现事实，补充 [sidecar](../.impeccable/design.json)，保留已确认规范原文。这里的提取与哈希核对不构成实物联调、完整可访问性或老人可用性验收。

## 来源与适配方式

| 证据 | 本记录用途 |
|---|---|
| [PRODUCT.md](../PRODUCT.md) | 产品、数据真实性、操作与可访问性目标 |
| [DESIGN.md](../DESIGN.md) | 已批准色彩表、字号、组件和窗口规范 |
| [SURFACE.md](SURFACE.md) | Operate 表面契约、原生 Qt 适用范围 |
| [ui/theme.py](../ui/theme.py) | QSS 的实际颜色、字号、圆角、状态、边框 |
| [ui/components.py](../ui/components.py) | 通用按钮、面板、QLabel、原创 SVG、记录列表 |
| [ui/pages.py](../ui/pages.py) | 四个页面、首页读数、五阶段、只读详情 |
| [ui/main_window.py](../ui/main_window.py) | 窗口、导航、滚动、来源与新鲜度 |
| [ui/connection.py](../ui/connection.py) | 连接弹窗滚动、底部按钮、字段可访问名称与placeholder调色板 |
| [charts/widget.py](../charts/widget.py) | 两张趋势图、图例维度、阈值、缺失段与悬停 |
| [app/main.py](../app/main.py) | 系统字体注册与应用默认字号 |
| [tools/gui_check.py](../tools/gui_check.py) | 实际 Qt 演示场景截图方式、元数据与代码摘要范围 |

采用 Impeccable document 的实际代码提取与 schemaVersion 2 sidecar 结构。Context 启动器此前失败，本次未重试，直接读取既有上下文。没有重新选择视觉方向，没有刷新、覆盖或合并已批准的 DESIGN。

规范目前以 Markdown 表格和正文表达 token，没有 YAML frontmatter。因此 sidecar 不创建第二套 `tokens`、不伪造 `refersTo` 引用。颜色角色元数据沿用已批准表格的 token 名；精确值仍以该表为权威。没有合成实际 Qt 未使用的 tonal ramp，也没有把实现辅助色提升为批准规范。

sidecar 的 HTML/CSS 是供设计面板显示的自包含 **Qt/QSS 预览转译**，不是产品实现或运行验收。它解析实际 QSS 的数值，使用内联 SVG，不引用 Web 框架、远程资产或字体包。Qt `:focus` 在预览映射到 `:focus-visible`，`:pressed` 映射到 `:active`；真实键盘、Tab、焦点、布局、字体度量及 accessibility 仍由 Qt 验证。非交互面板不增加源代码没有的交互状态。

## 已批准色彩与实际绑定

以下是规范表与实现的核对，不是新 token 定义。批准的十项色值与 `ui/theme.py:1–3` 完全一致。

| 批准 Token | 规范／实现值 | 当前绑定 |
|---|---|---|
| background | `#F7F3E9` | 主窗口、shell、弹窗底 |
| paper | `#FFFDF6` | 普通面板、输入、默认按钮、图表 |
| ink | `#24392E` | 正文、演示标记、状态标题；按钮焦点边框 |
| primary | `#356349` | 主要按钮、checked 导航、状态线条 SVG、当前阶段边框 |
| secondary | `#56675A` | 16px 次要说明、输入边框、图表轴线、QLineEdit占位文字 |
| normal | `#E5EFDF` | 正常主状态、当前阶段、普通按钮 hover |
| cold | `#E3EBF5` | 低温主状态 |
| hot | `#FBECD3` | 高温和故障主状态、演示来源标记 |
| fault | `#A94D36` | 图表阈值／事件强调；未作为故障主状态的正文色 |
| offline | `#E8E8E4` | 离线主状态、禁用按钮、滚动条轨道 |

实现还使用以下辅助值；它们保留为代码事实，不改写规范 token 表：

| 实现值 | 使用位置 |
|---|---|
| `#D2D9CA` | `COLORS.line`；普通面板／阶段边框、禁用按钮边框 |
| `#294F3A` | primary／checked 按钮 hover |
| `#D5E5CE` | 通用按钮 pressed 规则 |
| `#71816C` | 竖向滚动条滑块 |
| `#8A5B20` | 土壤原始 ADC 曲线，与温度线区分 |

QSS 状态按真实选择器优先级生效；primary／checked 的 hover 选择器比通用 pressed 规则更具体，预览也保留这种关系。没有把单条 pressed 色表当作每种按钮在所有同时状态下的最终颜色。离线面板采用 ink 正文，没有使用规范指出对比度不足的 fault＋offline 正文组合。

## 排版、尺寸与深度

| 项目 | 实际代码值／方式 |
|---|---|
| 字体 | `Microsoft YaHei UI`、`Microsoft YaHei`；Qt 默认20个逻辑像素 |
| 系统字体处理 | `app/main.py::configure_fonts` 注册 Windows 已安装的 msyh、msyhbd、segoeui、segoeuib；不复制或分发字体文件 |
| 角色字号 | brand 30／700，heading 26／600，stateTitle 32／600，temperature 48／600，soil 34／600，secondary 16，tooltip 18 |
| 温度单位 | 数值与“℃”在同一 temperature QLabel 中，均为48；没有独立20px单位控件 |
| 按钮 | `button()` 调用 `setMinimumHeight(52)`；QSS 通用规则 `min-height:48px`，左右 padding 18、1px边框 |
| 表单 | QLineEdit／QComboBox／QDateTimeEdit／QSpinBox 的 QSS `min-height:44px`，padding 2px 10px |
| 占位文字 | QLineEdit的QSS `placeholder-text-color:#56675A`；蓝牙身份字段另设QPalette.PlaceholderText为同色 |
| 圆角 | 控件／阶段／演示标记6px，普通面板8px，主状态面板12px |
| 焦点 | QPushButton／QToolButton 为3px ink 边框；QLineEdit／QComboBox／QDateTimeEdit 为2px primary 边框 |
| 外围间距 | shell 左右28、上20、下18，shell spacing14；导航 spacing12 |
| 页面与面板 | 首页／养护／帮助 spacing20，提醒 spacing18；panel margins20,16,20,16，内部 spacing8 |
| 读数与阶段 | 温度／土壤间横距36、纵距4；五阶段间距10、各内距12,14,12,14 |
| 记录 | HistoryList 条目间16，条目内间6、内距0,4,0,12 |
| 深度 | 当前没有 QGraphicsDropShadowEffect、渐变或浮起层；通过平色、边框和排版分组 |
| 动效 | 没有 QPropertyAnimation／QVariantAnimation；导航、展开、状态更新即时发生 |

以上 px 指 Qt 逻辑像素，未再乘 Windows 缩放倍数。源码中的业务定时器（如250ms新鲜度检查）不属于动画。

## 实际组件与页面

| 组件／页面 | 当前实现 |
|---|---|
| 标签 | `label()` 使用 PlainText、自动换行及鼠标选中文字；role 属性驱动字号和颜色 |
| 主要／次要按钮 | 文本控件，通用 helper 设置中文 accessibleName、最小高52、手形指针；主要操作设置 role=primary |
| 导航 | 安心首页、今日养护、提醒记录、使用帮助四个 checkable 大按钮；只显示当前页，由 CurrentStack 避免隐藏页撑高首页 |
| 主状态面板 | 12px圆角、无边框、56×56 SVG；实际结论、解释、下一步及并存状态均为文本 |
| 读数面板 | 纸白8px边框面板；固定两列温度／土壤，测量无效或失联时显示“—”／“暂不可用” |
| 今日养护 | 五阶段，当前阶段2px主色边框；观测范围与次数边界、分页记录；趋势默认收起 |
| 提醒记录 | 记录发生／更新时间、原因、操作与当前状态；使用 HistoryList 与 Pager |
| 使用帮助 | 实体四键、连接、保护、断电、只读参数；工程诊断默认折叠；CSV 导出 |
| 连接弹窗 | 最小600×360；标题和底部连接／取消保留在滚动区外，正文可滚动；表单长行换行、三个组合框最小内容长度10并横向扩展；初始760×540上限受可用工作区减40／64约束。不发送控制命令 |
| 演示标记 | 明确显示“演示数据 · 非真实设备”，另有预置场景下拉与返回真实设备入口 |
| 图标 | `ui/components.py::SHAPES` 中原创几何 SVG，3px描边，默认主色；状态同时有文字，不依赖 emoji |

sidecar 选择主要按钮、次要按钮、文本输入、四页导航、演示标记、普通面板、首页状态、当前阶段作为可视预览。其他组件在此记录；不额外发明 Web 组件库。

图表保持上下排列的温度（℃）与原始 ADC（0–255）两个 PlotWidget，横轴为电脑收到时间，X范围联动。每图最小高255，轴字号16、曲线宽2、采样点4；细线表示分组最小／最大，`connect="finite"` 保留缺失断点。当前参数参考阈值为虚线，增加“干燥阈值／湿润阈值＋数值”标签；标签16px、纸白底，横向位置分别0.2与0.75。阈值tooltip明确这是当前阈值投影到原始ADC坐标，不是历史配置或含水率百分比。`show_series`在`setValue`后显式格式化标签文字，避免图表默认折叠时隐藏标签不随值更新而保留旧值。

底轴说明由`_time_context`补充所见区间的月-日与本地时间：同日为`MM-DD HH:MM:SS～HH:MM:SS`，跨日为两端`MM-DD HH:MM`；不声称显示年份。X范围变化信号更新两个图的底轴，随缩放／平移同步。事件竖线至多读取100个候选，悬停显示区间分组、有效范围与缺失信息。没有把 ADC 称为含水率百分比。

本次同步一次视觉纠正后的实际实现：弹窗滚动及固定底部按钮、中文字段名称、占位文字、阈值标签和底轴时间上下文。重拍截图与新来源摘要见下节，独立视觉verdict由原审查者另行给出。文档记录没有扩展为额外UI修改。

## 窗口与规范差异

| 已批准要求／方向 | 当前实现 | 记录与边界 |
|---|---|---|
| 720×450左右最小窗口；小屏滚动 | MainWindow minimumSize720×450，QScrollArea 垂直滚动，横滚关闭 | 代码值已核；低于最小宽度的可达性不能由窗口缩小证明 |
| 约1000逻辑像素时导航可2×2 | 窗口宽<1000时2列，其余4列 | 已实现；断点作用于导航 |
| 首页双栏在窄屏改为单栏 | 温度／土壤 QGridLayout 始终两列；五阶段也始终一行 | 尚无相应重排逻辑；本次不修UI，不宣称此条完全实现 |
| 小屏允许状态28、温度40；次要至少16 | 实现始终状态32、温度48、次要16 | 字号未缩小；以滚动和换行保留内容 |
| 温度单位20px | 当前同一48px QLabel | 尺寸差异留档 |
| 页面边距24～32、区域间距24 | shell左右28、上下20／18；页面间距18／20 | 实现采用更紧的上下与区域间距，未经本记录重新批准 |
| 关键状态区允许极轻阴影 | 全部为平面，无阴影 | 代码事实；没有为“补齐规范”新增特效 |
| 所有主要控件至少52、宽至少52 | helper按钮设最小高52；表单QSS最小高44；没有统一最小宽52设置 | 不能扩展为所有表单已满足52或所有控件宽已验收 |
| 选中不能只变颜色 | 原生 checkable 状态与色彩变化；未见附加选中图形／文案标记 | 须由视觉及可访问性审查评估，不用 sidecar 的 aria-current 冒充原生补全 |
| 清晰Tab、中文可访问名称 | 按钮、状态标题、演示场景、导出类型及连接弹窗四个字段有显式中文名称；未见统一setTabOrder | P3保留项：默认Qt焦点链与真实辅助技术仍需实际验证，不宣称全部控件已覆盖 |

这些是规范与实现的并列记录。已批准 DESIGN 继续保留权威，没有因代码现状而静默降低验收标准；视觉评审和后续修正由独立流程处理。

## 截图与哈希核对

证据目录：[screenshots_review](D:/温度计PCB/elderly_phase2_20261208/screenshots_review)。截图来自实际 Qt Widgets 离屏渲染，source 为 `DEMO checked-controller fixtures injected into actual Qt widgets`，不是 HTML、效果图或真实设备。当前目录有36张PNG与6份capture元数据，全部记录 `platform=offscreen`。

| 请求尺寸与缩放 | 已有capture条目 | 覆盖 |
|---|---:|---|
| 1366×768，100% | 12 | 八个关键首页状态与care／reminders／help／trend |
| 1920×1080，100% | 12 | 同上 |
| 1366×768，125%、150% | 各3 | normal／help／trend |
| 1920×1080，125%、150% | 各3 | normal／help／trend |

1366÷1.5被 Qt 验证脚本四舍五入为911逻辑像素，故150%输出宽1367、逻辑尺寸911×512；保留真实尺寸，不声称每张物理宽都恰为1366。演示来源标记由实际 MainWindow 创建；单张截图的视觉充分性由另一个新鲜审查者核验，本次只做代码、token与记录核对。

视觉纠正后原路径的36张PNG及6份capture元数据已重拍。本次重新计算新 `SOURCE_HASHES.json` 列出的23个源文件，逐项一致；6份capture共36条 `app_code_sha256` 与重新计算摘要全部一致，PNG文件存在且物理尺寸与元数据逐项匹配。

```text
application-code SHA-256
d18b4feeed3486a730584505ee5fe8b9c34d125c68de73c4a943d9250906725e
```

摘要算法沿用 gui_check：对已列源文件的SHA-256字典执行 `json.dumps(..., sort_keys=True)` 后再SHA-256。范围是 app、ui、charts、protocol、services、database、communication 的23个根层Python文件；不覆盖 tools/simulator、截图生成工具、整个仓库或PNG像素。上述新摘要反映视觉纠正后的代码；本次说明和sidecar刷新没有再次修改源文件。

本次开始读取时的批准文本SHA-256如下；完成后再次核对一致：

| 文件 | SHA-256 |
|---|---|
| PRODUCT.md | `60e3c5c02e87bf46b3e6a435ee54f3f2b585fc7eeffa795eff9443747e704df0` |
| DESIGN.md | `3f526f2127fac76140c96a14ffd32e3fdb1a0ac2ed525131c086acb877a32b3a` |
| docs/SURFACE.md | `cbdac74b3ee77151907639b2b3da5f1838cc46c62e3e14e6e281dffe00da0ef0` |

## 本次验证结果与保留项

本次记录文件已验证：JSON可解析，schemaVersion为2；没有旧版tokens数组、虚构frontmatter引用、远程资产或未展开的框架CSS；预览用到的色值和核心尺寸均能定位到实际QSS／组件代码；批准文本哈希未改，当前23个应用源文件与纠正后的截图源清单一致。本次文档刷新未改UI、Git或批准规范，没有安装依赖、使用图像生成或分发系统字体。

此记录不替代后续独立截图视觉结论、Windows真实显示设置下的100／125／150%运行、键盘与NVDA验证、真实老人可用性及HC-05／探头／水泵实物联调。本次没有重跑GUI和硬件测试；已有截图的覆盖由其真实元数据限定，不外推为全部状态在所有缩放下均已验收。
