from __future__ import annotations

import os
import json
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal


PROGRESS_PATTERN = re.compile(r"(\d+(?:\.\d+)?)%")
SPEED_PATTERN = re.compile(r"\bat\s+([^\s]+/s)", re.IGNORECASE)
ETA_PATTERN = re.compile(r"\bETA\s+([^\s]+)", re.IGNORECASE)
PLAYLIST_ITEM_PATTERN = re.compile(r"downloading (?:item|video)\s+(\d+)\s+of\s+(\d+)", re.IGNORECASE)
RESOLUTION_PATTERN = re.compile(r"^(?:\d{2,5}x\d{2,5}|\d{3,4}p)$", re.IGNORECASE)


@dataclass(frozen=True)
class FormatOption:
    format_id: str
    label: str


@dataclass(frozen=True)
class VideoInfo:
    title: str
    author: str
    duration: int | None
    site: str
    thumbnail_url: str


def decode_output_line(data: bytes) -> str:
    for encoding in ("utf-8", "gbk", "mbcs"):
        try:
            return data.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue

    return data.decode("utf-8", errors="replace")


def cookies_command_options(cookies_path: Path | None) -> list[str]:
    return ["--cookies", str(cookies_path)] if cookies_path else []


def aria2_command_options(aria2_path: Path | None) -> list[str]:
    if not aria2_path:
        return []

    return [
        "--downloader",
        str(aria2_path),
        "--downloader-args",
        "aria2c:-c -x 8 -s 8 -k 1M --max-tries=5 --retry-wait=3",
    ]


