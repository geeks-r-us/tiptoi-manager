# PyInstaller entry point for native platform builds.

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

project_root = Path(SPECPATH).resolve().parent
entry_script = project_root / "packaging" / "pyinstaller_entry.py"
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

hiddenimports = [
    *collect_submodules("tiptoi_manager.platform"),
]

a = Analysis(
    [str(entry_script)],
    pathex=[str(src_path)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="tiptoi-manager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="tiptoi-manager",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="tiptoi-manager.app",
        icon=None,
        bundle_identifier="org.tiptoi-manager.app",
    )
