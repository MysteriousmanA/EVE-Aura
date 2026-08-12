# EVE Aura 架构文档

本文介绍 EVE Aura 的模块化架构，以及如何新建一个功能模组。面向需要在此代码库中开发或维护的开发者。

## 目录结构

```
EVE-Aura/
├── src/eve_aura/
│   ├── main.py              # 打包入口（DPI 初始化、freeze_support）
│   ├── core/                # 框架层：Shell、ModuleHost、Registry、EventBus 等
│   ├── services/            # 进程级共享服务：配置、音频、截图、并发、日志
│   ├── modules/             # 功能模组（每个模组一个子包）
│   ├── ui/                  # 跨模组可复用的 UI 组件
│   └── utils/               # 跨模组工具（字体、安全调用等）
├── tests/                   # unittest 测试（约定与边界约束）
├── EVE-Aura.spec            # PyInstaller 打包配置
├── pyproject.toml           # 包元数据与依赖
├── README.md                # 用户文档
└── architecture.md          # 本文档
```

## 总体分层

```
┌───────────────────────────────────────────────────────────┐
│  ApplicationShell（core/shell.py）                        │
│  · 唯一 Tk 根窗口                                          │
│  · 侧栏 + 内容区 + 共享服务 + 生命周期编排                   │
├───────────────────────────────────────────────────────────┤
│  ModuleHost（core/module_host.py）                        │
│  · 加载/切换/隔离模组 · 侧栏拖拽排序 · 记忆激活状态          │
├───────────────────────────────────────────────────────────┤
│  ModuleRegistry（core/registry.py）                       │
│  · 模组注册表：manifest ↔ class ↔ instance                 │
├───────────────────────────────────────────────────────────┤
│  BaseModule（core/module_base.py）  ←  所有功能模组实现      │
├───────────────────────────────────────────────────────────┤
│  AppServices（core/app_services.py）                      │
│  EventBus · ConfigManager · AudioService ·                │
│  ScreenCapture · ProcessPool · LogService                 │
└───────────────────────────────────────────────────────────┘
```

设计要点：**模组只依赖 `core/`、`services/`、`ui/`、`utils/`，绝不互相导入**。模组之间通过 `EventBus` 通信。Shell 与模组的交互只经由 `BaseModule` 接口，不感知任何模组私有 API。

## 核心组件

### BaseModule（模组基类）

`core/module_base.py` 定义所有模组的统一接口。每个模组类必须：

- 声明类属性 `manifest: ModuleManifest`（`module_id` 唯一标识、`module_name` 显示名、`sort_order` 侧栏顺序、`enabled` 是否启用）。
- 实现抽象方法 `install(shell)` 和 `create_view(parent)`。

模组生命周期钩子（均非抽象，按需覆写）：

| 钩子 | 时机 | 典型用途 |
|---|---|---|
| `install(shell)` | 构造后立即调用一次 | 保存 `self._shell`、构建视图、订阅事件 |
| `create_view(parent)` | 由 `install` 调用 | 返回模组的主 UI 帧 |
| `on_activate()` | 用户切换到本模组标签页 | 启动监控、刷新状态 |
| `on_deactivate()` | 切换到其他模组 | 暂停高开销刷新（小窗模组保留窗口，故意留空） |
| `on_app_ready(settings)` | 所有模组安装完成后 | 读取设置执行快速启动动作 |
| `on_app_closing()` | 应用退出前 | 停止线程、关闭运行时 |

基类提供的便捷属性：`shell`、`log`、`bus`、`config`（ConfigManager）、`screen_capture`、`audio`、`process_pool`。订阅事件应使用 `self.subscribe_event(topic, handler)`——返回的 `EventSubscription` 在模组关闭时由框架自动释放。

### ApplicationShell（壳层）

`core/shell.py` 负责：

- 创建唯一的 `tk.Tk()` 根窗口，构建侧栏（可滚动的模组按钮区）与内容区。
- 实例化并持有全部共享服务（`AppServices`）。
- 窗口几何记忆与动态字体缩放（`TkDefaultFont` 驱动，`scaled_font()` 随之变化）。
- 统一的三档 UI 刷新节流：`schedule_display_update`（约 10 FPS）、`schedule_status_update`（约 5 FPS）、`schedule_idle_update`（空闲优先级）。后台监控线程不得直接操作 Tk 控件，必须通过这三个入口派发。
- 退出编排：发布 `APP_CLOSING` → 保存窗口几何 → `flush` 配置 → 按反序关闭模组 → 关闭截图/音频/进程池 → 销毁窗口。

Shell 不承载模组管理逻辑，只代理给 `ModuleHost`（见 `test_module_boundaries.py` 中的契约断言）。

### ModuleHost 与故障隔离

`core/module_host.py` 负责模组的注册、实例化、安装、切换和侧栏拖拽排序。

**故障隔离**是核心特性：单个模组加载或激活失败不会拖垮整个应用。

