# Office V0.2.5 单向遥测扩展

在V0.2.4基础上新增只读UART发送，不接收PC控制，不改旧文件。**尚未通过HC-05实物验收。** 现有原理图、PCB、控制头文件、EEPROM格式和原HEX全部保留。

## 两种交付镜像

| 新HEX（release目录） | 主晶振 / 12T | 模块UART设置 | 代码区 | 8KB剩余 |
|---|---|---|---:|---:|
| office_v25_telemetry_11M0592_9600.hex | 11.0592MHz | 9600 / 8N1 | 8177字节 | 15字节 |
| office_v25_telemetry_12MHz_2400.hex | 12MHz | 2400 / 8N1 | 8190字节 | 2字节 |

用户实物为**12MHz、HC-05、当前9600、可拔插、RXD保护不清楚**，因此不能把新12MHz镜像直接与当前模块设置配套使用。先按[硬件验收文档](../../upper_computer/docs/HARDWARE.md)确认电平、离板配置并回读2400。原板U10.6 EN接地；烧录时隔离蓝牙TX，保持12T，不改变原引脚。

## 实现边界

`generate.py`校验原C文件SHA-256后生成独立`planter_office_v25_telemetry.c`。与原程序相比仅增加遥测头、初始化调用、前台poll调用；三个原控制/编辑/EEPROM头文件直接复用。不要手改生成源，先修改扩展或生成器，再检查差异。原V0.2.4仍可按原方式独立构建。

Timer0仍为10ms系统时基和泵限时，Timer2仍为短延时。Timer1 mode2专供UART，保留TMOD低半字节。SCON=40（REN关闭）、ES=0、ET1=0，无串口中断。`telemetry_poll()`每次最多投递一个字节，TI未就绪立即返回，不等待、不屏蔽EA、不接收指令。36字节前台冻结快照，每100tick生成一次。协议见[PROTOCOL.md](../../upper_computer/docs/PROTOCOL.md)。

## 编译与回归

本次固定工具链：官方SDCC便携快照 **4.6.5 #17356 / MINGW64**，文件`sdcc-snapshot-x86_64-w64-mingw32-20261206-17356-cf-x86.zip`，SHA-256 `23d9ac1d07575d4e4fc07f5db0d224f14f6940cf225f133d5fa66526c3ef0902`，来自[SDCC官方快照目录](https://sourceforge.net/projects/sdcc/files/snapshot_builds/x86_64-w64-mingw32/)。这与原包历史SDCC4.6.0不同，基线重新编译的机器码不宣称等同于已交付HEX；原HEX字节保留。

在本目录执行（sdcc/s51路径替换为实际安装路径）：

```powershell
python generate.py --check
python build.py --sdcc D:\Codex\tools\sdcc-office\portable\sdcc\bin\sdcc.exe
python verify_assembly.py
python simulate.py --s51 D:\Codex\tools\sdcc-office\portable\sdcc\bin\s51.exe
```

脚本在忽略的`build/`中构建原版和遥测版，绝不调用会覆盖原HEX的旧`build.sh`。使用`--model-small --iram-size 256 --code-size 8192`，无浮点、无删功能、无代码空间放宽。可选`--code-size >8192`仅供分析，不导出交付HEX。

原版两个频率编译为7708/7721字节；同一工具链下，56个原函数（除增加hook的main）符号汇编逐项一致，包括ISR、传感器驱动、浇水、闹钟、LCD与EEPROM。已保留原test.sh，Windows回归使用其两份原C测试以GCC同等级警告参数生成.exe执行，避免修改旧脚本及原HEX。

## RAM与验证限度

遥测版栈起点0xDE，链接后可用34字节；两个机器码冒烟路径中观察最高SP=0xF3，余12字节。只覆盖执行到的启动、UART、外设无应答和阻塞前台关泵路径，**不是所有菜单、传感器电气行为和栈路径上界证明**。实际板上还需完整功能回归，尤其写EEPROM、闹钟、传感器接入与泵干扰。

C主机测试验证字段/CRC/冻结/背压/100tick/回绕；uCsim验证真实8052镜像产生有效UART帧，两频率间隔均100tick；前台无限循环仍由Timer0关泵。没有用仿真结果宣称无线、电平或真实驱动时序通过。

12MHz仅余2字节，编译器版本或任何改动都可能超限。保留构建门槛：超8192、链接错误或回归失败时不发布新HEX，不删除原控制或安全逻辑换空间。复现记录和SHA见`release/BUILD_REPORT.json`。
