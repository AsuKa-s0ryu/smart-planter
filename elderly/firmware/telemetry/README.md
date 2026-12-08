# Elderly V1.0.3 单向遥测

本目录由固定 SHA 的 V1.0.2 生成独立派生固件；原 C、控制头、HEX、Office 与 PCB 均只读。协议为 [PROTOCOL.md](../../upper_computer/docs/PROTOCOL.md)。没有串口接收、ACK、远程泵控制、RTC 或 EEPROM 事务。此交付通过主机和真实 C52 机器码仿真，尚未进行实物 HC-05／传感器／按键／泵验收。

## 构建档与资源

|档|晶振|PC／模块标称串口|TH1|实际波特率|ROM|8KB余量|链接栈|
|---|---:|---:|---:|---:|---:|---:|---|
|11M0592|11.0592MHz|9600/8N1|FD|9600|7937B|255B|0xBE，66B|
|12MHz|12MHz|2400/8N1|F3|2403.846（+0.1603%）|7950B|242B|0xBE，66B|

两档均低于8192B硬限；**没有达到7680B目标**，分别超出目标257B、270B。为保留原控制保护、真实来源／停止路径、确认进度与丢失证据，资源档不主动发送码15..21（检查确认、静音、设置动作、模式／有效性／重试锁变化）；这些码保留协议定义，相应状态仍完整上报。实际事件集为1..14、22、23、32..40。PC观察快照得到的提醒应标明PC观察来源。

SDCC 4.6.5 #17356，small／256B IRAM，`--opt-code-size --norestartseqatomics`。后者移除编译器默认插入且从未调用的原子操作支持段。相同旗标原版基线为5760B／5773B、栈0x92／110B；此前默认旗标5839B基线不可直接当作本旗标机器码。原版生成TU汇编没有MOVX，但链接的通用指针／启动库仍有MOVX死分支，不能把TU扫描称为整像无MOVX。

新版本给派生LCD串／菜单指针明确TCODE，ADC结果指针明确TMEM，消除通用指针库；`runtime.s`仅定义两个零字节的外部初始化标签，强门禁要求XSEG／PSEG／XISEG／XINIT均0。标准crtstart／crtclear仍链接，IRAM清零机器码`E4 78 FF F6 D8 FD`和SP初始化保持。构建与汇编验证器反汇编整个链接指令区（含标准库，排除CONST数据），新两像MOVX数均0。它们也不分配外部RAM；报告明确分别记录TU扫描和链接扫描。

遥测持久RAM为61B：32B冻结TX、8B单槽、21B状态块（含5B截止邮箱、时基高字、guard、seq／loss、调度）。状态块显式置0x0B..1F；生成器固定原输入，构建器逐项检查bank0=0..7、overlay从8起且止于0A以前（现2B）、未使用bank1..3、位RAM从20起及所有DSEG／ISEG实际分配无重叠。`.mem`仍称此段为spare，是链接器不统计绝对变量造成，不能把它再用作余量。

真实机器码已测最高SP：11M0592=0xD3（上方44B）、12MHz=0xD0（47B）。检查的源模块最长调用保存路径为`main → telemetry_poll → tm_build → tm_allowance → control_allowed`，返回地址和caller-save共16B，加启动返回2B、Timer2硬件及保存7B。该检查未形式化穷举所有CFG与链接库内部；**已测SP不是全路径栈上界**。

## 观察层约束

`generate.py`先检查原C／控制头双SHA，再检查29个唯一锚点，生成后可逐项逆转还原原文。`--check`拒绝手改派生文件。原判断、阈值、c赋值顺序、采样安排、按键、时钟和保护保持。实际自动／手动允许分支登记来源，实际P1.3边沿产生事件。首次真正停止路径锁存原因；重复关泵不重复发事件；逻辑启动当轮取消而未拉低PUMP不产生假启停。

Timer2先执行原关泵，再内联发布截止邮箱与时戳，不调用队列、CRC或UART。只有前台可arm，新arm前消费或计丢旧邮箱。普通事件／快照最多两次一致读；冲突后丢弃事件并计序号／loss，或放弃本次构帧且不消耗帧seq。CRC与整帧复制不关EA。真实输出旁仅新增四字节时基复制与短分支：关泵／开泵的EA-off最大新增35／31个机器周期，12MHz为35／31µs，11.0592MHz约37.98／33.64µs。原单总线函数符号汇编一致。