class DownloadWorker(QThread):
    log_received = Signal(str, bool)
    progress_changed = Signal(int)
    transfer_metrics_changed = Signal(str, str)
    status_changed = Signal(str)
    download_finished = Signal(bool, bool, str)

    def __init__(
        self,
        url: str,
        output_directory: Path,
        audio_only: bool,
        video_format_id: str | None = None,
        download_playlist: bool = False,
        cookies_path: Path | None = None,
        aria2_path: Path | None = None,
    ) -> None:
        super().__init__()
        self.url = url
        self.output_directory = output_directory
        self.audio_only = audio_only
        self.video_format_id = video_format_id
        self.download_playlist = download_playlist
        self.cookies_path = cookies_path
        self.aria2_path = aria2_path
        self._cancel_requested = threading.Event()
        self._process_lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None

    def cancel(self) -> None:
        self._cancel_requested.set()
        with self._process_lock:
            process = self._process

        if process and process.poll() is None:
            process.terminate()

    def run(self) -> None:
        command = self._build_command()
        if self.aria2_path:
            self.status_changed.emit("正在启动 yt-dlp，使用 aria2 加速...")
            self.log_received.emit("已启用 aria2 加速。", False)
        else:
            self.status_changed.emit("正在启动 yt-dlp...")
        self.log_received.emit(f"> {subprocess.list2cmdline(command)}", False)

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
                shell=False,
                creationflags=self._creation_flags(),
                env=self._subprocess_environment(),
            )
        except OSError as exc:
            self.download_finished.emit(False, False, f"无法启动 yt-dlp：{exc}")
            return

        with self._process_lock:
            self._process = process

        if self.aria2_path and self.download_playlist:
            self.status_changed.emit("正在使用 aria2 加速下载播放列表...")
        elif self.aria2_path:
            self.status_changed.emit("正在使用 aria2 加速下载...")
        else:
            self.status_changed.emit("正在下载播放列表..." if self.download_playlist else "下载进行中...")
        readers = [
            threading.Thread(target=self._read_stream, args=(process.stdout, False), daemon=True),
            threading.Thread(target=self._read_stream, args=(process.stderr, True), daemon=True),
        ]

        for reader in readers:
            reader.start()

        return_code = self._wait_for_process(process)

        for reader in readers:
            reader.join(timeout=1)

        with self._process_lock:
            self._process = None

        if self._cancel_requested.is_set():
            self.download_finished.emit(False, True, "下载已取消。")
        elif return_code == 0:
            self.progress_changed.emit(100)
            self.download_finished.emit(True, False, "下载完成。")
        else:
            self.download_finished.emit(False, False, f"yt-dlp 执行失败，退出码 {return_code}。")

    def _build_command(self) -> list[str]:
        playlist_option = [] if self.download_playlist else ["--no-playlist"]
        cookies_option = cookies_command_options(self.cookies_path)
        aria2_option = aria2_command_options(self.aria2_path)
        if self.audio_only:
            return [
                "yt-dlp",
                *playlist_option,
                *cookies_option,
                *aria2_option,
                "-x",
                "--audio-format",
                "mp3",
                "-P",
                str(self.output_directory),
                self.url,
            ]

        format_selector = f"{self.video_format_id}+ba/b" if self.video_format_id else "bv*+ba/b"
        return [
            "yt-dlp",
            *playlist_option,
            *cookies_option,
            *aria2_option,
            "-f",
            format_selector,
            "-P",
            str(self.output_directory),
            self.url,
        ]

    def _wait_for_process(self, process: subprocess.Popen[bytes]) -> int:
        while True:
            return_code = process.poll()
            if return_code is not None:
                return return_code

            if self._cancel_requested.is_set():
                self._stop_process(process)

            time.sleep(0.1)

    def _stop_process(self, process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return

        try:
            process.terminate()
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
        except OSError:
            return

    def _read_stream(self, stream, stderr_stream: bool) -> None:
        if stream is None:
            return

        buffer = bytearray()
        while True:
            chunk = stream.read(1)
            if chunk == b"":
                self._emit_buffer(buffer, stderr_stream)
                stream.close()
                return

            if chunk in {b"\r", b"\n"}:
                self._emit_buffer(buffer, stderr_stream)
                buffer.clear()
            else:
                buffer.extend(chunk)

    def _emit_buffer(self, buffer: bytearray, stderr_stream: bool) -> None:
        line = decode_output_line(bytes(buffer)).strip()
        if not line:
            return

        self._emit_status_hint(line)
        self._emit_progress(line)
        self._emit_transfer_metrics(line)
        is_error = stderr_stream and self._looks_like_error(line)
        self.log_received.emit(line, is_error)

    def _emit_progress(self, line: str) -> None:
        match = PROGRESS_PATTERN.search(line)
        if not match:
            return

        progress = min(100, max(0, int(float(match.group(1)))))
        self.progress_changed.emit(progress)
        if progress == 100:
            self.status_changed.emit("当前分段下载完成，等待后续处理...")

    def _emit_status_hint(self, line: str) -> None:
        lowered = line.lower()
        playlist_item = PLAYLIST_ITEM_PATTERN.search(line)
        if self.download_playlist and playlist_item:
            current, total = playlist_item.groups()
            self.status_changed.emit(f"正在下载播放列表，当前第 {current} / {total} 个视频...")
        elif self.download_playlist and "downloading playlist" in lowered:
            self.status_changed.emit("正在下载播放列表...")
        elif "read timed out" in lowered or "retrying" in lowered:
            self.status_changed.emit("网络超时，yt-dlp 正在重试...")
        elif "merging formats" in lowered:
            self.status_changed.emit("正在合并音视频...")
        elif "deleting original file" in lowered:
            self.status_changed.emit("正在清理临时文件...")
        elif "destination" in lowered:
            self.status_changed.emit("正在写入文件...")
        elif "fragment" in lowered:
            self.status_changed.emit("正在下载分段...")

    def _emit_transfer_metrics(self, line: str) -> None:
        speed_match = SPEED_PATTERN.search(line)
        eta_match = ETA_PATTERN.search(line)
        if speed_match or eta_match:
            speed = speed_match.group(1) if speed_match else "--"
            eta = eta_match.group(1) if eta_match else "--"
            self.transfer_metrics_changed.emit(speed, eta)

    @staticmethod
    def _looks_like_error(line: str) -> bool:
        lowered = line.lower()
        return "error" in lowered or "failed" in lowered or "traceback" in lowered

    @staticmethod
    def _creation_flags() -> int:
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)

    @staticmethod
    def _subprocess_environment() -> dict[str, str]:
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8"
        return environment


