---
name: "Office 智能花盆监测台"
description: "Windows 本地只读遥测，以温润浅底承载清晰的设备状态与历史事实。"
colors:
  background: "#f4f3ec"
  surface: "#fffef9"
  forest: "#204e3d"
  text: "#283e34"
  secondary: "#5e7165"
  line: "#dce3d8"
  sage: "#dfeadd"
  amber: "#9a610b"
  red: "#b23c37"
  sidebar-text: "#d9e9dd"
  sidebar-muted: "#c5dccd"
  control-border: "#c7d2c7"
  control-hover: "#e9efe4"
  control-hover-border: "#8da792"
  control-pressed: "#dae6d7"
  focus: "#487d60"
  disabled-text: "#7b887f"
  disabled-background: "#ebece5"
  primary-hover: "#31634d"
  nav-hover: "#2e5f49"
  nav-hover-text: "#ffffff"
  banner-background: "#e4eddf"
  warning-background: "#f6e9cc"
  warning-text: "#80500b"
  ok: "#286444"
  table-alternate: "#f5f6ef"
  table-header: "#edf1e7"
  table-header-text: "#49614f"
  scroll-handle: "#a5baa6"
  chart-axis: "#bccbbb"
  chart-temperature: "#2e6c50"
  chart-adc: "#557e69"
  chart-dry: "#aa7826"
  chart-wet: "#93aa91"
  chart-crosshair: "#7f9987"
  chart-empty: "#728476"
  event-fault: "#b95147"
  event-watering: "#759485"
  event-other: "#c19c58"
typography:
  metric:
    fontFamily: "Segoe UI, Microsoft YaHei UI"
    fontSize: "31px"
    fontWeight: 600
  headline:
    fontFamily: "Microsoft YaHei UI, Segoe UI"
    fontSize: "25px"
    fontWeight: 700
  brand:
    fontFamily: "Microsoft YaHei UI, Segoe UI"
    fontSize: "22px"
    fontWeight: 700
  title:
    fontFamily: "Microsoft YaHei UI, Segoe UI"
    fontSize: "15px"
    fontWeight: 600
  body:
    fontFamily: "Microsoft YaHei UI, Segoe UI"
    fontSize: "13px"
  label:
    fontFamily: "Microsoft YaHei UI, Segoe UI"
    fontSize: "12px"
  detail:
    fontFamily: "Microsoft YaHei UI, Segoe UI"
    fontSize: "11px"
rounded:
  field: "6px"
  control: "7px"
  nav: "8px"
  card: "12px"
  scrollbar: "4px"
spacing:
  metric-gap: "2px"
  chart-gap: "5px"
  control-gap: "9px"
  panel-gap: "10px"
  overview-gap: "12px"
  panel-block: "14px"
  page-top: "16px"
  panel-inline: "16px"
  metric-inline: "17px"
  page-inline: "22px"
components:
  button-primary:
    backgroundColor: "{colors.forest}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
    padding: "7px 13px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    padding: "7px 13px"
  button-secondary-hover:
    backgroundColor: "{colors.control-hover}"
  button-secondary-pressed:
    backgroundColor: "{colors.control-pressed}"
  button-disabled:
    backgroundColor: "{colors.disabled-background}"
    textColor: "{colors.disabled-text}"
  field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.field}"
    padding: "6px 9px"
  navigation:
    backgroundColor: "transparent"
    textColor: "{colors.sidebar-muted}"
    rounded: "{rounded.nav}"
    padding: "11px 16px"
  navigation-selected:
    backgroundColor: "{colors.sage}"
    textColor: "{colors.forest}"
  panel:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.card}"
    padding: "14px 16px"
  metric:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.card}"
    padding: "12px 17px"
  banner:
    backgroundColor: "{colors.banner-background}"
    textColor: "{colors.forest}"
    rounded: "{rounded.control}"
    padding: "7px 12px"
  banner-warning:
    backgroundColor: "{colors.warning-background}"
    textColor: "{colors.warning-text}"
---