地址空间ABI变化为`line_set`／`text_at`串指针3B→2B、`adc_read`结果指针3B→1B，菜单表指针宽度同步；调用方`render`／`main`指令也变化。ADC临界区除寄存器重命名、编译器少量push／pop外，所有clock／data／CS、delay调用、循环与顺序逐指令一致；少保存2个寄存器使完整ADC临界区**缩短128机器周期**（12MHz约128µs，11.0592MHz约138.89µs），没有修改delay_counts的4计数请求。不能再声称ADC整函数机器码不变，仍需实物波形／通信／干扰验收。

与同旗标原版相比，确切指令变化函数为`adc_read, control_manual, control_poll, control_reconfigure, control_soil, control_temp, key_event, line_set, main, outputs_apply, render, setting_commit, text_at, timer2_isr`；其余21个原函数符号指令一致。所有有hook或地址空间变化的源码均可逆转还原，并经过真实UI与百万tick控制／LCD差分。

UART每轮至多一个字节，TI背压立即返回，写CRC后也等TI才能换帧。四类共享帧seq；槽满丢新、事件seq照增、loss饱和65535。组后给一个事件及dirty参数各一次机会，即使前台供字节速率低于目标预算也不永久饿死某类。没有ACK，MCU投递不等于无线或PC送达。age为最近控制采样报告年龄；失败报告age归零不意味着有效测量。软件时钟与参数均不持久。

## 重现验证

在本目录执行（Python为`D:\Codex\venvs\smart-planter-office\Scripts\python.exe`）：

```powershell
python generate.py --check
python tests/test_all.py
python build.py
python verify_assembly.py
python simulate.py
python build.py --release
```

工具默认绝对路径为`D:\Codex\tools\sdcc-office\portable\sdcc\bin`。所有编译副本、主机可执行、日志、UART字节及机器码证据在`D:\温度计PCB\elderly_phase2_20261208\telemetry_build`；不运行原build.sh／test.sh。发布命令要求主机、汇编、仿真证据的源SHA和新链接IHX SHA都匹配，且资源门槛通过，才生成本目录release中的双HEX与BUILD_REPORT.json。`--analysis`只作诊断，不允许发布超限HEX。

本次验证包括：

- 真正原／派生控制、UI和ISR同输入1,000,000 tick逐字节差分，c、clock／mute／menu、PUMP／LED／BEEP及LCD一致；原控制测试分别跑两版，含百万随机tick、120分钟冷却与回绕；原UI／ISR断言对真实派生函数复用。
- 所有停止路径、相同demand下真实手动／自动来源、拒绝、未知停止、当轮取消、旧停止原因保留、截止邮箱满槽／新arm不覆盖、loss饱和、事件／帧seq与32位tick回绕。
- 所有共享字段边界注入ISR，含低字节进位、16位／高字回绕及PUMP截止；双冲突最多两次返回；冻结32B与TI长背压；九项真实提交、revision回绕、进度封顶／FFFF／失败报告age。
- 连续事件洪泛且仅50B/s供字节的过载测试：120组状态／进度、13参数、120事件，最大状态机会间隔226tick（目标1Hz不是过载下严格保证）。主机二进制输出也由独立CRC／字段解码器检查。
- 实际s51/C52镜像四类UART字段、CRC与连续seq；状态capture为8、108、208、308、408、508tick。真实control_manual→outputs_apply开泵20tick，前台在ROM0x3000堵塞，Timer2在220tick截止；空槽恢复后仅一个code2/source1/value0，满槽计lost=1而不妨碍截止，邮箱均清空。
- Windows s51把`out=file`中每个LF转CRLF。验证器先以独立8052 `MOV SBUF`已知标记（含LF、CR、CRLF）校准精确转换，再作可逆字节还原；保留原始.bin、解码.wire和校准日志。恢复规则保留真正的CRLF，不是按帧CRC“修包”。模拟器测试循环／标记在0x3000，未覆盖合法8KB代码或修改发布HEX。

本机GCC缺libasan／libubsan，未声称sanitizer通过。SP覆盖、软件仿真与链接成功均不能替代实物验收。

## 烧录与硬件

先备份当前设备固件，按实际晶振选择档位。12MHz档须将HC-05 MCU侧速率离板配置为2400并回读；只修改PC COM速率不能修正MCU与模块之间速率。用户当前12MHz／9600实物不能直接宣称匹配此档。烧录时隔离共用UART的模块；HC-05 RXD保护仍须确认。不要把软件通过当作电平、供电或泵干扰已验收。
