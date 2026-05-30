"""PyInstaller packaging script for NovaDrop.

Generates a one-folder build that bundles the application together with
any local binaries placed in the :file:`bin/` directory.

Usage::

    python build.py

The packaged output lands in :file:`dist/NovaDrop/`.
"""

from pathlib import Path
import subprocess
import sys
import shutil

from app import __version__

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
NAME = "NovaDrop"
ENTRY = "main.py"


def _ensure_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
        return
    except ImportError:
        pass
    print("正在安装 PyInstaller ...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])


def _collect_add_data() -> list[str]:
    """Build ``--add-data`` arguments for bundled resources."""
    parts: list[str] = []

    # Icon files
    for icon_name in ("icon.ico", "icon.png"):
        icon_path = ROOT / icon_name
        if icon_path.is_file():
            parts.extend(["--add-data", f"{icon_path};."])

    # Local binaries directory
    bin_dir = ROOT / "bin"
    if bin_dir.is_dir() and any(bin_dir.iterdir()):
        parts.extend(["--add-data", f"{bin_dir};bin"])

    return parts


def _copy_bin_after_build(dist_dir: Path) -> None:
    """Copy the local :file:`bin/` directory to the packaged output.

    This places binaries alongside the exe so users can swap them
    without rebuilding.
    """
    src = ROOT / "bin"
    if not src.is_dir() or not any(src.iterdir()):
        return
    dst = dist_dir / "bin"
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)
    print(f"已复制 bin/ 到 {dst}")


def _build() -> None:
    print(f"NovaDrop v{__version__} — 开始打包")
    _ensure_pyinstaller()

    # Clean previous build artefacts
    if DIST.exists():
        shutil.rmtree(DIST, ignore_errors=True)
    if BUILD.exists():
        shutil.rmtree(BUILD, ignore_errors=True)

    icon_arg: list[str] = []
    for icon_name in ("icon.ico", "icon.png"):
        if (ROOT / icon_name).is_file():
            icon_arg = ["--icon", str(ROOT / icon_name)]
            break

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name",
        NAME,
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--clean",
        *icon_arg,
        *_collect_add_data(),
        str(ROOT / ENTRY),
    ]

    print(f"> {' '.join(command)}")
    subprocess.check_call(command, cwd=str(ROOT))

    dist_dir = DIST / NAME
    if not dist_dir.is_dir():
        print("打包失败：未生成输出目录。")
        sys.exit(1)

    _copy_bin_after_build(dist_dir)

    print(f"\n打包完成，输出目录：{dist_dir}")


if __name__ == "__main__":
    _build()