# Design System: Office 智能花盆监测台

## Overview

**Creative North Star: "温润的设备观察台"**

这是对现有 Windows PySide6 界面的 code-led 记录。象牙白工作区、森林绿侧栏与主操作、鼠尾草选中面来自用户已确认方向；灰绿文字与琥珀警告维持明亮办公室中的持续观察密度。中文标签、器件名称和单位是视觉系统的一部分。名称描述已建成界面，不引入新的品牌或视觉世界。

层级依靠浅底、轻边框、固定导航和少量大数值建立。状态必须同时给出文字与颜色；当前数据、历史记录和演示来源始终可区分。Office 是本次范围，界面只读遥测；不把板上控制变成上位机操作。

**Key Characteristics:**

- 温润象牙白与克制森林绿，鼠尾草辅助分层。
- 中文桌面监测密度，数值、单位、时间与数据来源清楚。
- 轻边框、圆角卡片、平面层级，无装饰性入场动画。
- 故障、警告、过期与演示状态保留明确文字。

记录日期为 2026-12-07。事实依据：`PRODUCT.md`、`docs/SURFACE.md`、`ui/theme.py`、`ui/components.py`、`ui/main_window.py`、`charts/widget.py`；字体入口另核对 `app/main.py`，状态、断线曲线与浇水三态另核对 `services/diagnostics.py`、`charts/series.py`、`database/store.py`。前置文档不存在，本次新增；未引入外部品牌规范。最终截图证据位于核对目录 `office_gui_final`：两个目标尺寸各五页，另有 1366 过期态、切换真实来源后的空趋势与空浇水表、切回演示的趋势恢复、故障终止原因保留，共 15 张，DPR 为 1、像素尺寸已严格校验；替代早期离屏环境字形缺失的截图。

UI 独立复核 verdict 为 **ship**；本轮仅将原有“来源切换残留旧数据”和“故障原因被普通停止提示覆盖”两项标记为 resolved。该结论针对当前 PySide6 界面及演示/来源隔离行为，不构成实物硬件验收；真实设备与真实桌面交互的验证范围仍需以相应证据为准。

## Colors

颜色原值以文件顶部 tokens 为准；以 `ui/theme.py` 的 `COLORS` 与 QSS、`charts/widget.py` 的画笔为实现来源。

`.impeccable/design.json` 中每个色条的八阶 OKLCH ramp 是供工具预览的派生色阶，不是应用已使用或新增获准的颜色；现有实现没有完整色阶。sidecar 不重复 primitive token 定义。

### Primary

- **森林绿**（`forest`）：固定左导航背景、连接主操作、当前导航文字与选中标签页下划线；不是传感器健康状态本身。
- **森林绿悬停**（`primary-hover`、`nav-hover`）：分别用于主按钮和侧栏导航的即时悬停反馈。
- **有效状态绿**（`ok`）：器件诊断有效状态文字；必须配合具体状态名称。

### Secondary

- **鼠尾草绿**（`sage`）：当前导航、表格选中行与下拉选项的选择面。
- **浅叶绿**（`banner-background`、`control-hover`、`control-pressed`）：来源/信息横幅和普通控件交互层；不扩展为额外品牌色。
- **曲线双绿**（`chart-temperature`、`chart-adc`）：温度与 ADC 的实线；以轴标题与单位识别量纲。

### Tertiary

- **琥珀**（`amber`、`warning-background`、`warning-text`）：诊断警告文字、警告/演示横幅；横幅和诊断文字使用各自原值。
- **故障红**（`red`）：当前硬件故障；`event-fault` 是历史故障标线，保留区别。
- **阈值与事件色**（`chart-dry`、`chart-wet`、`event-watering`、`event-other`）：分别表达 ADC 干/湿阈值、浇水和其他事件；配合线型与提示文字。

### Neutral