- 注册/实例化/安装任一步异常 → `_cleanup_failed_module` 尽力清理，侧栏显示"不可用"禁用按钮。
- 激活异常 → 回滚到上一个模组，禁用出错的模组按钮。
- `shutdown_modules` 按反安装顺序逐个关闭，单个模组异常不影响后续模组。

### ModuleRegistry（注册表）

`core/registry.py` 是数据驱动的注册表，维护 `manifest → class → instance` 映射。注册时校验类型、`module_id` 唯一性。模组列表集中在 `core/app.py` 的 `MODULES` 常量中——**新增/停用模组只需编辑该列表**。

### EventBus（事件总线）

`core/events.py` 提供线程安全的发布/订阅机制，是模组间解耦的唯一通道。

- 预定义事件常量见 `Events`：`APP_STARTING/READY/CLOSING`、`MODULE_ACTIVATED/DEACTIVATED`、`SETTINGS_CHANGED`、`LOCAL_ALERT_TRIGGERED`。
- `publish` 同步调用全部 handler；handler 异常被捕获记录，不会中断发布者。
- 示例：本地预警触发时发布 `LOCAL_ALERT_TRIGGERED`，音乐播放模组订阅该事件并暂停音乐，预警结束后恢复——两个模组互不感知对方存在。

### AppServices 与共享服务

`core/app_services.py` 是共享服务的组合容器，`core/app.py` 启动时创建一次，经 `ApplicationShell` 注入所有模组：

| 服务 | 职责 |
|---|---|
| `EventBus` | 事件发布/订阅 |
| `ConfigManager` | 按命名空间（模组 id）的 JSON 配置读写，带防抖持久化、原子写入、旧文件迁移 |
| `AudioService` | 系统声音、内置提示音、pygame 长音播放 |
| `ScreenCapture` | mss 截图与多显示器枚举 |
| `ProcessPool` | 多进程 CPU 任务池，支持共享内存 ndarray 传递（避免整帧 pickle） |
| `LogService` | 按模组 id 命名日志器 |

`services/concurrency.py` 还提供 `TaskRunner`（带 start/stop/join 语义的守护线程）与 `ManagedThreadPool`（有界线程池，`shutdown(wait=True)` 优雅退出）。

## 目录中的现有模组

```
modules/
├── local_alert/    本地预警（红色像素检测、反预警、区域蓝框、托盘）
├── rat_helper/     刷怪助手（OpenCV 数字行检测、计数跟踪）
├── esc_timing/     远征计时（过期时间计算）
├── ui_enhancement/ UI 美化（屏幕辅助线）
├── locate_window/  小窗放置（DWM 缩略图、Qt 运行时、预设）
├── multi_window/   多开窗口（客户端发现、缩略图、循环组热键）※ GPL-3.0
├── music_player/   音乐播放（pygame、播放列表、预警暂停）
├── threat_check/   威胁判断（zKillboard API）
└── settings/       软件设置（全局选项、快速启动、清除缓存）
```

典型模组内部结构（参照 `local_alert/`）：

```
local_alert/
├── __init__.py
├── module.py       # BaseModule 子类（生命周期 + 视图装配）
├── app.py          # 主控制器（可选）
├── config/         # 参数、区域、缓存读写
├── services/       # 后台逻辑（检测、监控、告警）
└── ui/             # 视图与交互组件
```

## 复用组件

`src/eve_aura/ui/` 提供跨模组组件，新建模组应优先复用：

- `ScrollableFrame`：内容超高时纵向滚动的容器，模组内容放入 `scroll.body`。
- `CollapsibleSection`：可折叠的 LabelFrame，折叠状态经专用 `ui_sections` 命名空间持久化，传入 `config_manager` 与 `namespace`（模组 id）即可自动记忆。

`core/design.py` 提供统一色板（`PRIMARY_BLUE`、`SUCCESS_GREEN`、`DANGER_RED` 等），模组不得硬编码 hex 颜色。`utils/fonts.py` 的 `scaled_font()`/`scaled_dimension()` 用于随窗口缩放的字号与尺寸。

## 并发与 UI 线程

- 检测/监控循环运行在 `TaskRunner` 守护线程中，**禁止直接操作 Tk 控件**。
- 线程通过 `shell.schedule_display_update` / `schedule_status_update` / `schedule_idle_update` 将 UI 更新派发回主线程。
- CPU 密集的图像处理通过 `ProcessPool.submit_array` 提交到子进程，帧数据走共享内存。
- 一次性短任务（如音频播放）用 `ManagedThreadPool.submit`。
- 全部线程/进程应在 `on_app_closing` 中停止，否则进程无法干净退出。

## 配置约定

- 每个模组使用以 `module_id` 命名的命名空间，通过 `self.config`（ConfigManager）读写，落盘为 `<cache_dir>/<namespace>_config.json`。
- `set` 采用防抖持久化；`save`/`clear` 立即写盘；应用退出前统一 `flush`。
- 需要兼容旧版缓存时用 `load_with_legacy_json`（只读导入旧文件，不删除原文）或参照 `rat_helper/config/config.py` 的 `migrate_legacy_cache`。
- 全局设置统一放 `settings` 命名空间（`SettingsController` 定义默认值，保存后发布 `SETTINGS_CHANGED`）。