class FormatParseWorker(QThread):
    log_received = Signal(str, bool)
    status_changed = Signal(str)
    parse_finished = Signal(bool, bool, list, str)

    def __init__(self, url: str, cookies_path: Path | None = None) -> None:
        super().__init__()
        self.url = url
        self.cookies_path = cookies_path
        self._cancel_requested = threading.Event()
        self._process_lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._output_lines: list[str] = []

    def cancel(self) -> None:
        self._cancel_requested.set()
        with self._process_lock:
            process = self._process

        if process and process.poll() is None:
            process.terminate()

    def run(self) -> None:
        command = [
            "yt-dlp",
            "--no-playlist",
            *cookies_command_options(self.cookies_path),
            "-F",
            self.url,
        ]
        self.status_changed.emit("正在解析清晰度...")
        self.log_received.emit(f"> {subprocess.list2cmdline(command)}", False)

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
                shell=False,
                creationflags=DownloadWorker._creation_flags(),
                env=DownloadWorker._subprocess_environment(),
            )
        except OSError as exc:
            self.parse_finished.emit(False, False, [], f"无法启动 yt-dlp：{exc}")
            return

        with self._process_lock:
            self._process = process

        readers = [
            threading.Thread(target=self._read_stream, args=(process.stdout, False), daemon=True),
            threading.Thread(target=self._read_stream, args=(process.stderr, True), daemon=True),
        ]
        for reader in readers:
            reader.start()

        return_code = self._wait_for_process(process)

        for reader in readers:
            reader.join(timeout=1)

        with self._process_lock:
            self._process = None

        if self._cancel_requested.is_set():
            self.parse_finished.emit(False, True, [], "清晰度解析已取消。")
            return

        if return_code != 0:
            self.parse_finished.emit(False, False, [], f"清晰度解析失败，退出码 {return_code}。")
            return

        formats = parse_video_formats(self._output_lines)
        if not formats:
            self.parse_finished.emit(
                False,
                False,
                [],
                "未识别到可选视频格式，仍可使用自动最高画质下载。",
            )
            return

        self.parse_finished.emit(True, False, formats, f"已解析到 {len(formats)} 个视频格式。")

    def _wait_for_process(self, process: subprocess.Popen[bytes]) -> int:
        while True:
            return_code = process.poll()
            if return_code is not None:
                return return_code

            if self._cancel_requested.is_set():
                self._stop_process(process)

            time.sleep(0.1)

    def _stop_process(self, process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return

        try:
            process.terminate()
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
        except OSError:
            return

    def _read_stream(self, stream, stderr_stream: bool) -> None:
        if stream is None:
            return

        buffer = bytearray()
        while True:
            chunk = stream.read(1)
            if chunk == b"":
                self._emit_buffer(buffer, stderr_stream)
                stream.close()
                return

            if chunk in {b"\r", b"\n"}:
                self._emit_buffer(buffer, stderr_stream)
                buffer.clear()
            else:
                buffer.extend(chunk)

    def _emit_buffer(self, buffer: bytearray, stderr_stream: bool) -> None:
        line = decode_output_line(bytes(buffer)).strip()
        if not line:
            return

        if not stderr_stream:
            self._output_lines.append(line)

        is_error = stderr_stream and DownloadWorker._looks_like_error(line)
        self.log_received.emit(line, is_error)


class VideoInfoWorker(QThread):
    log_received = Signal(str, bool)
    status_changed = Signal(str)
    info_finished = Signal(bool, bool, object, str)

    def __init__(self, url: str, cookies_path: Path | None = None) -> None:
        super().__init__()
        self.url = url
        self.cookies_path = cookies_path
        self._cancel_requested = threading.Event()
        self._process_lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._output_lines: list[str] = []

    def cancel(self) -> None:
        self._cancel_requested.set()
        with self._process_lock:
            process = self._process

        if process and process.poll() is None:
            process.terminate()

    def run(self) -> None:
        command = [
            "yt-dlp",
            "--no-playlist",
            *cookies_command_options(self.cookies_path),
            "--dump-json",
            self.url,
        ]
        self.status_changed.emit("正在获取视频信息...")
        self.log_received.emit(f"> {subprocess.list2cmdline(command)}", False)

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
                shell=False,
                creationflags=DownloadWorker._creation_flags(),
                env=DownloadWorker._subprocess_environment(),
            )
        except OSError as exc:
            self.info_finished.emit(False, False, None, f"无法启动 yt-dlp：{exc}")
            return

        with self._process_lock:
            self._process = process

        readers = [
            threading.Thread(target=self._read_stream, args=(process.stdout, False), daemon=True),
            threading.Thread(target=self._read_stream, args=(process.stderr, True), daemon=True),
        ]
        for reader in readers:
            reader.start()

        return_code = self._wait_for_process(process)

        for reader in readers:
            reader.join(timeout=1)

        with self._process_lock:
            self._process = None

        if self._cancel_requested.is_set():
            self.info_finished.emit(False, True, None, "获取视频信息已取消。")
            return

        if return_code != 0:
            self.info_finished.emit(False, False, None, f"获取视频信息失败，退出码 {return_code}。")
            return

        info = self._parse_video_info()
        if not info:
            self.info_finished.emit(False, False, None, "未能解析视频信息。")
            return

        self.info_finished.emit(True, False, info, "视频信息获取完成。")

    def _wait_for_process(self, process: subprocess.Popen[bytes]) -> int:
        while True:
            return_code = process.poll()
            if return_code is not None:
                return return_code

            if self._cancel_requested.is_set():
                self._stop_process(process)

            time.sleep(0.1)

    def _stop_process(self, process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return

        try:
            process.terminate()
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
        except OSError:
            return

    def _read_stream(self, stream, stderr_stream: bool) -> None:
        if stream is None:
            return

        buffer = bytearray()
        while True:
            chunk = stream.read(1)
            if chunk == b"":
                self._emit_buffer(buffer, stderr_stream)
                stream.close()
                return

            if chunk in {b"\r", b"\n"}:
                self._emit_buffer(buffer, stderr_stream)
                buffer.clear()
            else:
                buffer.extend(chunk)

    def _emit_buffer(self, buffer: bytearray, stderr_stream: bool) -> None:
        line = decode_output_line(bytes(buffer)).strip()
        if not line:
            return

        if not stderr_stream:
            self._output_lines.append(line)
            return  # stdout is the raw JSON payload — keep internally, suppress from log

        is_error = DownloadWorker._looks_like_error(line)
        self.log_received.emit(line, is_error)

    def _parse_video_info(self) -> VideoInfo | None:
        try:
            payload = json.loads("\n".join(self._output_lines))
        except json.JSONDecodeError:
            return None

        duration = payload.get("duration")
        return VideoInfo(
            title=str(payload.get("title") or "未知标题"),
            author=str(payload.get("uploader") or payload.get("channel") or "未知作者"),
            duration=int(duration) if isinstance(duration, (int, float)) else None,
            site=str(payload.get("extractor_key") or payload.get("extractor") or "未知来源"),
            thumbnail_url=str(payload.get("thumbnail") or ""),
        )


def parse_video_formats(lines: list[str]) -> list[FormatOption]:
    formats: list[FormatOption] = []
    seen_format_ids: set[str] = set()

    for line in lines:
        lowered = line.lower()
        if "audio only" in lowered:
            continue

        parts = line.split()
        if len(parts) < 3:
            continue

        format_id, extension, resolution = parts[:3]
        if format_id in seen_format_ids or not RESOLUTION_PATTERN.match(resolution):
            continue

        details = " ".join(parts[3:])
        label = f"{format_id} | {resolution} | {extension}"
        if details:
            label = f"{label} | {details}"
        if "video only" in lowered:
            label = f"{label} | 仅视频，需合并音频"

        formats.append(FormatOption(format_id=format_id, label=label))
        seen_format_ids.add(format_id)

    return formats