- **温润象牙白**（`background`）：主工作区底色。
- **浅象牙白**（`surface`）：连接栏、卡片、控件、表格与绘图区。
- **深灰绿 / 次级灰绿**（`text`、`secondary`）：正文和补充说明；`sidebar-text`、`sidebar-muted` 是深底上的浅色文字。
- **轻边框**（`line`、`control-border`）：卡片与控件的结构边界；悬停边框为 `control-hover-border`。
- **表格与滚动层**（`table-alternate`、`table-header`、`table-header-text`、`scroll-handle`）：交替行、表头、表头文字与滚动条手柄。
- **禁用层**（`disabled-background`、`disabled-text`）：通用按钮禁用态；不等同于只读参数。
- **图表辅助层**（`chart-axis`、`chart-crosshair`、`chart-empty`）：坐标轴、关联悬停竖线、空状态文字。

**The State Evidence Rule.** 绿色健康、琥珀警告和红色故障必须附有文字证据；森林绿导航与主操作不表示设备已连接或当前数据有效。

**The Freshness Rule.** 超过 3 秒无有效帧或链路停止后，当前指标显示 `—` 与过期说明，当前参数/状态失效，最近有效时间保留；历史图仍可阅读，不能用旧值继续表达实时状态。

## Typography

**Body Font:** Microsoft YaHei UI，回退 Segoe UI。应用入口另设置 Microsoft YaHei UI（9pt），主题 QSS 将一般界面字号设为 body token。

**Metric Font:** Segoe UI，回退 Microsoft YaHei UI。代码未显式设置等宽数字、等宽字体、字距或行高；不要把这些描述为已实现能力。中文字符缺失必须检查本机字体与 Qt 字体解析，不能用替换业务文字绕过。

首次 offscreen 测试环境未解析到字体，已通过测试加载现有 Windows 系统字体修复；最终 Qt 证据为两尺寸共 15 张截图，中文、数字与单位可正常显示，UI 独立评审另行记录。`tools/gui_check.py` 仅在 offscreen 测试中使用 QFontDatabase 加载本机已有 `C:\Windows\Fonts` 下的 Microsoft YaHei / Segoe UI 字体；未复制、打包或分发系统字体。应用继续使用 Windows 已安装字体，不将这些字体文件纳入交付包。

### Hierarchy

- **Metric**：实时温度、原始 ADC、工作模式与水泵状态的大读数。
- **Headline**：当前页面中文标题。
- **Brand**：侧栏 Office 名称。
- **Title**：卡片标题、诊断器件标题。
- **Body**：正文、按钮、数据单元格与状态值；主按钮和当前导航另使用字重 600。
- **Label**：次级说明、侧栏副标题、表头。
- **Detail**：指标卡中传感器与有效性说明；允许换行。

保留 `°C`、`ADC`、秒、分钟、日期时间等真实单位。未知/无效大读数用长横线 `—`，并在说明中写明原因。现有字号是功能密度关系，不追加营销式展示字体。

## Layout

原生 Qt 弹性布局；默认窗口（1440×900），最小窗口（1120×700）。左侧栏固定宽（184px），外层布局无边距、无间隙。右侧连接栏位于所有页面上方，内边距（上/下 10px，左/右 22px），控件间隙为 `control-gap`。内容边距（上 16px、右 22px、下 14px、左 22px），主纵向间隙为 `panel-gap`。

总览四个指标卡等权横排，卡片最小高（104px）。中部曲线面板与状态面板伸展权重（3:1）；状态面板宽度范围（265–350px）。双曲线上下等权，图间距为 `chart-gap`，每图最小高（100px）。底部“最新事件 / 最近浇水”标签区最高（145px）。普通面板内边距见 panel token；状态行竖间距（13px），参数行（19px），诊断行（17px）。未显式设置的子布局间隙沿用 Qt 样式，不能把它们伪装成已定义的 spacing token。

在 1366×768 保持侧栏、单行连接栏、四指标、双曲线与右侧状态；可用绘图区随窗口收缩，文字说明按已有 word-wrap 换行。在 1920×1080 保持同一信息结构，状态面板最多（350px），新增空间主要交给图表、表格和纵向内容。两者是验收尺寸，不是 CSS/Qt 断点；现有代码没有随宽度折叠导航或改排卡片的逻辑。两个尺寸均已有 `office_gui_final` 下的五页截图，中文、数字与单位可读；离屏截图不代替真实桌面的键盘焦点、缩放和平移交互验证。