## 新建一个模组的步骤

以新增 `example` 模组为例：

### 1. 创建模组包

```
src/eve_aura/modules/example/
├── __init__.py       # 一句话说明
├── module.py         # BaseModule 子类
└── ui/
    └── view.py       # 视图（可再加 config/ services/ 子包）
```

### 2. 实现模组类

```python
# src/eve_aura/modules/example/module.py
from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from eve_aura.core.module_base import BaseModule, ModuleManifest

if TYPE_CHECKING:
    from eve_aura.core.shell import ApplicationShell


class ExampleModule(BaseModule):
    manifest = ModuleManifest(
        module_id="example",
        module_name="示例模组",
        sort_order=8,          # 侧栏位置，数值越小越靠前
    )

    def install(self, shell: "ApplicationShell") -> None:
        self._shell = shell
        self._view = self.create_view(shell.content)

    def create_view(self, parent: ttk.Frame) -> ttk.Frame:
        from eve_aura.ui.scrollable import ScrollableFrame
        from .ui.view import ExampleView

        scroll = ScrollableFrame(parent)
        view = ExampleView(scroll.body, config_manager=self.config)
        view.frame.pack(fill="both", expand=True)
        return scroll

    def on_app_closing(self) -> None:
        # 停止本模组创建的线程/运行时
        pass
```

要点：

- 必须调用 `super().__init__()`（基类初始化关闭标记与订阅列表；省略会导致故障清理异常）。
- `install` 里保存 `self._shell`、构建 `self._view`、按需订阅事件。
- 视图放入 `ScrollableFrame.body`，返回 `scroll`，内容区会自动 pack。
- 若页面有多个分组，用 `CollapsibleSection` 并传入 `config_manager` 与 `namespace="example"`。

### 3. 视图实现

```python
# src/eve_aura/modules/example/ui/view.py
import tkinter as tk
from tkinter import ttk


class ExampleView:
    def __init__(self, parent, config_manager=None):
        self.parent = parent
        self.config_manager = config_manager
        self.frame = ttk.Frame(parent, padding=12)
        self._build_ui()

    def _build_ui(self):
        ttk.Label(self.frame, text="你好，EVE Aura").pack(pady=10)
        # 配置读写示例
        if self.config_manager is not None:
            self.config_manager.set("example", "greeting", "你好")
```

### 4. 注册模组

编辑 `src/eve_aura/core/app.py`：

```python
from eve_aura.modules.example.module import ExampleModule

MODULES = [
    SettingsModule,
    ...
    ExampleModule,      # 加入列表即被加载
]
```

无需修改其他任何文件。停用模组只需注释掉对应行。

### 5. 编写测试

在 `tests/` 新增 `test_example.py`，遵循现有约定：

- 使用 `unittest`。
- 生命周期/加载行为用 `ModuleHost` + 假帧/假按钮（参照 `test_module_loading.py`），不需要真实 Tk 窗口。
- 纯逻辑（配置解析、检测算法）直接单测，不触屏。
- 运行测试：

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

### 6. 检查清单

- [ ] `module_id` 全局唯一，`sort_order` 不与现有模组冲突。
- [ ] `install` 调用了 `super().__init__()` 对应的基类初始化（通过正常继承即可）。
- [ ] 视图放进 `ScrollableFrame.body`，返回 `scroll`。
- [ ] 后台线程的 UI 更新走 `schedule_*` 系列接口，不直接操作 Tk 控件。
- [ ] 创建了线程/进程/Qt 运行时的，在 `on_app_closing` 中停止。
- [ ] 配置只用自己的命名空间，不使用硬编码路径写文件。
- [ ] 颜色使用 `core/design.py` 的令牌，字号使用 `scaled_font()`。
- [ ] 不导入其他功能模组；需要通信时发布/订阅事件。
- [ ] 无第三方新依赖则不改 `pyproject.toml`；若有，需在 `pyproject.toml` 的 `dependencies` 中声明。
- [ ] `python -m compileall -q src tests` 与完整测试均通过。

## 架构约束（有测试守护）

`tests/test_module_boundaries.py` 等测试把关键架构约定固化为契约，改动代码时不要破坏它们：

- 模组不得互相导入（`local_alert` 不得引用其他功能模组）。
- Shell 不得包含模组清理逻辑，须委托 `ModuleHost`。
- 监控代码不得通过 `root._shell` 反向触达 Shell。
- 控制器/视图须向独立组件委托复杂逻辑，单个文件有行数上限。
- `locate_window` 的 Qt 生命周期委托给 `QtRuntimeHost`。

## 构建与打包

- `python -m PyInstaller --clean --noconfirm EVE-Aura.spec` 生成 `dist/EVE-Aura/`。
- 新模组若引入新的数据文件（图标、模型等），需在 `EVE-Aura.spec` 中补充收集规则。
- `main.py` 是打包入口；`core/app.py:main` 是源码运行入口（`python -m eve_aura.main`）。
