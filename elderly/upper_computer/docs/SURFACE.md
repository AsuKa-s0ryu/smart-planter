# CareBloom 桌面应用表面契约

模式：Operate。此收尾记录汇总实现前已确认的PRODUCT、DESIGN及用户原始要求；不另建一套视觉方向。实现为PySide6原生Windows，code-led；可用生图工具未用于此操作型界面。Qt截图是实际控件渲染，数据为显著标注的演示轨迹，非实物。

## Direction contract

THESIS：让老年用户先读懂养护结论和下一步，再看测量与已收到的记录。没有Office密集侧栏和首页双曲线。

OWN-WORLD：奶油白#F7F3E9、纸白#FFFDF6、深墨绿#24392E与自然绿#356349；柔和绿、浅蓝、浅琥珀、离线灰承担状态，正文不靠颜色单独表达。中文大字、克制边框和原创几何线条图标，无装饰动画。

STORY：用户先确认是否在接收当前数据，读到正常／保护／等待／未知及实体按键指引；四个大导航进入养护流程、提醒与帮助。参数只读，所有泵操作仍在实体设备进行。

FIRST VIEWPORT：上方产品标识、连接状态与连接／来源操作；下面四个宽导航；中央主状态面板，随后温度／土壤与真实自动养护阶段，最近确认事件在下方。窄逻辑工作区保留字号与滚动，导航可2×2；大屏不由隐藏页面撑大首页。

FORM：seed: none (pinned)。用户指定：“采用宽阔的顶部产品标识、明显的连接状态和简洁的底部或顶部大字号导航。”以及“温润、平静、可信赖、容易理解。”对应规范已由用户回复“按此方案继续开发”确认。

FINISH：unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## 验证边界

36张截图覆盖两个目标分辨率、关键首页状态、四页面与100/125/150%缩放；每张有截图来源、Qt平台、DPR、逻辑与物理尺寸元数据。1366/1.5取整为911逻辑像素，会产生1367物理像素，明确保留真实取整，不把离屏DPI覆盖写成真实Windows显示设置全验收。另有Windows原生frozen运行记录。

不运行HTML/CSS设计检测器，它不能判断Qt控件。按实际截图、Qt布局、键盘、状态和业务回归验证；未有NVDA、真实老人可用性或新固件蓝牙实物验收。
