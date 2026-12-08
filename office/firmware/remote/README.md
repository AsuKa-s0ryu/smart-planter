# Office V0.2.7：蓝牙实体按键扩展

本目录是独立的新固件，不覆盖 V0.2.4 原始稳定程序及此前遥测 HEX。2026-12-08 用户明确授权通过蓝牙执行与实体 S1—S4 相同的操作；Elderly 和硬件工程不在本次修改范围。

只通过原 `key_event()` 路径操作菜单、时钟、闹钟、参数和浇水；没有独立的远程强制开泵接口。主界面 DESK 的 S1 可能启动水泵，AUTO 的 S1 仅停止当前浇水。实体按键优先。退出电脑操作面板不会停止自动养护，也不会撤销已经执行的操作。

## 选择烧录文件

| STC89C52 / 12T 晶振 | HEX | HC-05 数据速率 |
|---|---|---|
| 12MHz | `release/v027/office_v27_remote_12MHz_2400.hex` | 2400、8N1 |
| 11.0592MHz | `release/v027/office_v27_remote_11M0592_9600.hex` | 9600、8N1 |

烧录时隔离 HC-05 TX，首次联调保持水泵负载断开。12MHz 的实际 UART 为约2403.85bps；不能把 TH1=FD 的12MHz UART当作9600使用。模块电平保护需要单独核对。本轮没有自动给实物烧录这个版本。

## 可复现构建与验证

修改 `generate.py`、`telemetry.h` 或 `remote.h` 后重新生成，不直接修改 `planter_office_v27_remote.c`。

```powershell
python office/firmware/remote/generate.py
python office/firmware/remote/generate.py --check
python office/firmware/remote/build.py --work D:/临时构建/office_remote --release
python office/firmware/remote/test_remote.py --work D:/tmp/office_remote_host
python office/firmware/remote/simulate.py --work D:/临时构建/office_remote
python office/firmware/remote/verify_math.py --work D:/临时构建/office_math
```

构建需 SDCC、packihx、sdas8051 和 s51；脚本支持指定工具路径。主机差分测试需 GCC，Windows MinGW 的输出目录请使用不含中文的路径。另保留运行原 `../test.sh` 的控制与 EEPROM 测试。

生成器固定校验原始 V0.2.4 SHA-256。派生版本使用等价的代码空间指针、NV连续字段复制、LCD数字输出和BCD校验等优化，不删减原功能。新增接收中断使用8字节有界环形缓存；冻结回执期间复用该缓存，PC端一次只允许一个请求。Timer0仍负责10ms时基和水泵硬限时，并具有高于UART的中断优先级。

## 本轮实际资源与测试

| 晶振 | Flash最高占用 | 8KB余量 | 栈区域 | 本轮机器码最高SP |
|---|---:|---:|---|---|
| 11.0592MHz | 8145B | 47B | D0—FF，48B | EA |
| 12MHz | 8158B | 34B | D0—FF，48B | E4 |

没有外部RAM或链接MOVX指令。构建检查固定DATA 0B—1F、Overlay、寄存器组、内部RAM启动和实际链接区；编译器版本变化必须重新验证。余量仍很小，局部最高SP不是全路径栈安全证明。

主机原版/派生版状态轨迹一致，45,300组本地/远程按键比较通过；8052机器码双晶振验证UART回执、CRC、每100tick状态帧、Timer0前台阻塞关泵及EEPROM路径叠加UART中断。139,008组实际汇编数值/CRC验证通过。另有专门的ACK跨1秒遥测边界测试：先复现回执被新状态帧打断的问题，再修复为完成回执后发送状态帧。

协议及操作见 [REMOTE_CONTROL.md](../../upper_computer/docs/REMOTE_CONTROL.md)，完整证据范围和限制见 [REMOTE_DEVELOPMENT_REPORT.md](../../upper_computer/docs/REMOTE_DEVELOPMENT_REPORT.md)。蓝牙新按键、实际EEPROM写入、校时和带载浇水仍需烧录新版本后的现场验收；已有V0.2.6监测通信实测不能替代V0.2.7实物验收。
