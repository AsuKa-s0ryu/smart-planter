# Office 办公版

队友的办公版课设，保留原硬件与V0.2.4固件。工程内部历史标题不改变其Office归属，BT1是RTC电池，U10才是蓝牙接口。

- [Windows上位机：运行、演示与源码](upper_computer/README.md)
- [开发交付报告](upper_computer/docs/DEVELOPMENT_REPORT.md)
- [HC-05、12MHz与实物验收](upper_computer/docs/HARDWARE.md)
- [V0.2.5独立遥测扩展与双晶振HEX](firmware/telemetry/README.md)
- `firmware/`：原V0.2.4源码、HEX和测试，均未覆盖。
- `hardware/office_final.epro2`：原硬件工程，未修改。

当前实物12MHz、HC-05原9600。新12MHz遥测需2400配套设置，RXD电平保护仍待确认；本次软件/仿真通过不等于实物蓝牙联调通过。上位机只读，原控制继续由设备独立执行。
