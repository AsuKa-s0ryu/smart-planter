# 后台历史与图表整合质量复验2

结论：**限定整合质量审查通过**。INTEGRATION_REVIEW1.md的5项问题均由新鲜独立输入复验闭合；此前PC核心规格、核心代码质量结论继续有效。

实际执行使用 `D:/Codex/venvs/smart-planter-office/Scripts/python.exe`，`PYTHONDONTWRITEBYTECODE=1`、`QT_QPA_PLATFORM=offscreen`、pytest禁用cacheprovider，输出与临时数据库均在本D盘目录。

- 独立规格17项+档案/分页质量3项+整合5项合跑：**25 passed in 5.21s**。命令：`-m pytest -q -p no:cacheprovider test_recheck_core.py test_quality_core.py test_integration_review.py --basetemp=pytest_final_independent`。
- 当前仓库PC tests完整运行：**47 passed in 13.37s**。命令：`-m pytest -q -p no:cacheprovider tests --basetemp=../../../../elderly_phase2_20261208/core_review/pytest_final_repository`。

闭合证据：

1. 导出任务取消并切换真实/演示来源后，导出控件恢复；旧任务不会持续锁死新来源。实现通过独立_export_job跟踪，并对来源清理与任务finished处理收尾。
2. 尚无数据库的档案导出得到明确export_empty结果，说明未创建CSV，并恢复控件。真实QThread空库路径通过。
3. 今日确有1条完整浇水、查询上周历史时，today_count仍为1；独立今日/当前时刻查询不再被历史end截断。
4. 2001采样、已有完整CSV，第22行触发取消后，原完整文件保持逐字不变；导出在同目录唯一.part写入，逐行检查取消，flush/fsync完成后才replace，取消与错误清理临时文件。
5. 按新的实际数据覆盖宽度分桶构造真正同桶：10℃有效→无效→30℃有效，另加远端第4条采样拉宽覆盖；断言bucket_seconds>2，确认前三条同桶。均值仍NaN断线、有缺失标记，同时tmin=10/tmax=30保留；没有强制稀疏3点必须合成一桶。图表包络用有效min/max中心独立绘制，不依赖NaN均值。

本轮限定审查未发现尚未闭合的阻塞问题。没有修改生产源、原94文件、原固件、Office或Git。offscreen与软件模拟不代表真实Windows显示/DPI、EXE打包、8052机器码或实物验收；HC-05、探头、水泵实物仍待现场验证。
