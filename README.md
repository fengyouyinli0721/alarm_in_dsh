# DSH AI 完成闹钟

这是一个面向 Windows 的 DSH 插件。安装到 DeepSeek Harness 后，它会自动监听每个主对话的回合结束事件，并在屏幕右下角弹出一张紧凑的置顶卡片，显示任务标题和结果，并按结果从 `图片库/开心` 或 `图片库/沮丧` 中随机展示一张照片；卡片从右向左滑入，成功使用绿色样式，失败使用红色样式。长标题和正文会在卡片内换行并自动截断。弹窗默认播放一次 Windows 通知音，滑入到位后停留 2.5 秒，无人关闭则自动向左滑出并淡出。点击“知道了”、右上角的“×”或按 Esc，卡片会反向向右滑出并淡出。

## 安装到 DSH

在 DSH 的插件管理器中选择“添加本地插件”，选择本仓库目录：

```text
C:\\Users\\64868\\Documents\\deepseek harness\\alarm_in_dsh
```

当前配置已经安装并启用 `alarm-in-dsh`。如果你在另一台电脑使用，需要重新添加该本地目录。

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
- `-Duration`：自动关闭前的停留秒数，默认 2.5；到时向左滑出；设为 `0` 表示一直显示到手动关闭。手动关闭时卡片向右滑出。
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

动画的计时、超时向左关闭、手动向右关闭，以及重复点击/中途关闭回归测试（不弹窗）：

```powershell
python -m unittest discover -s tests -v
```

需要实测动画时，可运行下面的静音测试（会短暂显示测试弹窗并自动关闭）：

```powershell
$env:ALARM_TEST_REAL_TK = '1'
python -m unittest discover -s tests -v
Remove-Item Env:ALARM_TEST_REAL_TK
```

成功回合使用开心图片，失败或中断回合使用沮丧图片；每日提醒使用开心图片。图片分别放在 `图片库/开心` 和 `图片库/沮丧`，可直接向对应目录添加 JPG、PNG、GIF 或 WebP。

需要 Windows Python 自带的 Tkinter 和 Pillow。首次使用前运行 `python -m pip install -r requirements.txt`。请保留仓库所在目录，移动后重新运行安装脚本。
