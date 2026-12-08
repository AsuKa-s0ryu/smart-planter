> V1.0.5 保持本文四类遥测帧结构，另外增加 [C7/D7 按键与回执](REMOTE_CONTROL.md)。下文关于“无接收/无ACK”仅描述冻结的 V1.0.3/V1.0.4；遥测事件本身仍不确认送达。

# Elderly V1.0.3 遥测协议（冻结）

冻结日期：2026-12-08。产品2／协议1，独立于 Office 0x11。固件只发送，无接收命令、ACK、远程控制、RTC或参数持久化。字段与设备实际控制值对应，不由PC补默认值。

`A5 5A 21 LEN SEQ PAYLOAD[LEN] CRC8`。所有多字节整数小端。CRC-8/SMBUS：poly=07、init=00、refin=false、refout=false、xorout=00，覆盖`21 LEN SEQ PAYLOAD`；`123456789 -> F4`。SEQ为u8，四类共享，成功构建冻结帧时递增，模256。包头出现在合法payload中不拆帧。

唯一合法组合：type=01/LEN=32、02/27、03/11、04/19；总帧长分别38、33、17、25字节。type字节bit7仅为PC独立DEMO来源标记，真实固件恒为0。真实入口拒绝DEMO，DEMO入口拒绝真实帧。未定义类型、长度和保留位不得解释为现有字段；未知产品不可混入Elderly模型。Office合法帧应提示产品不符，不归为Elderly CRC错误。

## 状态：type 01，32B

偏移均从payload首字节起计。

|偏移|字节|字段|单位／语义|
|---:|---:|---|---|
|0|1|type|01|
|1|1|health|bit0 c.temp_ok；1 c.soil_ok；2 warm_ready；3 c.temp_pending；4 dry_pending；5 demand；6 retry_lock；7 setup|
|2|1|outputs_ui|bit0物理泵启用（P1.3低）；1 c.pump；2 c.start；3 c.stop；4 mute_left非0；5 detail；6 screen非0；7 Timer2截止邮箱待消费|
|3|1|temp_status|0转换中、1正常、2无设备、3忙、4 CRC或范围异常|
|4|2|temp_raw|i16，1/16℃；c.temp_ok=0时保留原值但显示无效|
|6|1|raw|c.raw原ADC；soil_ok=0时无效|
|7|1|soil|0异常／未知、1干、2中间、3湿|
|8|1|temp_mode|0正常、1低温、2高温|
|9|1|temp_target|原值，仅health.bit3=1时解释为待确认目标|
|10|1|source|0当前无物理泵、1手动、2自动、3未知；来自实际启动分支与边沿|
|11|1|stop_code|物理泵运行时0；关闭时实际停止事件码；待消费截止邮箱优先；不能证明原因时23|
|12|1|attempts|本轮含手动的补水尝试次数，非自动累计数|
|13|1|allowance|bit0温度无效；1土壤无效；2未warm_ready；3正式LOW；4设置；5重试锁；6冷却；7原control_allowed()门槛结果|
|14|2|pump_left|u16，10ms；物理泵关闭时强制0|
|16|2|cooldown|u16，秒|
|18|4|uptime|u32，10ms，约497天回绕；非持久总时长|
|22|2|lost_events|u16饱和，设备事件槽丢新累计；65535表示至少65535|
|24|1|param_revision|u8，每次实际setting_commit递增，模256|
|25|1|hour|软件时钟，二进制0..23|
|26|1|minute|0..59|
|27|1|second|0..59|
|28|2|mute_left|u16，秒|
|30|1|pulse_seconds|实际本次／最近启动锁存的c.pulse_seconds|
|31|1|meta|bit0事件槽非空；1丢失累计饱和；2驱动DS转换pending；3温度报告age>E_FRESH；4土壤报告age>E_FRESH；其余0|

allowance.bit7只表示原核心的允许门槛，自动启动还需要demand且未在运行。c.pump与物理输出允许短暂不同，以物理输出展示实际泵。LCD固定AUTO文字不证明自动来源。

## 参数：type 02，27B

|偏移|字节|字段|
|---:|---:|---|
|0|1|type=02|
|1|1|param_revision|
|2..8|7|low、high、seconds、gap、dry_limit、wet_limit、high_dry，分别取实际c字段；温度℃，gap分钟，ADC0..255，方向0低值干／1高值干|
|9|2|E_FRESH，10ms，250|
|11|2|E_CONFIRM，10ms，3000|
|13|2|E_DRY_CONFIRM，10ms，1000|
|15|1|E_RETRY_MAX，3|
|16|1|可编辑单次上限秒，5|
|17|1|温度回差，1/16℃，32|
|18..20|3|语义版本1、0、3|
|21|1|UART档：0=12MHz/2400/TH1=F3；1=11.0592MHz/9600/TH1=FD|
|22|1|capabilities，bit0 RTC、bit1参数持久化、bit2远程控制，均0；其余0|
|23|4|parameter_capture_uptime，u32/10ms|

每次实际调用setting_commit均递增revision，即使数值未变，包括时钟编辑；取消不递增。启动、确认后及每10次状态机会令参数dirty，合并为最新快照。PC在新连接、启动、uptime下降或连续性歧义时清除参数绑定；revision不能跨重启／回绕充当唯一版本。当前会话没有时间合理的匹配快照时，阈值为空；后到参数不自动反填历史。参数非EEPROM，断电恢复默认。