图表左轴宽（58px），底轴高（26px）；ADC 纵轴初始范围（0–255，padding 0.03）。表格按内容确定列宽，最后一列伸展，行高（29px），整体最小高（85px）。保留这些数据阅读空间，不压缩为装饰性小图。

## Elevation & Depth

界面无自定义阴影、模糊或浮起动效。深森林绿侧栏、象牙白工作区和浅象牙白表面建立色调层级；卡片（1px）轻边框与连接栏底边提供结构。悬停、按下、焦点和状态变化立即反馈；代码没有定义过渡时长或 easing。下拉、日历和系统文件对话框的原生弹层由 Qt/Windows 提供，不将其系统外观记录为自定义阴影 token。

## Shapes

卡片与指标统一使用 card 圆角；控件、横幅、导航、输入框使用各自 rounded token。普通按钮/输入边框为（1px）；一般焦点规则使用（2px）边框。表格不显示网格，依靠交替行和表头底边分组。竖滚动条宽（9px），手柄最小高（25px）。图标是（24×24）viewBox 的描边 SVG，线宽（1.7），圆线帽与圆连接；导航默认图标尺寸（22px）。不添加照片、渐变或额外图形资产。

## Components

### Buttons

普通操作为浅象牙白按钮，主操作为森林绿按钮；内边距与圆角见 tokens，内容最小高（20px）。普通按钮悬停改变底色与边框，按下改变底色；主按钮悬停使用专属森林绿。主连接按钮的文字随来源/状态变为“连接设备”“开始演示”“连接演示串口”“停止监测”或“正在断开…”，不要把停止监测误写为停止水泵。

通用禁用按钮使用禁用色和轻边框；连接切换、导出进行时等沿用真实 `setEnabled` 状态。`#primary` 的背景/文字/边框色有更高 QSS 特异性，不能宣称其禁用外观必然与普通按钮相同。

### Inputs / Fields

来源、端口、波特率与时间范围使用原生 QComboBox / QDateTimeEdit；浅象牙白、轻边框、field 圆角与 tokens 中的内边距。端口可手输，宽度范围（160–205px）；日期时间输入最小宽（182px），格式 `yyyy-MM-dd HH:mm`。

QPushButton、QComboBox、QDateTimeEdit、QCheckBox 的通用 `:focus` 规则是（2px）focus 色边框；这是 Qt 焦点态，不是 CSS `:focus-visible`。主按钮与导航更具体的 QSS 可以覆盖边框颜色或边框本身；导航无单独可靠的焦点环声明，键盘验证不能由样式文字推定通过。非按钮禁用控件沿用 Qt 原生表现，主题未给它们新增禁用色。

### Navigation

深底左导航包括“监测总览 / 数据趋势 / 浇水记录 / 设备参数 / 设备诊断”。默认为浅灰绿文字与描边图标，悬停深绿底、白字，当前项为鼠尾草底、森林绿文字与图标、字重 600。导航按钮无边框；当前项与键盘焦点不是同一状态。底部保留“本地历史 · 只读遥测”等产品事实。没有移动端抽屉导航。

### Cards / Containers

panel 与 metric 共用浅象牙白、card 圆角和（1px）line 边框。panel 内间隙为 `panel-gap`；metric 内边距与（2px）行间隙见 tokens。数值下保留数据源与有效性说明。只读参数使用可选择文字的 QLabel、标题“设备当前参数 · 只读”和板上修改说明，不伪装为禁用表单。

### Banners / Status

正常信息横幅用浅叶绿，警告属性 `warning=true` 时改为琥珀面与深琥珀文字。诊断标签按 `severity=ok / warn / error` 着色，并写明器件/原因。温度转换中、RTC 正在确认、默认 EEPROM 配置可以是警告；不能仅因“默认配置”直接写成器件故障。

