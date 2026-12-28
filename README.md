# 影音播放器 · YingYinPlayer

基于 **mpv 内核**（`--wid` 嵌入 + IPC 控制）的 Windows 现代深色影音播放器，界面用 **PySide6** 自绘，原生中文，无广告、无捆绑、无网络推送。

> 许可证：**GPL-3.0-or-later**（因为内置的 mpv v0.42.0 官方构建为 GPLv3）。第三方组件与对应许可详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

![主界面](docs/screenshot-main.png)

![设置面板（视频自动缩小到左侧继续播放）](docs/screenshot-settings.png)

![功能菜单](docs/screenshot-menu.png)

## 功能特性

**界面与交互**
- **Windows 11 设置风格界面**（基于开源库 [PySide6-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets)）：左侧图标导航（播放 / 设置）+ 圆角设置卡片 + 云母（Mica）背景，Fluent 标题栏、WinUI 圆角菜单、Fluent 滑块/按钮，矢量自绘图标，全中文
- **内嵌设置面板**：右侧打开设置时，**正在播放的视频自动缩小到左侧继续渲染**，切回“播放”即恢复全尺寸
- **进度条逐秒缩略图预览**：鼠标悬停或拖动进度条时，上方浮出该秒的画面缩略图与时间标签（独立 mpv 后台进程按整秒截图，不打断当前播放；再次悬停走缓存秒开）
- **进度条逐秒缩略图预览**：鼠标悬停或拖动进度条时，上方浮出该秒的画面缩略图与时间标签（独立 mpv 后台进程按整秒截图，不打断当前播放；再次悬停走缓存秒开）
- 外观主题：**跟随 Windows 系统 / 浅色 / 深色**；**强调色**可选跟随系统或橙 / 蓝 / 紫 / 绿 / 粉（开关、进度条、选中条同步变色）；支持 **云母（Mica）背景**；标题栏「主题」按钮可一键切换
- **自定义背景图片**：可选任意 PNG / JPG / WEBP 等图片作为**全局背景**（铺满标题栏、导航、播放列表与底栏），提供无 / 浅 / 中 / 深 4 档遮罩，自动深色压暗、浅色提亮保证文字清晰
- 全屏底部控制栏自动隐藏：鼠标静止约 2.5 秒后隐藏、画面铺满屏幕，移动 / 点击 / 滚轮立即唤出
- 视频区鼠标手势：左键单击暂停 / 双击全屏 / 右键主菜单 / 滚轮音量 ±5 / 中键静音
- 底栏与“更多”菜单；菜单自动避让屏幕边缘，子菜单不截断
- 播放列表长文件名自动跑马灯、选中高亮、悬停反馈、右键菜单（定位/复制/上移下移）
- 记住窗口位置、音量、倍速、循环模式、均衡器、最近播放、播放列表；自动续播上次进度

**播放与列表**
- 本地文件 / 文件夹（含子文件夹）/ 拖放（文件、文件夹、字幕、网页链接）/ 网络地址（HTTP(S)、RTSP、RTMP 等）
- 最近播放、M3U / PLS 导入、M3U 导出、按文件名排序 / 倒序 / 反转 / 打乱
- 顺序、列表循环、单曲循环、随机播放、A-B 循环
- 逐帧前进后退、上一章 / 下一章、跳转到指定时间、快退/快进 5s/30s
- **无级调速** 0.10×–8.00×：点击速度按钮弹出滑块面板，支持精确输入、8 个快捷档、±0.05× 微调、恢复 1×；按钮滚轮 ±0.05×
- 纯音频文件（FLAC / MP3 / M4A 等）正常播放

**画面**
- 画面比例（自动 / 16:9 / 4:3 / 2.35:1 / 1:1）、旋转 90°、放大 / 缩小 / 重置
- 亮度、对比度、饱和度、伽马调节
- 去隔行、去色带、硬件解码开关
- 视频轨道选择、第二字幕轨（双语）、音频输出设备选择
- **GLSL 着色器**：内置锐化 / 黑白 / 负片 / 棕褐（复古），支持加载外部 `.glsl` / `.hook` 与清空
- **滤镜**：水平/垂直翻转、黑白、负片、锐化等视频预设；动态音量平衡、低音/高音增强等音频预设；支持自定义 mpv `vf` / `af` 表达式

**音频**
- **10 段均衡器**（31Hz–16kHz，±12 dB），平直/流行/摇滚/古典/人声/低音/高音预设，实时生效
- 音轨选择、音量、静音、声道（自动/立体声/单声道）、音频延迟
- 音频设备切换、音频滤镜

**字幕**
- 自动加载同名字幕、外挂字幕（srt / ass / ssa / vtt / sub / idx / sup / lrc）
- 字幕轨选择、双字幕、显示/隐藏、延迟 ±0.1s、大小、位置
- **在线字幕搜索（射手网公开哈希接口）**：按文件特征匹配，支持中/英文字幕、结果列表、zip 自动解压择优，下载后自动加载

