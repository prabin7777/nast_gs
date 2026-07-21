import sys
import os

os.environ["QT_OPENGL"] = "software"
os.environ["QT_QUICK_BACKEND"] = "software"
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
    "--disable-gpu "
    "--disable-gpu-compositing "
    "--ignore-gpu-blocklist "
    "--enable-unsafe-swiftshader"
)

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