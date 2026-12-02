# -*- mode: python ; coding: utf-8 -*-
# Build:  ..\venv\Scripts\python.exe -m PyInstaller GeoSAT.spec --noconfirm
# Output: dist\GeoSAT\GeoSAT.exe  (one-folder build: starts much faster than
# one-file because nothing has to be unpacked to a temp folder on each launch)
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("src/nast_gs/assets", "nast_gs/assets")]
datas += collect_data_files("skyfield")

hiddenimports = collect_submodules("nast_gs") + ["ntplib", "serial.tools.list_ports"]

a = Analysis(
    ["scripts/run_gui_demo.py"],
    pathex=["src"],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "folium", "pandas"],
    noarchive=False,
    optimize=1,
)
# Trim Qt pieces the app never loads (Quick 3D, Quick Controls, Multimedia,
# PDF, sensors, speech, QML modules, Chromium UI translations other than
# English). Saves a few hundred MB of disk without touching any feature.
import re as _re
_DROP_DLL = _re.compile(
    r"Qt6(Quick3D|QuickControls2|QuickDialogs2|QuickTimeline|QuickParticles|QuickEffects|"
    r"QuickTest|QuickVectorImage|QuickShapes|QuickLayouts|QuickTemplates2|Multimedia|Pdf|Sensors|"
    r"TextToSpeech|Test|RemoteObjects|SpatialAudio|ShaderTools|StateMachine|WebSockets|"
    r"WebEngineQuick|WebChannelQuick|PositioningQuick|SerialPort)[A-Za-z]*[.]dll$",
    _re.IGNORECASE,
)


def _drop(dest):
    d = dest.replace("\\", "/").lower()
    if _DROP_DLL.search(d):
        return True
    if "/qt6/qml/" in d:
        return True
    if "/qt6/translations/" in d:
        keep = d.endswith("qtwebengine_locales/en-us.pak") or d.endswith("_en.qm")
        return not keep
    return False


a.binaries = [b for b in a.binaries if not _drop(b[0])]
a.datas = [x for x in a.datas if not _drop(x[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GeoSAT",
    icon="src/nast_gs/assets/geosat.ico",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="GeoSAT",
)
