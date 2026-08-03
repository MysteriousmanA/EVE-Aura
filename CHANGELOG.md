# Changelog

本项目遵循 [Semantic Versioning](https://semver.org/)。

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

[0.1.0-beta]: https://github.com/MysteriousmanA/HG_EVE/releases/tag/v0.1.0-beta
