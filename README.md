# EVE Aura

EVE Aura 是一个面向 EVE Online 玩家的 Windows 桌面辅助工具箱。它把多个原本独立的工具统一到一个模块化主窗口中，并负责模块生命周期、后台任务和配置管理。

> 当前状态：`0.1.0-beta`。建议先在非关键场景中验证各项功能，不要把告警功能作为唯一的信息来源。

版本变化记录见 [CHANGELOG.md](CHANGELOG.md)。

## 功能

- **本地预警**：监控指定屏幕区域，根据画面变化触发声音和托盘提醒。
- **刷怪助手**：监控一个或多个画面区域并辅助识别状态。
- **小窗放置**：使用 Windows DWM 创建窗口缩略图，支持区域、布局和预设。
- **UI 美化**：在屏幕上添加和管理辅助线。
- **远征计时**：提供独立的计时界面。
- **软件设置**：集中管理公共配置和缓存。

## 系统要求

- Windows 10 或 Windows 11
- Python 3.10 或更高版本（源码运行；CI 持续验证 3.10、3.11 和 3.12）
- EVE Online 使用窗口化或无边框窗口模式时，画面捕获功能通常更稳定

项目依赖 Windows API、Tk 和 PyQt5，不支持 macOS 或 Linux。部分屏幕捕获和窗口操作可能受到系统缩放、权限级别或安全软件影响。

## 从源码运行

```powershell
git clone https://github.com/MysteriousmanA/HG_EVE.git EVE-Aura
cd EVE-Aura
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python -m eve_aura.main
```

应用只允许一个实例运行。再次启动时，第二个进程会退出并尝试唤醒第一个窗口。

## 运行测试

测试使用 Python 标准库 `unittest`，无需安装额外测试框架：

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

## 构建 Windows 程序

```powershell
python -m pip install -e ".[build]"
python -m PyInstaller --clean --noconfirm EVE-Aura.spec
```

构建结果位于 `dist/EVE-Aura/`。正式发布前，建议在一台未安装 Python 的 Windows 机器上进行启动、退出、单实例唤醒和各模块的冒烟测试。

未经代码签名的构建可能触发 Windows SmartScreen。这不代表程序一定有问题，但发布者应提供版本标签和校验值，用户也应只从项目的 GitHub Releases 页面下载。

## 配置和隐私

源码运行时，配置默认写入 `src/eve_aura/cache/`；打包运行时写入可执行文件旁的 `cache/`。这些目录已被 Git 忽略，不应提交。

本项目主要在本机处理屏幕画面和窗口信息。发布前请仍然检查日志、截图和配置文件，避免在 Issue 中上传角色名、窗口标题或其他个人信息。

## 已知限制

- 仅支持 Windows。
- 高 DPI、多显示器和不同缩放比例可能影响区域坐标，需要重新选择监控区域。
- DWM 小窗依赖桌面窗口管理器和目标窗口状态；目标窗口最小化或权限级别不一致时可能无法正常显示或转发输入。
- 自动画面识别容易受到分辨率、UI 缩放、亮度和游戏界面变化影响。
- 当前是 Beta 版本，尚未提供自动更新和崩溃报告服务。

## 参与开发

提交修改前请运行完整测试。Bug 报告应包含操作系统版本、Python 或发行包版本、复现步骤和脱敏后的错误日志。

问题和建议可提交到 [GitHub Issues](https://github.com/MysteriousmanA/HG_EVE/issues)。

## 许可证与声明

项目源码采用 [MIT License](LICENSE)。第三方依赖和素材仍遵循各自的许可证；发布者应在分发二进制文件前确认所有自有图片和图标均具有再分发权。

EVE Online and the EVE logo are the registered trademarks of CCP hf. All rights are reserved worldwide. This project is not affiliated with, sponsored by, or endorsed by CCP hf.
