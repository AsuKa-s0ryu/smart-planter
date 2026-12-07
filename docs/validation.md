# 本次上传前验证

- 两个 `.epro2` 均通过ZIP完整性检查；归档副本与用户原文件逐字节一致，SHA-256见 `source_manifest.json`。
- 办公室版V0.2.4：两个晶振频率编译通过；浇水、闹钟、时钟编辑、24小时接管、静音及EEPROM测试通过。
- 老年人版V1.0.2：两个晶振频率编译通过；默认自动／手动5秒、低温保护、温度回差、计数回绕、数据过期、补水次数限制、菜单、温度显示与状态灯测试通过。
- 老年人版两个频率的机器码在8052模拟器中启动，阻塞主循环后仍可由中断限时关泵。未模拟真实传感器的电气行为。
- 四个HEX重新编译后的实际地址与字节均与对应已交付固件一致；仓库保留已交付HEX的原始字节文件。办公室版HEX文本记录的分行形式与当前packihx输出有差异，但机器码无差异。
- 当前验证不包括实物上板验收、PCB DRC或Gerber生产验收。

## 办公室版测试输出

```text
packihx: read 253 lines, wrote 491: OK.
packihx: read 253 lines, wrote 491: OK.
PASS: manual/stop, mute/mode, direct AUTO + staged HH/MM editor, ADC fault, cooldown/count, 24h, alarm 30s/300s/4, dismiss consumption, daily latch, muted retries
PASS: runtime-only mute, legacy config compatible, persistence/ranges, safe boot, no-change no-write, 16 power-cut prefixes, corrupt-slot fallback, write-protect, sequence wrap, NO ACK
```

## 老年人版测试输出（末段）

```text
ACTUAL FIRMWARE UI/ISR TESTS PASS: ISR cutoff, keys, menu commit/cancel/limits, LCD leading spaces, mute, reset defaults, steady/slow/fast LED
packihx: read 197 lines, wrote 375: OK.
packihx: read 198 lines, wrote 376: OK.
11M0592: actual 8052 boot PASS; blocked foreground pump cutoff PASS; ticks=300, sim=3.0109s, observed max SP=0xa4
12MHz: actual 8052 boot PASS; blocked foreground pump cutoff PASS; ticks=279, sim=2.7915s, observed max SP=0xa4
ALL MACHINE-CODE SMOKE TESTS PASS (no real peripherals simulated)
```
