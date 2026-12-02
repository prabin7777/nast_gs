import sys
import os
import json


def _want_software_render() -> bool:
    """Software rendering is a safe mode, not the default.

    Forcing --disable-gpu made Chromium draw the map on the CPU, which measured
    at ~20 fps while zooming versus a steady 60 fps with the GPU. Chromium already
    falls back to software by itself on GPUs/drivers it knows are broken, so the
    GPU path is safe as a default. Turn safe mode on with either:
      - environment variable NAST_GS_SOFTWARE_RENDER=1, or
      - "software_render": true in ~/.nast_gs_config.json
    """
    env = str(os.environ.get("NAST_GS_SOFTWARE_RENDER", "")).strip().lower()
    if env in ("1", "true", "yes", "on"):
        return True
    if env in ("0", "false", "no", "off"):
        return False
    try:
        with open(os.path.expanduser("~/.nast_gs_config.json"), "r") as f:
            return bool(json.load(f).get("software_render", False))
    except Exception:
        return False


SOFTWARE_RENDER = _want_software_render()

if SOFTWARE_RENDER:
    os.environ["NAST_GS_SOFTWARE_RENDER"] = "1"
    os.environ["QT_OPENGL"] = "software"
    os.environ["QT_QUICK_BACKEND"] = "software"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        "--disable-gpu "
        "--disable-gpu-compositing "
        "--enable-unsafe-swiftshader"
    )
else:
    os.environ["NAST_GS_SOFTWARE_RENDER"] = "0"

from PyQt6 import QtWidgets, QtCore, QtGui

sys.path.insert(
    0,
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "src")
    )
)

from nast_gs.gui.theme_manager import apply_theme
from nast_gs.gui.main_window import MainWindow


def main():
    QtCore.QLocale.setDefault(
        QtCore.QLocale(
            QtCore.QLocale.Language.English,
            QtCore.QLocale.Country.UnitedStates,
        )
    )

    if SOFTWARE_RENDER:
        try:
            QtCore.QCoreApplication.setAttribute(
                QtCore.Qt.ApplicationAttribute.AA_UseSoftwareOpenGL,
                True,
            )
        except Exception:
            pass

    app = QtWidgets.QApplication(sys.argv)
    app.setFont(QtGui.QFont("Segoe UI", 8))

    apply_theme(app, "dark")

    win = MainWindow()
    win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()