真实设备、内置演示和串口演示三个来源清晰命名；演示来源旁注“演示数据 · 独立历史库”，横幅继续显示模拟/演示说明。内置演示禁用端口、波特率与自动重连；监测运行时锁定来源等连接输入。演示/真实数据库隔离是视觉来源提示必须忠实反映的事实。

切换来源立即清空总览图和历史图的曲线/事件标线、悬停提示和关联竖线，同时清空最新事件、最近浇水与浇水记录表；先显示当前来源加载提示，再查询当前来源。切换时清除旧实时快照与旧故障原因；异步返回的不同来源结果不进入当前页面。切回演示时从演示历史恢复，不在新来源标签下短暂显示上一来源数据。

终止故障原因保留在琥珀横幅、顶栏“故障停止”、状态栏及诊断连接状态中；后续 `stopped`、worker 结束和快照刷新不将其覆盖为普通停止。重新连接尝试或切换来源时才显式清除上次原因。用户主动停止显示普通停止说明，仍使实时指标失效。

### Tables / Tabs

表格只读、整行选择、交替底色、无可见网格；选中行使用鼠尾草与森林绿文字，单元格 tooltip 保留完整内容。表头有轻底色与（1px）底边，内边距（7px）。标签页默认灰绿，当前项森林绿文字、字重 600、底部（2px）森林绿线。浇水三态在记录表和最近浇水中使用同一映射：`open` 为“浇水进行中”，`incomplete` 为“不完整”，`observed` 为“观测区间完整”。结束时间未知的已中断记录不能继续显示为进行中；备注与未知时间仍保留，不将采样观测时间展示成精确泵启停。

### Linked Trend Charts

温度与土壤原始 ADC 是上下两个独立纵轴、关联时间轴；主曲线（2px）实线，ADC 干/湿阈值（1px）虚线，事件（1px）点线。只显示横向网格（alpha 0.12）。图表支持滚轮缩放与拖动平移，悬停时两图共享（1px）竖线并输出最近采样时间、温度、ADC 和水泵状态。空图显示“暂无采样数据”；数据中断保留曲线断口。

图表最多标注最近（50）个事件，历史查询说明保留其限制。温度为 °C、土壤为原始 ADC，不能共用一个纵轴或在未标定时改成含水率百分比；AUTO 次数属于当前 AUTO 会话，不是生命周期总数。sidecar 中的 HTML/CSS 仅是跨工具静态展示，不能替代 Qt/pyqtgraph 的真实交互验收。

## Do's and Don'ts

### Do:

- **Do** 使用现有象牙白、森林绿、鼠尾草与灰绿层级，延续中文标签、器件名称和真实单位。
- **Do** 保持卡片 12px 圆角与轻边框，保留数据源、最近有效时间和状态原因。
- **Do** 以文字同时标记警告、故障终止原因、数据过期、演示来源和浇水三态。
- **Do** 在 1366×768 与 1920×1080 检查连接栏、四指标、双图、状态区与键盘焦点；中文与数字必须实际可读。
- **Do** 让只读参数可辨认，将连接/停止监测与板上泵控制的含义区分清楚。

### Don't:

- **Don't** 引入额外品牌规范、展示字体、阴影或装饰动效来覆盖现有桌面设计。
- **Don't** 将无效或过期快照保留为实时值，将默认配置、初始化或未知状态一概标红为故障。
- **Don't** 在切换来源后保留上一来源的曲线、悬停或事件/浇水表，或把故障终止原因覆盖为普通停止提示。
- **Don't** 把温度和 ADC 合并为同一纵轴、把未标定 ADC 写成含水率百分比，或隐藏曲线断口。
- **Don't** 添加参数写入、远程浇水/停泵操作，或把 AUTO 会话计数与观测浇水时间改写为全程精确事实。
- **Don't** 将 HTML sidecar 预览当作 Windows Qt 运行证据，或将系统字体复制进交付包。
