# AI 完成闹钟

安装后，插件监听 DSH 的主对话回合结束事件。每个回合完成时，它会在 Windows 屏幕右下角启动一个置顶弹窗；成功显示绿色完成状态，失败或中止显示红色检查状态。

默认弹窗显示 8 秒并播放一次 Windows 通知音。可以在 `cordis.patch.yml` 调整 `duration`、`silent` 和 `includeSubagents`。子 agent 默认不重复提醒，避免一个主任务弹出多张通知。

插件只在本机启动仓库内的 `reminder.py`，不上传会话内容。弹窗正文只使用本轮用户消息的短预览。
