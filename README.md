# EVE Aura

EVE Aura 是一个面向 EVE Online 玩家的 Windows 桌面辅助工具箱。它将预警、刷怪监控、窗口缩略图、计时器、音乐播放和角色威胁查询等工具整合到同一个模块化界面中，并统一管理配置、后台任务和音频资源。

> 当前状态：`0.1.0-beta`。请先在非关键场景中验证各项功能，不要将自动识别或告警作为唯一的信息来源。

版本变化记录见 [CHANGELOG.md](CHANGELOG.md)。

## 主要功能

### 本地预警

- 框选 EVE 本地频道等屏幕区域，按红色像素数量触发正向预警。
- 支持“来白”反预警、自动开启反预警及独立的持续时间设置。
- 可分别选择正向和反向预警区域，并支持多显示器坐标。
- 提供声音、Windows 通知、窗口标题闪烁和区域蓝框提示。
- 内置 10 秒调试预览，便于校准区域和阈值。

### 刷怪助手

- 框选一列数字区域，通过图像分割统计数字行数量。
- 当识别数量低于设定的期望值时播放提示音。
- 可调整检测间隔和期望数量，并显示或隐藏识别区域蓝框。
- 配置自动保存，并兼容迁移旧版缓存。

### 小窗放置

- 使用 Windows DWM 实时显示目标窗口或指定区域的缩略图。
- 支持窗口筛选、区域裁剪、尺寸调整、保持比例、置顶和全屏。
- 支持鼠标输入转发、窗口组切换、黑边尺寸调整及预设保存。
- 可保存多个窗口与区域组合，方便快速恢复常用布局。

### 多开窗口

- 自动发现 `exefile.exe` 客户端，并用 Windows DWM 创建实时预览。
- 支持点击激活、组合键最小化或下沉、右键拖动布局及批量最小化。
- 支持缩略图尺寸、不透明度、置顶、标题、边框和按客户端隐藏。
- 支持自定义客户端循环组与全局向前/向后切换热键。
- 首次运行可只读导入原 `EVE-O Preview.json`，之后由 Aura 统一保存配置。

### 音乐播放

- 播放本地 MP3 文件，可一次添加单个文件或整个目录。
- 支持播放、暂停、停止、上一首、下一首、进度跳转和音量调节。
- 提供顺序播放、随机播放和单曲循环三种模式。
- 播放列表支持拖拽排序、移除、清空和自动保存。
- 本地预警触发时会临时暂停音乐，告警结束后自动恢复。

### 威胁判断

- 输入角色名，在线查询 zKillboard 的角色信息和 Danger Ratio。
- 显示解析后的角色名、角色 ID 和威胁指数。
- 指数低于 50 显示为绿色，高于或等于 50 显示为红色。

### 其他模块

- **远征计时**：提供独立的远征倒计时与计时界面。
- **UI 美化**：在屏幕上添加和管理辅助线。
- **软件设置**：集中管理公共设置、告警弹窗和模块自动启动选项。

### 主界面体验

- 侧栏模块顺序可拖拽调整并自动保存。
- 功能面板支持折叠，并记忆展开状态。
- 自动记忆主窗口尺寸、位置和上次打开的模块。
- 应用只允许一个实例运行；重复启动会尝试唤醒已有窗口。
- 单个模块加载失败时会被隔离，避免拖垮整个应用。

## 系统要求

- Windows 10 或 Windows 11
- Python 3.10 或更高版本（源码运行；项目目标版本为 3.10、3.11 和 3.12）
- 建议将 EVE Online 设置为窗口化或无边框窗口模式，以获得更稳定的画面捕获效果
- “威胁判断”功能需要连接 zKillboard

项目依赖 Windows API、Tk、PyQt5、OpenCV、pygame 和屏幕捕获组件，不支持 macOS 或 Linux。高 DPI、多显示器、权限级别和安全软件可能影响窗口操作或区域坐标。

## 从源码运行

```powershell
git clone https://github.com/MysteriousmanA/EVE-Aura.git
cd EVE-Aura
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python -m eve_aura.main
```

## 运行测试

测试主要使用 Python 标准库 `unittest`：

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

如果本地已安装 `pytest`，也可以运行：

```powershell
python -m pytest -q
```

## 构建 Windows 程序

```powershell
python -m pip install -e ".[build]"
python -m PyInstaller --clean --noconfirm EVE-Aura.spec
```

构建结果位于 `dist/EVE-Aura/`。刷怪助手现使用 OpenCV 数字行检测，不再打包 RapidOCR、ONNX Runtime 及其模型和原生库；打包配置还会裁剪未使用的机器学习组件、Qt 插件、图像插件和 OpenCV 视频组件，并显式收集 Tcl/Tk 运行文件。正式发布前，建议在一台未安装 Python 的 Windows 机器上验证启动、退出、单实例唤醒、声音播放和各模块的基本功能。

未经代码签名的构建可能触发 Windows SmartScreen。用户应只从本项目的 [GitHub Releases](https://github.com/MysteriousmanA/EVE-Aura/releases) 页面下载发行包，并在提供校验值时进行核对。

## 配置和隐私

源码运行时，配置默认写入 `src/eve_aura/cache/`；打包运行时写入可执行文件旁的 `cache/`。这些目录已被 Git 忽略，不应提交。

屏幕识别、窗口缩略图和音乐播放主要在本机完成。“威胁判断”会将你输入的角色名发送到 zKillboard 进行查询。提交 Issue 前请检查并脱敏日志、截图和配置文件，避免公开角色名、窗口标题或其他个人信息。

## 已知限制

- 仅支持 Windows。
- 高 DPI、多显示器和不同缩放比例可能影响区域坐标，需要重新框选监控区域。
- DWM 小窗依赖桌面窗口管理器和目标窗口状态；目标窗口最小化或权限级别不一致时，显示或输入转发可能异常。
- 自动画面识别容易受到分辨率、UI 缩放、亮度、字体和游戏界面变化影响。
- zKillboard 查询依赖第三方网络服务，其限流、故障或接口变化可能导致查询失败。
- 当前为 Beta 版本，尚未提供自动更新和崩溃报告服务。

## 参与开发

提交修改前请运行完整测试。Bug 报告应包含操作系统版本、Python 或发行包版本、复现步骤和脱敏后的错误日志。

问题和建议可提交到 [GitHub Issues](https://github.com/MysteriousmanA/EVE-Aura/issues)。

## 许可证与声明

除特别标注的代码外，项目源码采用 [MIT License](LICENSE)。`multi_window` 模块迁移自 GPLv3 的 EVE-O Preview Python 实现，按 [GPL-3.0-only](LICENSES/GPL-3.0-only.txt) 约束处理；详见该模块的[来源与许可说明](src/eve_aura/modules/multi_window/README.md)。包含该模块的组合发行物不能仅按根目录的 MIT 许可证处理。第三方依赖和素材仍遵循各自的许可证；发布者应在分发二进制文件前确认所有代码、图片、图标和音频均符合相应许可。

EVE Online and the EVE logo are the registered trademarks of CCP hf. All rights are reserved worldwide. This project is not affiliated with, sponsored by, or endorsed by CCP hf.
