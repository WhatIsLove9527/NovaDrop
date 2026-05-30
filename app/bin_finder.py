from __future__ import annotations

import shutil
import sys
from pathlib import Path


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def _app_root() -> Path:
    """Return the application root directory.

    In frozen (PyInstaller) mode this is the directory containing the
    executable.  In dev mode it is the project root (parent of the ``app``
    package directory).
    """
    if _is_frozen():
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _bundle_root() -> Path | None:
    """Return the PyInstaller bundle data directory (``_MEIPASS``).

    This is where ``--add-data`` files land in one-dir / one-file builds.
    Returns ``None`` in dev mode.
    """
    mp = getattr(sys, "_MEIPASS", None)
    if mp:
        p = Path(mp)
        if p.is_dir() and p != _app_root():
            return p
    return None


def _exe_name(name: str) -> str:
    """Append ``.exe`` on Windows if not already present."""
    if name.endswith(".exe"):
        return name
    return f"{name}.exe" if sys.platform == "win32" else name


def find_binary(name: str) -> str | None:
    """Locate an external executable using priority lookup.

    Priority (first match wins):

    1. ``<app_root>/bin/<name>`` — user-placed alongside the exe
    2. ``<_MEIPASS>/bin/<name>`` — PyInstaller ``--add-data`` bundled
    3. ``<app_root>/resources/bin/<name>`` / ``<_MEIPASS>/resources/bin/<name>``
    4. ``<app_root>/resources/<name>`` / ``<_MEIPASS>/resources/<name>``
    5. System ``PATH`` via :func:`shutil.which`

    Returns the absolute path as a string, or ``None``.
    """
    exe = _exe_name(name)
    root = _app_root()
    bundle = _bundle_root()
    roots: list[Path] = [root]
    if bundle is not None:
        roots.append(bundle)

    for base in roots:
        for relative in (
            f"bin/{exe}",
            f"resources/bin/{exe}",
            f"resources/{exe}",
        ):
            candidate = base / relative
            if candidate.is_file():
                return str(candidate)

    path_hit = shutil.which(name)
    if path_hit:
        return path_hit
    return shutil.which(exe)


def find_yt_dlp() -> str | None:
    return find_binary("yt-dlp")


def find_ffmpeg() -> str | None:
    return find_binary("ffmpeg")


def find_ffprobe() -> str | None:
    return find_binary("ffprobe")


def find_aria2() -> str | None:
    return find_binary("aria2c")


def local_bin_dir() -> Path:
    """Return the :file:`bin/` directory under the application root."""
    return _app_root() / "bin"


def all_bin_dirs() -> list[Path]:
    """Return all :file:`bin/` directories that should be on PATH.

    Includes both the exe-adjacent :file:`bin/` and (if frozen) the
    PyInstaller-bundled :file:`_internal/bin/`.
    """
    dirs = [local_bin_dir()]
    bundle = _bundle_root()
    if bundle is not None:
        dirs.append(bundle / "bin")
    return dirs


def ensure_local_bin_dir() -> Path:
    """Create the local :file:`bin/` directory if it does not exist."""
    directory = local_bin_dir()
    directory.mkdir(parents=True, exist_ok=True)
    return directory
