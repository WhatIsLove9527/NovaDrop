# NovaDrop

轻量、安静、现代的桌面视频下载工具。

由 yt-dlp 与 ffmpeg 驱动，用 PySide6 构建 — 不做网页套壳，就是一个干净的 Windows 桌面应用。

<p align="center">
  <img src="assets/demo.gif" alt="NovaDrop Demo">
</p>

<p align="center">
  <em>截图位置 — 建议放置主界面截图（860×640 或更大），下载中状态、Toast 完成提示可并排展示</em>
</p>

## 功能

- 粘贴链接即获取视频信息与封面预览
- 单视频下载 / 整个播放列表下载
- MP3 音频提取
- 清晰度解析与手动选择
- cookies.txt 账号支持
- aria2 多线程加速（自动检测本地二进制）
- 下载完成 Toast 提示，一键打开文件夹
- 实时日志、速度、ETA
- 可折叠高级选项与日志面板
- 本地 bin 目录自动发现，无需配置 PATH
- PyInstaller 一键打包为独立 exe

## 为什么做这个

市面上已经有很多 yt-dlp 前端，但大多数要么是网页套壳（Electron），要么界面停留在"工具脚本"阶段。NovaDrop 想做一个真正像桌面软件的东西 — 不复杂、不打扰、只是好用。

## 快速开始

### 直接使用（推荐）

从 [Releases](https://github.com/your/repo/releases) 下载最新 `NovaDrop.zip`，解压后：

1. 将 `yt-dlp.exe` 和 `ffmpeg.exe` 放入 `bin/` 目录
2. 双击 `NovaDrop.exe`

不需要安装 Python，不需要配置 PATH。

### 从源码运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## 本地二进制

NovaDrop 启动时按以下顺序查找外部工具：

1. `bin/` 目录（程序同目录下）
2. 系统 PATH

推荐的 `bin/` 目录结构：

```
bin/
├── yt-dlp.exe      # 必需
├── ffmpeg.exe      # 推荐（格式转换与合并）
├── ffprobe.exe     # 可选
└── aria2c.exe      # 可选（下载加速，自动启用）
```

如果 `aria2c.exe` 存在，首次启动会自动启用 aria2 加速。

## 打包发布

```powershell
python build.py
```

输出目录：`dist/NovaDrop/`

打包后的发布目录结构建议：

```
NovaDrop/
├── NovaDrop.exe         # 主程序
├── bin/                 # 用户放置二进制（不打包时手动复制）
│   ├── yt-dlp.exe
│   ├── ffmpeg.exe
│   └── aria2c.exe
└── README.txt           # 简短使用说明
```

- `NovaDrop.exe` — 必须
- `bin/yt-dlp.exe` — 必需（novaDrop 本身不捆绑 yt-dlp）
- `bin/ffmpeg.exe` — 推荐
- `bin/aria2c.exe` — 可选

## FAQ

**需要安装 Python 吗？**

使用打包好的 exe 不需要。从源码运行需要 Python 3.x。

**为什么下载失败？**

最常见的原因：链接需要 cookies、网络受限、yt-dlp 版本过旧。先确认命令行 `yt-dlp <url>` 是否正常。

**aria2 是什么？需要吗？**

aria2 是多线程下载工具，能显著提升大文件下载速度。不是必须的，有了更好。

**支持哪些网站？**

NovaDrop 本身不限制网站 — 实际下载由 yt-dlp 完成，支持范围等同于 yt-dlp。常见平台（YouTube、Bilibili 等）均可使用。

**macOS / Linux 能用吗？**

目前仅支持 Windows。理论上可移植但未测试。

## 项目结构

```
├── main.py              # 入口
├── build.py             # PyInstaller 打包
├── app/
│   ├── window.py        # 主窗口 UI
│   ├── downloader.py    # 下载引擎（QThread + subprocess）
│   ├── widgets.py       # 自定义控件与样式
│   ├── utils.py         # 校验与工具检测
│   └── bin_finder.py    # 本地二进制查找
├── requirements.txt
└── README.md
```

## License

MIT
