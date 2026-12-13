# DSH AI 完成闹钟

这是一个面向 Windows 的轻量桌面提醒。AI 任务结束时会在屏幕右下角弹出一张置顶卡片，显示任务标题和结果；成功使用绿色样式，失败使用红色样式。弹窗默认播放一次 Windows 通知音，8 秒后自动收起，也可以手动点击“知道了”或右上角关闭。

## 直接触发 AI 完成提醒

在 DSH、Codex 或其他自动化脚本的任务结束步骤调用：

```powershell
.\scripts\notify-complete.ps1 -Title "代码审查完成" -Message "已完成 12 个文件的检查。"
```

失败任务可以使用红色失败提醒：

```powershell
.\scripts\notify-complete.ps1 -Title "部署失败" -Message "测试环境连接超时。" -Failed
```

参数说明：

- `-Title`：弹窗标题，默认“AI 任务完成”。
- `-Message`：弹窗正文，默认“任务已完成，可以回来查看结果了。”。
- `-Duration`：自动收起秒数，默认 8；设为 `0` 表示一直显示到手动关闭。
- `-Silent`：不播放系统通知音。
- `-Failed`：使用失败样式和提示音。

也可以直接从命令行运行 Python：

```powershell
python .\reminder.py --complete --title "分析完成" --message "结果已经生成。"
```

## 每日提醒

如果还需要原来的每日签到提醒，运行：

```powershell
.\scripts\install-reminder.ps1
```

它会为当前 Windows 用户注册每天上午 11:00 的计划任务。卸载：

```powershell
.\scripts\remove-reminder.ps1
```

## 验证

下面的命令只创建窗口并检查图片、文字和布局，不会显示弹窗：

```powershell
python .\reminder.py --check
```

需要 Windows Python 自带的 Tkinter；不需要额外安装依赖。请保留仓库所在目录，移动后重新运行安装脚本。
