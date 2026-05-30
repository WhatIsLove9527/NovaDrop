import os
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.bin_finder import _app_root, _bundle_root, all_bin_dirs
from app.window import MainWindow


def _inject_local_bin_to_path() -> None:
    """Prepend all :file:`bin/` directories to ``PATH``.

    This allows ``subprocess`` to discover bundled or user-placed
    binaries (yt-dlp, ffmpeg, aria2, etc.) without requiring users to
    configure their system PATH.
    """
    current_path = os.environ.get("PATH", "")
    segments = current_path.split(os.pathsep)
    for bin_dir in all_bin_dirs():
        path_str = str(bin_dir)
        if path_str not in segments:
            segments.insert(0, path_str)
    os.environ["PATH"] = os.pathsep.join(segments)


def _load_app_icon() -> QIcon:
    """Try to load the application icon from known locations."""
    roots: list[Path] = [_app_root()]
    bundle = _bundle_root()
    if bundle is not None:
        roots.append(bundle)

    for root in roots:
        for candidate in (
            root / "icon.ico",
            root / "icon.png",
            root / "resources" / "icon.ico",
            root / "resources" / "icon.png",
        ):
            if candidate.is_file():
                return QIcon(str(candidate))
    return QIcon()


def main() -> int:
    _inject_local_bin_to_path()

    app = QApplication(sys.argv)
    app.setApplicationName("NovaDrop")
    app.setWindowIcon(_load_app_icon())

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
