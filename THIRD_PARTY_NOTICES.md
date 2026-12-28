# 第三方组件与许可说明

本项目（YingYinPlayer / 影音播放器）以 **GPL-3.0-or-later** 发布。
以下列出所用第三方组件、版本、用途、许可与对应源码获取方式。完整许可文本见 `licenses/` 目录。

---

## 1. mpv（播放内核）

- **版本**：v0.42.0（Windows x64 Clang/CI 构建，`mpv-v0.42.0-x86_64-pc-windows-msvc.zip`）
- **用途**：作为独立进程提供播放解码、音频/字幕/滤镜/着色器/编码能力，主程序通过 `--wid` 嵌入窗口并用 Windows 命名管道 IPC 控制。本项目**不修改** mpv 源码与二进制。
- **许可**：**GPLv3**（mpv v0.42.0 发布说明：GPL 构建为 GPLv3；GPLv2+ 源码在 GPLv3 下使用）
- **源码**：<https://github.com/mpv-player/mpv/tree/v0.42.0>
- **官方发布页**：<https://github.com/mpv-player/mpv/releases/tag/v0.42.0>
- **使用说明**：mpv 是独立可执行程序，安装包只是随包分发其未修改的官方构建；对应源码可从上述上游 tag 获取（同页面提供源码归档）。mpv 内含的 FFmpeg、libplacebo 等组件及其许可见 mpv 官方构建与文档。
- **下载校验**：`mpv-v0.42.0-x86_64-pc-windows-msvc.zip` SHA-256 `8dd69cbab079086765fa5d873c09513b2834b85d146c1301718a757e8c0595ef`
- **许可证文本**：`licenses/GPL-3.0.txt`（本项目整体 GPLv3 文本同 `LICENSE`）

## 2. Qt for Python（PySide6）与 Qt

- **版本**：PySide6 6.12.1 / Qt 6.12.1
- **用途**：桌面界面框架（窗口、控件、绘图、信号槽、对话框）。
- **许可**：**LGPL-3.0**（Qt for Python / Qt 开源版）
- **分发方式**：以动态库（DLL）形式位于安装目录 `_internal\PySide6` 与 `_internal\shiboken6`。用户可自行替换为兼容的 Qt / PySide6 动态库。
- **源码**：
  - <https://code.qt.io/cgit/pyside/pyside-setup.git/>
  - <https://download.qt.io/official_releases/qt/6.12/>
- **许可证文本**：`licenses/LGPL-3.0.txt`、`licenses/GPL-3.0.txt`
- 备注：PySide6 分发包内还包含 Qt 及其第三方组件，其声明与许可随 pip 包/Wheel 提供，详见上游。

## 3. pywin32

- **版本**：311 及以上
- **用途**：通过 `win32file` / `win32pipe` 访问 Windows 命名管道，与 mpv IPC 通信。
- **许可**：Python Software Foundation License（PSF）
- **源码**：<https://github.com/mhammond/pywin32>

## 4. PyInstaller

- **版本**：6.22.3（构建工具；生成的程序内含 PyInstaller Bootloader）
- **用途**：把 Python 程序与 PySide6 打包为 Windows 可执行目录。
- **许可**：GPL-2.0-or-later，附带 **Bootloader Exception**（允许用其打包的程序以任意许可分发）
- **源码**：<https://github.com/pyinstaller/pyinstaller>
- **许可证文本**：`licenses/GPL-2.0.txt`（及上游 COPYING.txt 中的 Bootloader Exception）

## 5. Inno Setup

- **版本**：6.7.3（构建工具，仅用于生成安装程序）
- **用途**：生成 `影音播放器-*-安装包.exe`。
- **许可**：Inno Setup License（允许免费分发由它生成的安装程序）
- **官网**：<https://jrsoftware.org/isinfo.php>
- **许可证文本**：`licenses/Inno-Setup-license.txt`

## 6. Inno Setup 简体中文翻译（ChineseSimplified.isl）

- **来源**：<https://github.com/kira-96/Inno-Setup-Chinese-Simplified-Translation>
- **维护者**：Zhenghan Yang (Kira)
- **许可**：**MIT**
- **用途**：安装向导中文化，位于 `installer/ChineseSimplified.isl`
- **许可证文本**：`licenses/isl-MIT.txt`（版权声明：Copyright (c) 2019 - 2020 kirakira）

## 7. Vulkan Loader（vulkan-1.dll）

- **来源**：随 mpv 官方 Windows 构建包一起分发（`vulkan-1.dll`）。
- **用途**：mpv 的 `gpu` 渲染后端 / Vulkan 支持。
- **许可**：Vulkan Loader 采用 Apache-2.0；详见 <https://github.com/KhronosGroup/Vulkan-Loader>
- 本项目未修改该 DLL；如自行构建，可在 `bin/` 目录替换/移除。

## 8. 在线字幕接口

- **射手网公开接口**：`https://www.shooter.cn/api/subapi.php`，仅用于按本地文件特征发送文件名与 4 段采样哈希并下载匹配字幕，不上传视频内容。接口由第三方提供，可用性与内容不由本项目负责。

## 9. 原创内容

- `src/app_qt.py`、`src/mpvipc.py`、`installer/YingYinPlayer.iss`、`scripts/build.ps1`、内置 GLSL 着色器、矢量图标绘制代码、应用图标：均为本项目原创，按 GPL-3.0-or-later 发布。
- 本项目不内置第三方字体；界面使用系统自带的 Microsoft YaHei UI / Segoe UI 等字体。

---

本项目按“现状”提供，不附带任何明示或暗示担保。使用或分发本项目时请遵守 GPL-3.0-or-later 与上述第三方许可。

## PySide6-Fluent-Widgets（QFluentWidgets）

- **版本**：1.11.3
- **用途**：Windows 11 Fluent Design 风格界面控件（FluentWindow 标题栏、RoundMenu 圆角菜单、Fluent Slider / PushButton / ToolButton 等）。
- **许可**：**GPLv3**（非商业用途；本项目整体以 GPL-3.0-or-later 开源发布）
- **源码**：<https://github.com/zhiyiYo/PyQt-Fluent-Widgets>
- **许可证文本**：`licenses/PySide6-Fluent-Widgets-LICENSE.txt`

## PySideSix-Frameless-Window

- **版本**：0.8.2
- **用途**：无边框窗口支持（标题栏拖动、窗口按钮、系统阴影/动画、窗口效果），为 QFluentWidgets 的依赖项。
- **许可**：**LGPLv3**
- **源码**：<https://github.com/zhiyiYo/PyQt-Frameless-Window>
- **许可证文本**：`licenses/PySideSix-Frameless-Window-LICENSE.txt`

## darkdetect

- **用途**：QFluentWidgets 的主题自动检测依赖（Windows 注册表读取系统深浅色设置）。
- **许可**：BSD-3-Clause
- **源码**：<https://github.com/albertosottile/darkdetect>
