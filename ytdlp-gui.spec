# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['D:\\工程\\ytdlp-gui\\main.py'],
    pathex=[],
    binaries=[],
    datas=[('D:\\工程\\ytdlp-gui\\icon.ico', '.'), ('D:\\工程\\ytdlp-gui\\icon.png', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ytdlp-gui',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['D:\\工程\\ytdlp-gui\\icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ytdlp-gui',
)
