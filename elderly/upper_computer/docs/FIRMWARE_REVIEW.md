# Elderly V1.0.3 遥测最终只读审查

审查日期：2026-12-08。结论：对最终冻结源码、独立重编镜像及发布 HEX，未发现需要返修的阻断问题。可确认的是软件与机器码验证通过；未进行实物验收，未获得全路径栈上界证明。

本审查没有执行 Git 操作，没有改动仓库中的源码、发布文件、Office、PCB 或原 HEX。所有重跑均使用本目录 `snapshot/` 中的复制件，构建与验证输出保存在本目录。与阶段开始的 `baseline.json` 逐项比较，94 个受保护原文件全部 SHA-256 一致，详见 `integrity.json`。

## 1. 冻结对象与复现

仓库：`D:\温度计PCB\smart-planter_仓库核对_20261207\repository`。

审查期间实现者完成了“物理泵运行但无可信 source 时发 3=未知”的最后修正。本结论仅对应该修正后的冻结版本，不沿用修正前 7922/7935B 的旧报告。

|源码|SHA-256|
|---|---|
|generate.py|24ae84220dc5ba15785d0ccf9baf08bf3af234a45bc1bc8c0c59a5d171b8f189|
|telemetry.h|15658f703f0cf6c33c790d518e4e38eb824f764abfd542f51732a9c9999efac6|
|派生 C|4be5d65b9dadc69a22287d4bdc07f44c07eba932efe2dbdf99d78ed6f6620c29|
|派生控制头|855d8dd1691fe8eb959c1b8e94c9ffee30c76b3402743aadbbdc99167e3ce199|
|runtime.s|d9e689e1edcc8389fb01ec73bca3d221974c1f418cee380d754c788c54c670e6|

独立验证命令（Python：`D:\Codex\venvs\smart-planter-office\Scripts\python.exe`）：

```powershell
python review_run.py
python review_machine_code.py
python review_integrity.py
```

`review_run.py` 复制明确列出的源码和基线测试到 `snapshot/`，在副本执行生成器与主机测试；`review_machine_code.py` 仅在本目录重建，不传 `--release`；`review_integrity.py` 只读比较 94 个原文件、发布 SHA 和重编镜像。主机完整测试通过 3 项 unittest，包含百万 tick 差分和双方原控制测试；机器码构建、汇编审计及 s51/C52 仿真均通过。

## 2. 规格覆盖

|要求|结果与证据|
|---|---|
|独立派生、原 V1.0.2/Office/PCB/原 HEX 不变|94 个原文件 SHA 一致；生成器原 C/控制头双 SHA、29 个唯一锚点和可逆还原通过。|
|保留原控制、按键、时钟、保护和 Timer2 硬截止|原/派生 1,000,000 tick 逐字节比较全部 c、clock/mute/menu、PUMP/LED/BEEP、LCD；原 UI/ISR 断言和原控制套件分别复用到两版，均通过。hook 不改变 c 判断、赋值顺序与分支条件。|
|单向 UART、无远程控制、无 UART ISR|仅初始化 Timer1 并写 SBUF；REN=0、ES=0、ET1=0；每次 poll 最多一个字节，TI=0 立即返回。Timer0 低半 TMOD 保留，Timer2 配置保持。|
|双频|11.0592MHz/9600/FD；12MHz/2400/F3（实际 2403.846，+0.1603%）。两档独立重编与机器码仿真通过。|
|32/27/11/19B、CRC、小端、共享帧 seq|四类实际机器码 UART 帧独立解码，长度/CRC/字段/连续 seq 通过；主机线流独立解码 372 帧并覆盖共享 seq 回绕。|
|真实泵来源、真实边沿、首条停止原因|来源在真正允许的手动/自动分支登记；输出旁检测 P1.3 边沿再登记；当轮逻辑取消不产生假边沿；停止首因保留、未知来源回退 3、未知原因 23 均有测试。所有停止分支主机测试通过。|
|Timer2 邮箱、不可覆盖旧截止|ISR 先关泵再写邮箱，无新调用、队列、CRC 或 UART；前台新 arm 之前消费或计丢旧邮箱。实际机器码手动开泵 tick20、前台堵塞后 tick220 截止；空槽唯一 STOP/code2/source1/value0，满槽 lost=1，均成功清邮箱。|
|1 槽、显式 loss、有界快照、冻结 TX|单 8B 槽满丢新，event_seq 仍增，lost 饱和 65535；ISR 不写前台 seq/loss。共享元组最多两次捕获；边界注入、双冲突退让、不消耗构帧 seq、冻结 32B 和 CRC 后 TI 背压测试通过。|
|确认进度与真实采样报告 age|原 c 常量和参数直接序列化；elapsed 封顶、remaining=0、无 pending 的 FFFF、失败报告 age 归零但 ok=0 等测试通过。|
|参数动作/revision|九种实际提交、未改值仍 revision 增、revision 回绕、参数 dirty 合并均通过；32..40 事件取真实 item/draft。|
|仲裁与过载|50B/s 且持续事件洪泛：状态120、进度120、参数13、事件120，最大状态机会间隔226 tick。证明各类有机会；不证明过载下严格1Hz。|
|ROM8192/RAM256|最终 7937/7950B，均小于8192，链接栈从0xBE起66B；全链接指令区 MOVX=0，外部 RAM 区均0，实际内部 RAM 及绝对状态块未重叠。|

