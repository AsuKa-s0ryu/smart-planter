# Elderly V1.0.5：蓝牙按键与遥测

2026-12-09 按用户要求新增：与 Office 共用已配置好的 HC-05 模块，蓝牙参数不变；支持 Elderly 原有四键及两种长按事件。本目录独立交付，不覆盖原始 V1.0.2 或 V1.0.3/V1.0.4 HEX，不修改硬件和 Office。

## HEX 选择

| 主晶振 / STC89C52 12T | HEX | 蓝牙 UART |
|---|---|---|
| 12MHz（沿用当前 Office 配置时使用） | `release/v105/elderly_v105_remote_12MHz_2400.hex` | 2400、8N1 |
| 11.0592MHz（仅供此晶振板） | `release/v105/elderly_v105_remote_11M0592_2400.hex` | 2400、8N1 |

烧录目标选实际 STC89C52 型号和 12T，隔离与下载串口共用的蓝牙 TX；下载后恢复接线。此轮只生成 HEX，未自动烧录。确认主晶振后选择文件，蓝牙模块配置不能替代晶振判断。

## 按键与保护

日常 S1 手动浇水/停止；S2 短按切换详情、长按检查后恢复补水；S3 静音 5 分钟；S4 长按进入设置。菜单 S1 下一项/增加，S2 上一项/减少，S3 编辑/保存，S4 取消/退出。软件中的“长按”按钮单击发送对应长按事件。

每次操作进入原 `key_event()`，不增加强制开泵接口。温度确认、回差、采样新鲜度、干燥确认、限时、等待与最多三次补水规则保持；S2 恢复不取消等待。参数与软件时钟只保存在 RAM，断电恢复默认。板上没有水位传感器、DS1302 或 24C02 读写。

## 构建与回归

```powershell
python elderly/firmware/remote/generate.py
python elderly/firmware/remote/generate.py --check
python elderly/firmware/remote/build.py --work D:/验证目录/elderly
python elderly/firmware/remote/verify.py --work D:/验证目录/elderly
python elderly/firmware/remote/build.py --work D:/验证目录/elderly --release
```

需要 SDCC、sdas8051、packihx、uCsim s51、GCC 与 Python。脚本可用 `--sdcc`、`--s51`、`--gcc` 指定工具。生成器先验证原版 SHA，再沿用 V1.0.4 的可逆遥测插桩；编辑生成器和头文件后重新生成 C，不直接修改生成的 C。`--analysis` 仅诊断，不允许发布超过 8KB 的镜像。

| 资源 | 11.0592MHz | 12MHz |
|---|---:|---:|
| Flash | 8152B | 8165B |
| 8KB 余量 | 40B | 27B |
| 内部栈空间 | 49B（CF–FF） | 49B（CF–FF） |
| 本轮机器码最高 SP | E3 | E5 |

无外部 RAM、无链接 MOVX。对固定 0B–1F 遥测区、Overlay、内部启动与嵌套串口/Timer2 中断做检查。源码模块调用与保存寄存器的保守检查为 32B，低于 49B；观察值及静态检查不构成所有执行路径的形式化证明。Flash 余量很小，后续功能必须重新构建验证。

为装入 8KB，等价压缩设置项读取、十进制显示、参数写入和菜单循环；冷却显示的除余运算改为最多 120 次有界减法，期间中断保持启用。没有删除保护、事件 FIFO 或 LCD 菜单功能。

## 验证范围

- 一百万个 10ms 步长，与原版逐字节对比控制状态、菜单、时钟、LCD、PUMP/LED/BEEP。
- 486 组菜单/按键对比；CRC、过期上下文/编辑值、本地优先、重复序号、超时丢弃；冷却显示 0–7200 秒。
- 两种晶振实际 8052 机器码各 15 个 UART 回执，含菜单编辑/保存、取消、详情、静音、恢复、保护拦截、重复/过期/本地忙拒绝与噪声恢复；四类遥测持续发送，回执不插入遥测中间。
- 前台完全阻塞时，Timer2 在 200 tick 后关闭模拟水泵输出。
- 每种晶振原生汇编十进制 256 值、CRC 256 个 XOR 输入、16 位拷贝 40 组。

Windows uCsim 的文件输入会处理 CR；UART 菜单轨迹选用不含 CR 的输入值，原生 CRC/字拷贝另覆盖 `0D`、`0D0A` 等字节，主机 RX 测试覆盖原始二进制。此模拟器文件传输限制不改变实际串口协议。

发布资源与证据在 `release/v105/BUILD_REPORT.json`、`VERIFICATION.json`。尚未烧录新 HEX 到用户实物，未把软件仿真写作蓝牙电气或带载验收通过。上位机操作和协议见 [REMOTE_CONTROL.md](../../upper_computer/docs/REMOTE_CONTROL.md)。
