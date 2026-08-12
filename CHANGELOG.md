# Changelog

本项目遵循 [Semantic Versioning](https://semver.org/)。

## [Unreleased]

### Added

- 新增“多开窗口”模块：自动发现 EVE 客户端，提供 DWM 实时预览、窗口激活、布局拖动、批量最小化、客户端循环组和全局切换热键。
- 新增旧版 `EVE-O Preview.json` 配置的只读导入与 Aura 配置迁移。
- 新增“音乐播放”模块：本地 MP3 播放、目录批量导入、顺序/随机/单曲循环、可拖拽排序的播放列表，本地预警触发时自动暂停并恢复。
- 新增“威胁判断”模块：在线查询 zKillboard 的角色 ID 与 Danger Ratio，并按阈值以颜色区分威胁等级。
- 新增通用 `CollapsibleSection` 可折叠面板和 `ScrollableFrame` 可滚动容器组件。
- 新增多开窗口配置、进程发现、运行时和缩略图管理测试，以及刷怪助手、威胁判断、窗口几何和侧栏拖拽等测试。

### Changed

- 刷怪助手改用 OpenCV 数字行检测，不再依赖 RapidOCR 和 ONNX Runtime，并新增独立数字计数与计数跟踪组件。
- 远征计时改用可折叠面板布局，并新增“复制到剪贴板”按钮。
- 软件设置、UI 美化等模块的面板支持折叠并记忆展开状态。
- 侧栏模块顺序可拖拽调整并自动保存，自动记忆窗口尺寸、位置和上次打开的模块。
- 精简 PyInstaller 包：移除 OCR 模型及未使用的机器学习库、Qt 插件、图像插件和 OpenCV 视频组件。
- 显式打包 Tcl/Tk 文件并增加运行时路径设置，提高独立发行包的启动稳定性。

### Fixed

- 修复部分 Python 版本缺少 `ctypes.wintypes.HRESULT` 时 DWM 模块无法导入的问题。

## [0.1.0-beta] - 2026-08-03

首个公开 Beta 版本。

### Added

- 统一的模块化主窗口和模块生命周期管理。
- 本地预警、刷怪助手、小窗放置、UI 美化、远征计时和软件设置模块。
- Windows 单实例互斥量，以及从第二个进程唤醒首个窗口的机制。
- 共享的后台任务、进程池、屏幕捕获、音频和配置服务。
- 小窗预设、区域绘制、DWM 渲染和鼠标转发能力。
- Windows GitHub Actions 测试流程。

### Changed

- 从主窗口中拆出 `ModuleHost`，降低 Shell 复杂度。
- 拆分刷怪助手区域监控与后台运行逻辑。
- 拆分小窗的 Qt 运行时、窗口工厂、预设、侧栏和黑边缩放控制器。
- 将缩略图的 DWM 渲染、区域绘制和鼠标转发拆为独立组件。
- 统一本地预警后台任务的取消机制。

### Fixed

- 修复刷怪助手关闭时对池工作器调用不存在的 `join()` 方法的问题。
- 加强模块关闭失败时的隔离和资源清理。

[0.1.0-beta]: https://github.com/MysteriousmanA/EVE-Aura/releases/tag/v0.1.0-beta
[Unreleased]: https://github.com/MysteriousmanA/EVE-Aura/compare/v0.1.0-beta...HEAD