**录制、转码与工具**
- **流录制**：运行中对当前播放内容（本地或网络流）开始/停止录制，顶栏红色“● 录制中”提示，保存到 `视频\影音播放器录制\`
- **转码**：MP4（H.264 + AAC）、MKV（H.264 + AAC），CRF 18/23/28 三档；仅音频 FLAC 提取；进度与取消
- 截图（含字幕 / 纯画面）保存到 `图片\影音播放器截图\`
- 媒体信息面板、快捷键说明

## 安装

1. 从 [Releases](../../releases) 下载 `YingYinPlayer-<版本>-Setup.exe`（GitHub 附件仅支持 ASCII 文件名；安装后程序名是「影音播放器」）
2. 运行安装向导（按当前用户安装，**无需管理员权限**；默认装到 `%LOCALAPPDATA%\Programs\影音播放器`，可在“选择目标位置”页改成任意可写目录）
3. 可选勾选“创建桌面快捷方式”“加入音视频文件打开方式 / 默认应用候选”
4. 卸载：设置 → 应用，或开始菜单里的“卸载 影音播放器”

> Windows 11 不允许程序静默接管默认播放器。安装后如需设为默认：设置 → 应用 → 默认应用 → 影音播放器，或右键视频 → 打开方式 → 选择其他应用。

## 快捷键

| 按键 | 功能 |
| --- | --- |
| `空格` / 鼠标左键单击视频 | 播放 / 暂停 |
| 鼠标左键双击视频 | 全屏 / 退出全屏 |
| 鼠标右键单击视频 | 打开主菜单 |
| 视频区滚轮 | 音量 ±5 |
| 鼠标中键 | 静音 |
| `←` / `→` | 快退 / 快进 5 秒 |
| `Shift+←/→` | 快退 / 快进 30 秒 |
| `↑` / `↓` | 音量 ±5 |
| `M` | 静音 |
| `F` | 全屏 / 退出全屏 |
| `S` | 截图（含字幕） |
| `V` / `J` / `A` | 显示隐藏字幕 / 切换字幕轨 / 切换音轨 |
| `Z` / `Shift+Z` | 字幕延迟 ±0.1 秒 |
| `X` / `Shift+X` | 音频延迟 ±0.1 秒 |
| `,` / `.` | 逐帧后退 / 前进 |
| `[` / `]` | 减速 / 加速 0.1× |
| `Backspace` | 恢复 1× 速度 |
| `PageUp` / `PageDown` | 上一章 / 下一章 |
| `L` | 切换循环模式 |
| `Ctrl+R` | 旋转画面 90° |
| `Ctrl+Shift+R` | 开始 / 停止录制 |
| `Ctrl+G` | 跳转到时间 |
| `Ctrl+T` | 窗口置顶 |
| `Ctrl+O` / `Ctrl+Shift+O` | 打开文件 / 打开文件夹 |
| `Ctrl+P` | 显示 / 隐藏播放列表 |
| `I` | 媒体信息 |
| `F1` | 快捷键说明 |
| `Delete` | 从播放列表移除选中项 |

## 从源码运行

环境要求：Windows 10/11 x64、Python 3.11+（开发用 3.13）、mpv v0.42.0 Windows x64。

```powershell
python -m pip install -r requirements.txt
# 把 mpv.exe 和 vulkan-1.dll 放到 bin\ 目录（或用环境变量 MPV_EXE 指定 mpv.exe）
python src\app_qt.py [可选的媒体文件或 URL]
```

## 构建安装包

前置：安装 Inno Setup 6（`ISCC.exe` 在默认路径即可）。

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

脚本会：下载并校验 mpv v0.42.0 官方 Windows 构建 → 安装依赖 → PyInstaller 目录模式打包 → Inno Setup 生成安装包。产物位于 `dist\YingYinPlayer\` 与 `release\`。

## 目录结构

```
src/app_qt.py            主程序（界面、mpv IPC 后端、各类功能）
src/mpvipc.py            Windows 命名管道 IPC 客户端
installer/YingYinPlayer.iss   Inno Setup 安装脚本
installer/ChineseSimplified.isl  简体中文安装向导翻译（MIT）
assets/                  应用图标
scripts/build.ps1        一键构建脚本
docs/                    README 截图
licenses/                第三方许可证全文
THIRD_PARTY_NOTICES.md   第三方组件与许可说明
```

## 已知边界

- 在线字幕仅使用射手网公开哈希匹配接口（无关键词搜索，冷门或未收录视频可能搜索不到）
- 转码为 3 个固定预设，未开放自定义编码参数
- 内置着色器仅提供 4 个基础效果；复杂效果请自行加载 `.glsl` / `.hook`
- 仅支持 Windows（依赖 `--wid` 嵌入与 Windows 命名管道）
- 自定义滤镜表达式需为当前 mpv 构建支持的滤镜（如 `hflip`、`lavfi=[...]`）

## 致谢

- [mpv](https://github.com/mpv-player/mpv) —— 提供强大的播放内核
- [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/) —— 界面框架
- [PySide6-Fluent-Widgets (QFluentWidgets)](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) —— Windows 11 Fluent 风格控件库（GPLv3）
- [PySideSix-Frameless-Window](https://github.com/zhiyiYo/PyQt-Frameless-Window) —— 无边框窗口支持（LGPLv3）
- [PyInstaller](https://pyinstaller.org/) —— 打包工具
- [Inno Setup](https://jrsoftware.org/isinfo.php) —— 安装程序
- [Inno Setup 简体中文翻译](https://github.com/kira-96/Inno-Setup-Chinese-Simplified-Translation) —— 安装向导中文化
- 射手网公开字幕接口

## 许可证

本项目以 **GPL-3.0-or-later** 发布，全文见 [LICENSE](LICENSE)。第三方组件许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
