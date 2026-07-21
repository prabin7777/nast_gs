from pathlib import Path
from PyQt6 import QtWidgets


def _theme_icon_dir() -> Path:
    folder = Path.home() / ".nast_gs" / "theme_icons"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _write_svg(path: Path, points: str, color: str):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">
<polyline points="{points}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="square" stroke-linejoin="miter"/>
</svg>
"""
    path.write_text(svg, encoding="utf-8")


def _ensure_spinbox_icons():
    folder = _theme_icon_dir()

    icons = {
        "dark_up": folder / "spin_up_dark.svg",
        "dark_down": folder / "spin_down_dark.svg",
        "light_up": folder / "spin_up_light.svg",
        "light_down": folder / "spin_down_light.svg",
    }

    _write_svg(icons["dark_up"], "2,7 5,4 8,7", "#ffffff")
    _write_svg(icons["dark_down"], "2,3 5,6 8,3", "#ffffff")
    _write_svg(icons["light_up"], "2,7 5,4 8,7", "#111111")
    _write_svg(icons["light_down"], "2,3 5,6 8,3", "#111111")

    return {k: v.as_posix() for k, v in icons.items()}


def _spinbox_qss(theme_name: str) -> str:
    icons = _ensure_spinbox_icons()

    if theme_name == "light":
        bg = "#FFFFFF"
        fg = "#111111"
        border = "#BEBEBE"
        btn_bg = "#E9E9E9"
        btn_hover = "#D8D8D8"
        up_icon = icons["light_up"]
        down_icon = icons["light_down"]
    else:
        bg = "#101010"
        fg = "#FFFFFF"
        border = "#3A3A3A"
        btn_bg = "#2A2A2A"
        btn_hover = "#3A3A3A"
        up_icon = icons["dark_up"]
        down_icon = icons["dark_down"]

    return f"""
QSpinBox, QDoubleSpinBox {{
    background-color: {bg};
    color: {fg};
    border: 1px solid {border};
    border-radius: 1px;
    padding-left: 3px;
    padding-right: 15px;
    min-height: 18px;
    max-height: 20px;
    font-size: 7pt;
    selection-background-color: #6C8EC6;
}}

QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 14px;
    height: 9px;
    border-left: 1px solid {border};
    border-bottom: 1px solid {border};
    background-color: {btn_bg};
}}

QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 14px;
    height: 9px;
    border-left: 1px solid {border};
    background-color: {btn_bg};
}}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background-color: {btn_hover};
}}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url("{up_icon}");
    width: 8px;
    height: 8px;
}}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url("{down_icon}");
    width: 8px;
    height: 8px;
}}
"""


def get_theme_qss(theme_name: str) -> str:
    theme_name = "light" if str(theme_name).lower() == "light" else "dark"

    if theme_name == "light":
        base = """
QMainWindow, QWidget {
    background-color: #F4F4F4;
    color: #111111;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 7pt;
}

QWidget#TopHeader {
    background-color: #F4F4F4;
    border-bottom: 1px solid #C8C8C8;
}

QLabel {
    color: #111111;
    background: transparent;
    border: none;
    font-size: 7pt;
}

QLabel#SelectedSatelliteLabel {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #C8C8C8;
    border-radius: 1px;
    padding: 2px 4px;
    font-size: 7pt;
}

QLabel#CreditLabel {
    color: #111111;
    padding-right: 8px;
    font-size: 7pt;
}

QLabel#InfoIconLabel {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #777777;
    border-radius: 5px;
    font-size: 6pt;
    font-weight: bold;
}

QGroupBox {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #C8C8C8;
    border-radius: 1px;
    margin-top: 7px;
    font-weight: normal;
    font-size: 7pt;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 6px;
    padding: 0 3px;
    color: #111111;
}

QPushButton {
    background-color: #E5E5E5;
    color: #111111;
    border: 1px solid #B8B8B8;
    border-radius: 1px;
    padding: 2px 5px;
    min-height: 18px;
    max-height: 21px;
    font-size: 7pt;
}

QPushButton:hover {
    background-color: #D8D8D8;
}

QPushButton:pressed {
    background-color: #C8C8C8;
}

QPushButton:checked {
    background-color: #D9D9D9;
    color: #111111;
}

QPushButton:disabled {
    background-color: #EEEEEE;
    color: #888888;
    border: 1px solid #D0D0D0;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #BEBEBE;
    border-radius: 1px;
    padding-left: 3px;
    padding-right: 3px;
    min-height: 18px;
    max-height: 21px;
    font-size: 7pt;
    selection-background-color: #C8D7E6;
}

QTextEdit, QPlainTextEdit {
    font-family: "Consolas", "Courier New", monospace;
    font-size: 6.5pt;
}

QComboBox {
    padding-right: 18px;
}

QComboBox::drop-down {
    border-left: 1px solid #BEBEBE;
    background-color: #E6E6E6;
    width: 16px;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #111111;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #BEBEBE;
    selection-background-color: #C8D7E6;
    selection-color: #111111;
    outline: none;
    font-size: 7pt;
}

QCheckBox {
    color: #111111;
    spacing: 4px;
    background: transparent;
    font-size: 7pt;
}

