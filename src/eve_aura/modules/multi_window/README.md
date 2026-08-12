# 多开窗口模块

此模块将 `EVE-O-Preview` Python 版的 Windows 客户端枚举、DWM 实时预览、
缩略图交互、全局热键循环和 JSON 配置兼容逻辑嵌入 EVE-Aura。

## 操作

- 左键单击缩略图：激活对应 EVE 客户端。
- `Ctrl` + 左键：最小化客户端。
- `Ctrl` + `Shift` + 左键：将预览窗口下沉。
- 右键拖动：移动预览；改变一个预览的尺寸会同步其他预览。
- 右键单击：打开最小化当前/全部客户端菜单。
- 在“快捷切换”页建立循环组，并用 `Ctrl+F1` 等格式填写全局热键。

首次运行会尝试只读导入以下位置的旧配置，之后统一保存到 Aura 的
`multi_window` 配置命名空间，不会改写旧文件：

1. Aura 程序目录下的 `Profiles\Default\EVE-O Preview.json`
2. `%LOCALAPPDATA%\Eve-O Preview\Profiles\Default\EVE-O Preview.json`

## 许可

迁移源项目声明采用 GNU GPL v3。本目录是该实现的修改版本，按 GPL-3.0
约束处理。分发包含本模块的 EVE-Aura 源码或二进制组合时，必须先确认并
满足 GPL v3 的完整义务；仓库根目录原有 MIT 声明不能单独覆盖本目录。

- 迁移基础：EVE-O Preview 7.0.6 Python port
- 许可证全文：[GNU GPL version 3](../../../../LICENSES/GPL-3.0-only.txt)
- 修改内容：嵌入 Aura 模块生命周期、配置命名空间、主界面与共享服务
