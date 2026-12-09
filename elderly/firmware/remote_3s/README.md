# Elderly V1.0.6：单次三秒蓝牙按键固件

2026-12-09 按用户要求，在 V1.0.5 的蓝牙按键、遥测和全部保护基础上，将自动和手动浇水的默认时长及上限改为3秒。菜单允许1–3秒，任何启动路径再将实际脉冲限制到3秒；湿度达标、手动停止或保护触发可提前停泵。断电恢复3秒默认值，等待仍为10分钟。历史源码与 HEX 独立保留。

## 烧录文件

| 主晶振，STC89C52 12T | HEX | 蓝牙参数 |
|---|---|---|
| 12MHz | [elderly_v106_3s_12MHz_2400.hex](release/v106/elderly_v106_3s_12MHz_2400.hex) | 2400、8N1 |
| 11.0592MHz | [elderly_v106_3s_11M0592_2400.hex](release/v106/elderly_v106_3s_11M0592_2400.hex) | 2400、8N1 |

沿用与 Office 共用且已经配置好的蓝牙模块。选与板上主晶振一致的文件；烧录时隔离共用下载串口的蓝牙 TX。由用户操作烧录，本次没有下载到实物。烧录后使用同时交付的新 CareBloom，在设备参数中核对 V1.0.6 和3秒；只换 EXE 不改变旧固件的时长。

## 构建与验证

```powershell
python elderly/firmware/remote_3s/generate.py --check
python elderly/firmware/remote_3s/build.py --work D:/验证目录/elderly_3s
python elderly/firmware/remote_3s/verify.py --work D:/验证目录/elderly_3s
python elderly/firmware/remote_3s/build.py --work D:/验证目录/elderly_3s --release
```

使用 SDCC、sdas8051、packihx、uCsim s51、GCC、Python。生成器复用经过 SHA 校验的历史派生流程，再仅修改默认值、菜单上限和共用启动限幅。发布要求当前源码、实际链接镜像和回归证据一致。

- 真实 C 控制核心自动/手动启动均为300个10ms计时周期；前台阻塞时第299周期仍开泵，第300周期关泵。异常大于3的设定仍限制到3；菜单增加不能超过3。
- 一百万步与只调整默认值及菜单上限的原始基线对照，覆盖控制状态、LCD、时钟、灯和蜂鸣器；486组本地/蓝牙按键对照。
- 两种晶振的实际8052机器码，各验证15个 UART 回执、四类遥测、噪声恢复、300 tick 倒计时在前台死循环下仍停泵、栈哨兵与原生算术函数。
- 新版上位机使用两种晶振实际 UART 字节流回归，校验参数默认/上限3秒、版本1.0.6；保留历史5秒固件兼容。D7能力标记仍为 `25`。

| 资源 | 11.0592MHz | 12MHz |
|---|---:|---:|
| Flash | 8162B | 8175B |
| 8KB余量 | 30B | 17B |
| 内部栈空间 | 49B | 49B |
| 本轮机器码观察最高SP | E3 | E3 |

无外部 RAM、无链接 MOVX。静态中断/启动/栈检查及模拟观察不构成所有路径的形式化证明。Flash余量很小，后续修改必须重新验证。Windows uCsim文件输入对CR的处理限制及继承功能说明见 [V1.0.5](../remote/README.md)。构建和验证 JSON 位于 `release/v106/`；软件验证不能替代烧录后带载测试。