## 事件：type 03，11B

|偏移|字节|字段|
|---:|---:|---|
|0|1|type=03|
|1|1|code_source：低6位code，高2位source（0无、1手动、2自动、3未知）|
|2|1|value，见下表|
|3|2|event_seq，u16，包含被丢弃的登记尝试，模65536|
|5|4|event_uptime，u32/10ms；物理边沿采用该边沿所在设备tick|
|9|2|lost_events，构建发送帧时冻结的累计，非发生时累计|

|code十进制|含义|value|
|---:|---|---|
|1|物理输出开泵|锁存pulse_seconds|
|2|Timer2物理硬截止停泵|固定0|
|3|前台单次时限到期停泵|本轮attempts|
|4|S1主动停止|本轮attempts|
|5|达湿限停止|触发原ADC|
|6|温度样本无效停止|temp_status|
|7|土壤通信无效停止|触发原ADC（无效）|
|8|温度过期停止|0|
|9|土壤过期停止|0|
|10|已确认LOW停止|0|
|11|warm_ready不足停止|0|
|12|进入设置停止|0|
|13|参数重新配置停止|0|
|14|手动启动请求被拒|allowance低7位|
|15|S2长按检查确认|0；不是检测到加水|
|16|本地静音|1；重置300秒|
|17|设置进入|0|
|18|设置退出|0|
|19|温度正式模式变化|新模式|
|20|传感器有效性变化|bit0 temp_ok／bit1 soil_ok|
|21|retry_lock变化|新锁值|
|22|启动就绪|patch版本3；非唯一启动ID|
|23|未知原因的实际停泵|0|
|32..40|setting_commit item0..8|实际draft|

V1.0.3的8KB资源档实际产生码1..14、22、23、32..40；码15..21保留定义而不主动产生，以保留原控制保护与完整进度。静音、设置及状态变化仍由状态帧表达；PC依据有效快照生成提醒时须标为PC观察，不能称为必达设备动作事件。

单8B待发槽、32B冻结TX及独立Timer2截止邮箱。槽满丢新，event_seq仍增加，lost_events饱和增加；不阻塞控制。TI未就绪立即返回，每次前台poll至多投递1字节，无UART ISR。真实输出边沿才产生START/STOP；同轮逻辑取消而未拉低PUMP不产生一对假事件。原因由首条真实控制停止路径锁存，不按最终状态倒推。截止先关PUMP并锁存邮箱，后续键／故障不覆盖其原因，新arm前消费或显式计丢旧邮箱。

UART投递不代表无线送达或PC入库；断线时设备lost可能不增加。用帧seq、event_seq、lost、uptime与接收间隙共同标注不完整。只有START/STOP可可靠配对、来源一致且无缺口／断线／重启歧义时，PC才计算模2^32 tick差；范围还须符合单次<=5秒与10ms量化。缺证据留空。无唯一启动标识，不能声称检测到所有不可见重启。

## 进度：type 04，19B

|偏移|字节|字段|
|---:|---:|---|
|0|1|type=04|
|1|1|bit0 temp_pending、1 dry_pending、2 demand、3 temp_ok、4 soil_ok、5温度报告过期、6土壤报告过期、7保留0|
|2|1|param_revision|
|3|4|capture_uptime，u32/10ms|
|7|2|temp_report_age_ticks，(u16)(capture_ticks-c.temp_at)|
|9|2|soil_report_age_ticks，(u16)(capture_ticks-c.soil_at)|
|11|2|temp_confirm_elapsed_ticks，pending时min(模16差,E_CONFIRM)，否则FFFF|
|13|2|temp_confirm_remaining_ticks，pending时E_CONFIRM-elapsed，否则FFFF|
|15|2|dry_confirm_elapsed_ticks，dry_pending时min(模16差,E_DRY_CONFIRM)，否则FFFF|
|17|2|dry_confirm_remaining_ticks，dry_pending时E_DRY_CONFIRM-elapsed，否则FFFF|

状态与进度每100tick为一组机会，各自独立快照，不能称完全同时。先稳定读ISR元组，最多两次，冲突则本轮不消费帧seq；构帧与CRC不长关EA。进度剩余0而pending=1表示等待下一有效样本，不能由PC提前确认。dry_pending可能与demand并存；pending=0而demand=1是需求保持。

age是最近控制采样**报告**年龄。失败报告也更新temp_at／soil_at，age近0不代表有效读数；只有对应ok为1才同时是有效测量年龄。过期严格age>E_FRESH。16位模差具有655.36秒限制，不宣称跨任意前台停顿的绝对年龄；没有last-good时间戳。

四类不抢占在途TX。到期状态与进度优先；组后最多先发一个待发事件，再给dirty参数一次机会，防事件洪泛饿死参数；下一状态组仍优先。2400bps/8N1纯线速：状态158.3ms、进度104.2ms、参数137.5ms、事件70.8ms，实际前台与传感器耗时会增加延迟。

12MHz档实际2403.846bps（对2400误差+0.1603%）；11.0592MHz档9600bps。改变PC COM设置不能改变MCU与HC-05之间速率。HC-05档位、电平保护、烧录隔离与真实传感器／泵须实物验收。
