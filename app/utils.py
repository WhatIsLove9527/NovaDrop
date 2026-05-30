from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from app.bin_finder import find_aria2, find_ffmpeg, find_ffprobe, find_yt_dlp

_REQUIRED_TOOLS = ("yt-dlp", "ffmpeg")


def find_required_tools() -> dict[str, str | None]:
    """Return resolved paths for *required* external tools (yt-dlp, ffmpeg).

    Priority: ``bin/`` → ``PATH`` fallback.
    """
    return {
        "yt-dlp": find_yt_dlp(),
        "ffmpeg": find_ffmpeg(),
    }


def missing_required_tools() -> list[str]:
    return [name for name, executable in find_required_tools().items() if not executable]


def find_all_tools() -> dict[str, str | None]:
    """Return resolved paths for all detectable tools (including optional)."""
    return {
        "yt-dlp": find_yt_dlp(),
        "ffmpeg": find_ffmpeg(),
        "ffprobe": find_ffprobe(),
        "aria2c": find_aria2(),
    }


def env_status_lines() -> list[str]:
    """Return human-readable startup environment status lines."""
    tools = find_all_tools()
    lines: list[str] = []

    yt = tools.get("yt-dlp")
    lines.append("✓ yt-dlp 已就绪" if yt else "✗ 未检测到 yt-dlp — 请放入 bin/ 或安装到 PATH")

    ffm = tools.get("ffmpeg")
    lines.append("✓ ffmpeg 已就绪" if ffm else "✗ 未检测到 ffmpeg — 放入 bin/ 后即可使用格式转换")

    aria = tools.get("aria2c")
    lines.append("✓ aria2 已就绪" if aria else "○ aria2 未安装，将使用默认下载器（初次使用推荐）")

    return lines


def default_download_directory() -> Path:
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.home()


def validate_url(value: str) -> str | None:
    url = value.strip()
    if not url:
        return "请输入视频链接。"

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return "请输入有效的 http 或 https 视频链接。"

    return None


def validate_download_directory(value: str) -> str | None:
    directory_text = value.strip()
    if not directory_text:
        return "请选择下载目录。"

    directory = Path(directory_text).expanduser()
    if not directory.exists():
        return "下载目录不存在。"

    if not directory.is_dir():
        return "下载路径不是目录。"

    return None
