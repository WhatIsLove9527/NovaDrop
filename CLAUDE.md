# ytdlp-gui Development Rules

## Project Overview

This project is a Windows desktop yt-dlp GUI built with:

- Python 3
- PySide6
- QThread
- subprocess
- yt-dlp
- ffmpeg

The goal is to create a clean, stable, modern desktop downloader with a strong UX while keeping the underlying download engine reliable and minimal.

The project already supports:

- Video download
- MP3 download
- Video info preview
- Thumbnail preview
- Playlist mode
- Quality parsing
- Manual format selection
- cookies.txt support
- Download speed / ETA
- Real-time logs
- Download cancellation
- Persistent settings
- UTF-8 / GBK / mbcs fallback decoding

---

# Core Principle

UI can evolve aggressively.

Business logic must remain stable.

Do NOT casually modify downloader architecture.

---

# Very Important Rules

## Never modify these casually

Avoid changing unless explicitly requested:

- app/downloader.py core logic
- QThread lifecycle
- subprocess execution model
- yt-dlp command structure
- encoding fallback chain
- signal/slot business flow
- cancellation logic

The downloader is considered stable infrastructure.

UI issues should NOT trigger downloader rewrites.

---

# UI / UX Direction

Preferred direction:

- Modern desktop tool
- Clean information hierarchy
- Calm visual language
- Product feeling over engineering feeling
- Comfortable spacing
- Stable layouts
- Clear grouping

Preferred inspirations:

- Arc
- Raycast
- Linear
- Modern IDM / Motrix
- Clean utility software

Avoid:

- Cyberpunk
- Neon overload
- Over-animation
- Heavy glassmorphism
- Excessive gradients
- Visual clutter

---

# Layout Rules

Qt layout stability is extremely important.

Always prioritize:

- Stable resizing
- No overlapping widgets
- No clipped inputs
- No floating buttons
- No layout collapse

Prefer:

- QVBoxLayout
- QHBoxLayout
- QGridLayout
- QSizePolicy.Expanding

Be careful with:

- setFixedHeight
- setFixedWidth
- nested layouts
- stretch factors

Never compress multiple settings rows into one crowded row.

---

# UI Structure Guidelines

Preferred hierarchy:

1. Top input area
2. Video info card
3. Download settings card
4. Main action area
5. Progress/status area
6. Logs area

Logs should never dominate the interface.

Primary actions should be visually obvious.

Secondary actions should stay visually lighter.

---

# Code Style

## Prefer minimal changes

Do not rewrite large files unless necessary.

Prefer:

- small helper functions
- small widgets
- readable layout builders

Avoid:

- giant monolithic UI functions
- deeply nested inline layouts
- duplicated styling code

---

# subprocess Rules

Always:

- use argument lists
- keep shell=False

Never:

- concatenate shell commands
- expose cookies content
- print sensitive paths unnecessarily

---

# cookies.txt Rules

Only support external cookies.txt files.

Do NOT:

- auto-read browser cookies
- decrypt browser databases
- store account passwords
- upload cookies anywhere

The app should only pass:

--cookies <path>

to yt-dlp.

---

# Encoding Rules

Current encoding fallback is stable and must be preserved:

1. utf-8
2. gbk
3. mbcs
4. utf-8 replace fallback

Do NOT simplify this chain casually.

Windows terminal output is inconsistent.

---

# Download Philosophy

The app should feel:

- lightweight
- responsive
- stable
- practical

Avoid turning it into a bloated download manager too early.

Prefer progressive enhancement.

---

# Feature Priorities

Preferred roadmap:

1. Stable UI
2. Playlist support
3. cookies.txt support
4. aria2 integration
5. Advanced options
6. Final UI polish
7. Packaging

Do not jump into complex systems too early.

---

# Before Finishing Any Task

Always verify:

- no widget overlap
- no broken resizing
- no blocked UI thread
- no downloader regressions
- no broken cancellation
- no encoding regressions

Run:

```powershell
python -m compileall main.py app