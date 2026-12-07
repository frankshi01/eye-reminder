# EyeReminder · 多任务提醒器

一个常驻托盘的小工具，帮你守住两件最容易忘的事：**该远眺了**、**该喝水了**。

护眼 20 分钟一轮、喝水按你设的间隔提醒，时间到了任务栏闪烁 + 托盘通知。界面深色 / 浅色两套，事项卡可以自己改。

Windows 10 / 11（x64），绿色免安装版也有。

![深色主题](docs/screenshot-dark.png)

![浅色主题](docs/screenshot-light.png)

## 功能

- **护眼定时器** — 默认 20 分钟，对应 20-20-20 规则；到点提醒远眺 6 米外 20 秒，点“开始下一轮”自动续上
- **喝水定时器** — 默认 60 分钟，间隔可自行设定
- **事项卡** — 自己写待办备忘，点“编辑”随时改，内容本地保存
- **到点提醒** — 任务栏图标闪烁 + 托盘气泡通知，不会悄悄跳过
- **托盘常驻** — 关窗口不退出，计时在后台继续；右键托盘可快速启停或退出
- **深色 / 浅色主题** — 右上角开关切换，选择会记住
- **设置持久化** — 主题、两个定时器的时长、事项卡文字，下次打开还在
- 纯 Python + PySide6，无其它运行时依赖，不联网、不采集任何数据

## 安装

### 方式一：安装包（推荐）

到 [Releases](../../releases/latest) 下载 `EyeReminder-x.y.z-setup.exe`，双击安装。装完开始菜单里有快捷方式，可从系统设置里正常卸载。

未做代码签名，首次运行可能出现 SmartScreen 提示，点“更多信息 → 仍要运行”即可。

### 方式二：winget

```powershell
winget install EyeReminder.EyeReminder
```

### 方式三：源码运行

```powershell
git clone https://github.com/frankshi01/eye-reminder.git
cd eye-reminder
pip install -r requirements.txt
python eye_reminder.py
```

需要 Python 3.9+。

## 使用

1. 打开程序，默认已经是深色主题。
2. 点护眼卡片里的「开始计时」，会先让你确认时长（默认 20 分钟）。
3. 计时中按钮变成「暂停」，再点一次可暂停；暂停后显示「继续」。卡片右上角 `↺` 重置本轮。
4. 时间到会弹窗 + 任务栏闪烁 + 托盘通知，选「开始下一轮」或「停止」。
5. 关掉窗口程序不会退出，右键托盘图标可「显示主窗口」或「退出」。

## 从源码打包

```powershell
pip install -r requirements.txt pyinstaller
pyinstaller eye_reminder.spec --noconfirm
```

产物在 `dist\EyeReminder\`。若要生成安装包，装 [Inno Setup 6](https://jrsoftware.org/isdl.php) 后：

```powershell
iscc /DMyAppVersion=1.0.0 packaging\installer.iss
```

图标与截图可以重新生成：

```powershell
python tools\make_icon.py     # -> assets/app.ico, assets/icon.png
python tools\shot.py dark     # -> docs/screenshot-dark.png
python tools\shot.py light
```

## 目录结构

```
eye_reminder.py            主程序（单文件）
assets/app.ico             应用图标（多尺寸）
packaging/installer.iss    Inno Setup 安装脚本
packaging/version_info.txt Windows 文件版本信息
tools/make_icon.py         图标生成
tools/shot.py              截图生成
.github/workflows/         tag 触发的 GitHub Actions 自动发版
```

## 已知限制

- 仅支持 Windows。护眼与喝水逻辑本身跨平台，但任务栏闪烁、托盘行为按 Windows 调过。
- 不支持开机自启（可自行把快捷方式放进 `shell:startup`）。
- 同一时间只允许一个实例运行的行为未做强制，重复打开会有多个托盘图标。

## 反馈

发现 bug 或有想要的功能，欢迎开 [Issue](../../issues)。附上系统版本和复现步骤会快很多。

## License

[MIT](LICENSE)

---

### English

**EyeReminder** is a tiny always-on-tray reminder for Windows: a 20-minute eye-rest timer (20-20-20 rule) and a configurable water reminder, with taskbar flash, tray notifications, dark/light themes and an editable note card. Built with Python + PySide6, no telemetry, no network access.

Download the installer from [Releases](../../releases/latest), or run from source with `pip install -r requirements.txt && python eye_reminder.py`. Licensed under MIT.