7680B 是未达成的目标，两档分别超出 257/270B；文档如实声明。码15..21保留定义但不主动产生，符合提案允许压缩非核心 UI 事件的方向；原安全控制、泵边沿/来源/原因、拒绝、参数确认、loss 与完整状态/进度均保留。不能把未发送的 UI 事件说成必达设备事件。

## 3. 低级链接与 RAM 方案审查

`runtime.s` 只定义 `__mcs51_genXINIT`、`__mcs51_genXRAMCLEAR` 两个入口，没有任何代码或数据字节。独立生成的 `runtime.rel` 所有 area size 都为 0；构建检查零 size 和允许的两个定义。它跳过的仅是当前不存在的外部 RAM 初始化/清零，标准 `crtstart.rel`、`crtclear.rel` 仍链接，`crtxinit.rel`、`crtxclear.rel` 没有链接。

独立镜像中 IRAM 清零为 `E4 78 FF F6 D8 FD`，SP 初始化为 `75 81 BD`。XSEG/PSEG/XISEG/XINIT 长度均为 0。明确 code 的 LCD 字符串指针与 idata 的 ADC 结果指针消除了通用指针库；s51 对全部链接指令区（含标准库，排除 CONST 数据）反汇编，两档 MOVX 数均为 0。该结果只对冻结源码、当前 SDCC 4.6.5 #17356 与这些门禁成立，不应移植为对未来工具链或任意 XRAM 程序的许可。

21B `tm_state` 固定在 0x0B..0x1F，sizeof 在 SDCC 下强制为21；bank0占0..7，OSEG占8..9，bank1..3未使用，位 RAM 占0x20，实际 DSEG 从0x21起且在0x70前，ISEG为0x70..0xBD：TX32B、slot8B、c38B。栈0xBE..0xFF。链接器 `.mem` 中把绝对块仍称 spare，不能将该21B计为可用余量。

邮箱只有 ISR 生产和前台消费，且只有前台可重新 arm；消费前不会有第二次截止覆盖旧邮箱。前台捕获可被中断，但 ISR 执行期间前台暂停，ISR最后更新 volatile 单字节 guard；本次捕获没有阻塞调用或无界循环，两次尝试均有硬界，不能因 UART 背压卡在捕获中。slot/TX/seq/loss 都由前台单写；ISR只写截止邮箱/时基/guard，不存在双写16位计数器的问题。

## 4. 行为与时序变化边界

单总线相关原函数符号指令一致。LCD/ADC 地址空间 ABI 发生变化，不能宣称整个原程序机器码未变。汇编审计表明 ADC 临界区所有 CS/CLK/DATA、delay 调用、循环和顺序在寄存器重命名后保持，少 push/pop 使其缩短128机器周期；原 delay_counts 的4计数请求没有改变。

输出原 EA-off 段从6/18增加为41/49机器周期，新增35/31周期；12MHz为35/31µs，11.0592MHz约37.98/33.64µs。边沿旁只做短分支和4B时间戳复制，队列登记和 CRC 都在 EA 开启时。Timer2 新增调用数0。

独立仿真测得最高 SP 为11M档0xD3、12M档0xD0，上方44/47B。静态检查覆盖源模块调用保存路径，未形式化穷举链接库内部、全部 CFG 与全部异步打断位置。66B是链接栈容量，0xD3/0xD0是已执行路径观测值，两者都不是全路径栈安全证明。

## 5. 发布一致性与未完成验收

发布报告源 SHA、验证工具 SHA 均匹配当前文件；双 HEX 与本次独立重编 IHX 逐地址一致：

|档|ROM|IHX SHA-256|发布 HEX SHA-256|
|---|---:|---|---|
|11M0592|7937|3ca880962cb25e89d879e6ba992e1473516b2d58c49991f0f00add4960267968|dd236e86d636c3d8f8dc3f7807f024d60fd6329ff5de4b36b9d80d5c8d92cb4e|
|12MHz|7950|1e6ffafeb50a1228636d55afac96a09c6bf5418f6c570dda685605b6c869db69|688d45e31667e1230649c704972245c195bf34e3c5275b1e713c5c570eaac118|

本审查没有实物 HC-05/电平保护/供电/泵干扰/ADC 或单总线波形/真实按键和传感器验收。12MHz档要求 MCU 侧 HC-05 配置为2400并回读；当前9600实物不能直接视为匹配。软件通过不等于已可无条件烧录或已通过实物安全验收。未声称 sanitizer 或全路径栈证明通过。

证据：`independent_host_results.json`、`compilation.json`、`assembly.json`、`simulation.json`、`integrity.json`、`snapshot_sha256.json`、`machine_code_review.log` 及两频率构建目录中的映射/汇编/原始 UART/解码线流/仿真日志。