QCheckBox::indicator {
    width: 11px;
    height: 11px;
    background-color: #FFFFFF;
    border: 1px solid #888888;
    border-radius: 1px;
}

QCheckBox::indicator:checked {
    background-color: #D0D0D0;
    border: 1px solid #666666;
}

QScrollArea {
    background-color: #F4F4F4;
    border: 1px solid #D2D2D2;
}

QSplitter::handle {
    background-color: #C8C8C8;
    width: 7px;
}

QProgressBar {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #C8C8C8;
    border-radius: 1px;
    text-align: center;
    min-height: 12px;
    max-height: 15px;
    font-size: 6.5pt;
}

QProgressBar::chunk {
    background-color: #AFC4D8;
}

QStatusBar {
    background-color: #EAEAEA;
    color: #111111;
    border-top: 1px solid #C8C8C8;
    font-size: 7pt;
}

QToolTip {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #888888;
    padding: 4px;
    font-size: 7pt;
}
"""
    else:
        base = """
QMainWindow, QWidget {
    background-color: #1E1E1E;
    color: #F2F2F2;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 7pt;
}

QWidget#TopHeader {
    background-color: #1E1E1E;
    border-bottom: 1px solid #303030;
}

QLabel {
    color: #F2F2F2;
    background: transparent;
    border: none;
    font-size: 7pt;
}

QLabel#SelectedSatelliteLabel {
    background-color: #101010;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    border-radius: 1px;
    padding: 2px 4px;
    font-size: 7pt;
}

QLabel#CreditLabel {
    color: #FFFFFF;
    padding-right: 8px;
    font-size: 7pt;
}

QLabel#InfoIconLabel {
    background-color: #111111;
    color: #FFFFFF;
    border: 1px solid #777777;
    border-radius: 5px;
    font-size: 6pt;
    font-weight: bold;
}

QGroupBox {
    background-color: #242424;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    border-radius: 1px;
    margin-top: 7px;
    font-weight: normal;
    font-size: 7pt;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 6px;
    padding: 0 3px;
    color: #FFFFFF;
}

QPushButton {
    background-color: #3A3A3A;
    color: #FFFFFF;
    border: 1px solid #555555;
    border-radius: 1px;
    padding: 2px 5px;
    min-height: 18px;
    max-height: 21px;
    font-size: 7pt;
}

QPushButton:hover {
    background-color: #444444;
}

QPushButton:pressed {
    background-color: #2A2A2A;
}

QPushButton:checked {
    background-color: #555555;
    color: #FFFFFF;
}

QPushButton:disabled {
    background-color: #2A2A2A;
    color: #777777;
    border: 1px solid #333333;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {
    background-color: #101010;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    border-radius: 1px;
    padding-left: 3px;
    padding-right: 3px;
    min-height: 18px;
    max-height: 21px;
    font-size: 7pt;
    selection-background-color: #555555;
}

QTextEdit, QPlainTextEdit {
    font-family: "Consolas", "Courier New", monospace;
    font-size: 6.5pt;
}

QComboBox {
    padding-right: 18px;
}

QComboBox::drop-down {
    border-left: 1px solid #3A3A3A;
    background-color: #2A2A2A;
    width: 16px;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #FFFFFF;
}

QComboBox QAbstractItemView {
    background-color: #101010;
    color: #FFFFFF;
    border: 1px solid #555555;
    selection-background-color: #3A3A3A;
    selection-color: #FFFFFF;
    outline: none;
    font-size: 7pt;
}

QCheckBox {
    color: #FFFFFF;
    spacing: 4px;
    background: transparent;
    font-size: 7pt;
}

QCheckBox::indicator {
    width: 11px;
    height: 11px;
    background-color: #111111;
    border: 1px solid #666666;
    border-radius: 1px;
}

QCheckBox::indicator:checked {
    background-color: #555555;
    border: 1px solid #AAAAAA;
}

QScrollArea {
    background-color: #1E1E1E;
    border: 1px solid #2C2C2C;
}

QSplitter::handle {
    background-color: #353535;
    width: 7px;
}

QProgressBar {
    background-color: #242424;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    border-radius: 1px;
    text-align: center;
    min-height: 12px;
    max-height: 15px;
    font-size: 6.5pt;
}

QProgressBar::chunk {
    background-color: #5B6778;
}

QStatusBar {
    background-color: #2A2A2A;
    color: #E0E0E0;
    border-top: 1px solid #3A3A3A;
    font-size: 7pt;
}

QToolTip {
    background-color: #111111;
    color: #FFFFFF;
    border: 1px solid #777777;
    padding: 4px;
    font-size: 7pt;
}
"""

    return base + _spinbox_qss(theme_name)


def apply_theme(app: QtWidgets.QApplication, theme_name: str):
    if app is None:
        return

    theme_name = "light" if str(theme_name).lower() == "light" else "dark"

    app.setProperty("theme_name", theme_name)
    app.setStyleSheet(get_theme_qss(theme_name))

    for widget in app.topLevelWidgets():
        try:
            widget.setProperty("theme_name", theme_name)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()
        except Exception:
            pass