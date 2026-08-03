from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any
import json
import re

from nast_gs.prop.propagator import current_state


MISSION_QSS_DARK = """
QWidget {
    background-color: #1E1E1E;
    color: #FFFFFF;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 8pt;
}

QLabel {
    color: #FFFFFF;
    background: transparent;
    border: none;
    font-size: 8pt;
}

QLabel#MissionTitle {
    font-size: 10pt;
    font-weight: bold;
    color: #FFFFFF;
}

QLabel#MissionState {
    font-size: 9pt;
    font-weight: bold;
    color: #FFFFFF;
}

QGroupBox {
    background-color: #242424;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    border-radius: 6px;
    margin-top: 8px;
    font-weight: normal;
    font-size: 8pt;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 7px;
    padding: 0 3px;
    color: #FFFFFF;
    background-color: #1E1E1E;
}

QPushButton {
    background-color: #3A3A3A;
    color: #FFFFFF;
    border: 1px solid #777777;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 26px;
    font-size: 8pt;
    font-weight: bold;
}

QPushButton:hover {
    background-color: #444444;
    border: 1px solid #AAAAAA;
}

QPushButton:pressed {
    background-color: #2A2A2A;
}

QPushButton:checked {
    background-color: #555555;
    color: #FFFFFF;
}

QTextEdit, QPlainTextEdit {
    background-color: #000000;
    color: #FFFFFF;
    border: 1px solid #555555;
    border-radius: 6px;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 8pt;
    padding: 6px;
    selection-background-color: #555555;
}

QSpinBox, QDoubleSpinBox {
    background-color: #101010;
    color: #FFFFFF;
    border: 1px solid #555555;
    min-height: 20px;
}

QCheckBox {
    color: #FFFFFF;
    spacing: 5px;
}

QCheckBox::indicator {
    width: 13px;
    height: 13px;
    background: #202020;
    border: 1px solid #888888;
}

QCheckBox::indicator:checked {
    background: #BDBDBD;
    border: 1px solid #AAAAAA;
}

QTableWidget, QTableView {
    background-color: #101010;
    color: #FFFFFF;
    gridline-color: #3A3A3A;
    border: 1px solid #3A3A3A;
    selection-background-color: #555555;
    font-size: 8pt;
}

QHeaderView::section {
    background-color: #303030;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    padding: 3px;
    font-size: 8pt;
    font-weight: normal;
}

QProgressBar {
    background-color: #101010;
    color: #FFFFFF;
    border: 1px solid #555555;
    border-radius: 6px;
    text-align: center;
    min-height: 16px;
    max-height: 18px;
    font-size: 7.5pt;
}

QProgressBar::chunk {
    background-color: #888888;
}

QScrollBar:vertical {
    background: #151515;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #555555;
    min-height: 20px;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #151515;
    height: 10px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background: #555555;
    min-width: 20px;
}
"""


MISSION_QSS_LIGHT = """
QWidget {
    background-color: #F4F4F4;
    color: #111111;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 8pt;
}

QLabel {
    color: #111111;
    background: transparent;
    border: none;
    font-size: 8pt;
}

QLabel#MissionTitle {
    font-size: 10pt;
    font-weight: bold;
    color: #111111;
}

QLabel#MissionState {
    font-size: 9pt;
    font-weight: bold;
    color: #111111;
}

QGroupBox {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #CFCFCF;
    border-radius: 6px;
    margin-top: 8px;
    font-weight: normal;
    font-size: 8pt;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 7px;
    padding: 0 3px;
    color: #111111;
    background-color: #F4F4F4;
}

QPushButton {
    background-color: #E6E6E6;
    color: #111111;
    border: 1px solid #9E9E9E;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 26px;
    font-size: 8pt;
    font-weight: bold;
}

QPushButton:hover {
    background-color: #DCDCDC;
    border: 1px solid #555555;
}

QPushButton:pressed {
    background-color: #CFCFCF;
}

QPushButton:checked {
    background-color: #C8C8C8;
    color: #111111;
}

QTextEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #BDBDBD;
    border-radius: 6px;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 8pt;
    padding: 6px;
    selection-background-color: #CFCFCF;
}

QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #BDBDBD;
    min-height: 20px;
}

QCheckBox {
    color: #111111;
    spacing: 5px;
}

QCheckBox::indicator {
    width: 13px;
    height: 13px;
    background: #FFFFFF;
    border: 1px solid #777777;
}

QCheckBox::indicator:checked {
    background: #777777;
    border: 1px solid #555555;
}

QTableWidget, QTableView {
    background-color: #FFFFFF;
    color: #111111;
    gridline-color: #CFCFCF;
    border: 1px solid #CFCFCF;
    selection-background-color: #CFCFCF;
    font-size: 8pt;
}

QHeaderView::section {
    background-color: #E8E8E8;
    color: #111111;
    border: 1px solid #CFCFCF;
    padding: 3px;
    font-size: 8pt;
    font-weight: normal;
}

QProgressBar {
    background-color: #FFFFFF;
    color: #111111;
    border: 1px solid #BDBDBD;
    border-radius: 6px;
    text-align: center;
    min-height: 16px;
    max-height: 18px;
    font-size: 7.5pt;
}

QProgressBar::chunk {
    background-color: #888888;
}

QScrollBar:vertical {
    background: #EFEFEF;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #B0B0B0;
    min-height: 20px;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #EFEFEF;
    height: 10px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background: #B0B0B0;
    min-width: 20px;
}
"""


def get_mission_qss(theme_name: str) -> str:
    if str(theme_name).lower() == "light":
        return MISSION_QSS_LIGHT

    return MISSION_QSS_DARK


MISSION_STEPS = [
    "TLE",
    "PASS",
    "WAIT",
    "AOS",
    "TRACK",
    "TCA",
    "LOS",
    "DONE",
]


def _format_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def _format_short_dt(dt: datetime) -> str:
    return dt.strftime("%H:%M:%S UTC")


def _format_time_left(seconds: float) -> str:
    seconds = max(0, int(seconds))

    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60

    return f"{h:02d}:{m:02d}:{s:02d}"


def _safe_filename(text: str) -> str:
    text = str(text or "Satellite").strip()
    text = re.sub(r"[^A-Za-z0-9_\\-]+", "_", text)
    text = text.strip("_")

    return text or "Satellite"


def _quality_from_elevation(max_el: float) -> str:
    if max_el >= 60:
        return "Excellent"

    if max_el >= 30:
        return "Good"

    if max_el >= 10:
        return "Weak"

    return "Very Low"


def pass_quality_score(
    max_el: float,
    duration_s: int,
    signal_dbfs: Optional[float] = None,
):
    score = 0

    if max_el >= 60:
        score += 50
    elif max_el >= 30:
        score += 38
    elif max_el >= 15:
        score += 25
    elif max_el >= 5:
        score += 12

    duration_min = duration_s / 60.0

    if duration_min >= 10:
        score += 25
    elif duration_min >= 6:
        score += 18
    elif duration_min >= 3:
        score += 10
    else:
        score += 4

    if signal_dbfs is not None:
        if signal_dbfs >= -35:
            score += 25
        elif signal_dbfs >= -50:
            score += 18
        elif signal_dbfs >= -65:
            score += 8

    score = max(0, min(100, score))

    if score >= 80:
        label = "Excellent"
    elif score >= 60:
        label = "Good"
    elif score >= 40:
        label = "Weak"
    else:
        label = "Very Low"

    return score, label


def compute_next_passes(
    tle: List[str],
    gs_lat: float,
    gs_lon: float,
    hours: int = 24,
    step_s: int = 120,
    max_passes: int = 6,
) -> List[Dict[str, Any]]:
    now = datetime.utcnow()
    end_time = now + timedelta(hours=hours)

    passes = []
    inside_pass = False

    pass_start = None
    pass_end = None
    max_el = -999.0
    tca_time = None
    start_az = None
    end_az = None
    profile = []

    t = now

    while t <= end_time:
        try:
            st = current_state(tle, t, gs_lat, gs_lon)
            el = float(st.get("eldeg", -999.0))
            az = float(st.get("azdeg", 0.0))
        except Exception:
            el = -999.0
            az = 0.0

        if el > 0.0 and not inside_pass:
            inside_pass = True
            pass_start = t
            pass_end = t
            max_el = el
            tca_time = t
            start_az = az
            end_az = az
            profile = [(t, el)]

        elif el > 0.0 and inside_pass:
            pass_end = t
            end_az = az
            profile.append((t, el))

            if el > max_el:
                max_el = el
                tca_time = t

        elif el <= 0.0 and inside_pass:
            inside_pass = False

            if pass_start is not None and pass_end is not None and tca_time is not None:
                duration_s = max(0, int((pass_end - pass_start).total_seconds()))
                score, score_label = pass_quality_score(max_el, duration_s)

                passes.append(
                    {
                        "aos": pass_start,
                        "los": pass_end,
                        "tca": tca_time,
                        "max_el": max_el,
                        "duration_s": duration_s,
                        "start_az": start_az,
                        "end_az": end_az,
                        "quality": _quality_from_elevation(max_el),
                        "score": score,
                        "score_label": score_label,
                        "profile": profile,
                    }
                )

                if len(passes) >= max_passes:
                    break

            pass_start = None
            pass_end = None
            max_el = -999.0
            tca_time = None
            start_az = None
            end_az = None
            profile = []

        t += timedelta(seconds=step_s)

    return passes


class PassComputeWorker(QtCore.QObject):
    finished = QtCore.pyqtSignal(object, object, str)

    def __init__(self, ctx_key, tle, gs_lat: float, gs_lon: float):
        super().__init__()

        self.ctx_key = ctx_key
        self.tle = tle
        self.gs_lat = float(gs_lat)
        self.gs_lon = float(gs_lon)

    def run(self):
        try:
            passes = compute_next_passes(
                tle=self.tle,
                gs_lat=self.gs_lat,
                gs_lon=self.gs_lon,
                hours=24,
                step_s=120,
                max_passes=6,
            )
            self.finished.emit(self.ctx_key, passes, "")
        except Exception as e:
            self.finished.emit(self.ctx_key, [], str(e))


class MissionTimelineWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.current_step = "TLE"
        self.completed_steps = set()
        self.current_theme = "dark"

        self.setMinimumHeight(50)
        self.setMaximumHeight(54)

    def set_theme(self, theme_name: str):
        self.current_theme = "light" if str(theme_name).lower() == "light" else "dark"
        self.update()

    def _colors(self):
        if self.current_theme == "light":
            return {
                "bg": QtGui.QColor("#F4F4F4"),
                "line": QtGui.QColor("#BDBDBD"),
                "current_fill": QtGui.QColor("#777777"),
                "current_border": QtGui.QColor("#333333"),
                "current_text": QtGui.QColor("#111111"),
                "done_fill": QtGui.QColor("#CFCFCF"),
                "done_border": QtGui.QColor("#777777"),
                "done_text": QtGui.QColor("#333333"),
                "pending_fill": QtGui.QColor("#FFFFFF"),
                "pending_border": QtGui.QColor("#AAAAAA"),
                "pending_text": QtGui.QColor("#555555"),
            }

        return {
            "bg": QtGui.QColor("#1E1E1E"),
            "line": QtGui.QColor("#555555"),
            "current_fill": QtGui.QColor("#D8D8D8"),
            "current_border": QtGui.QColor("#FFFFFF"),
            "current_text": QtGui.QColor("#FFFFFF"),
            "done_fill": QtGui.QColor("#777777"),
            "done_border": QtGui.QColor("#BDBDBD"),
            "done_text": QtGui.QColor("#D8D8D8"),
            "pending_fill": QtGui.QColor("#303030"),
            "pending_border": QtGui.QColor("#777777"),
            "pending_text": QtGui.QColor("#CCCCCC"),
        }

    def set_step(self, step: str):
        step = str(step or "").upper()

        if step not in MISSION_STEPS:
            return

        self.current_step = step
        current_index = MISSION_STEPS.index(step)
        self.completed_steps = set(MISSION_STEPS[:current_index])
        self.update()

    def paintEvent(self, event):
        colors = self._colors()

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        painter.fillRect(rect, colors["bg"])

        margin_x = 18
        y = 24
        radius = 7

        total = len(MISSION_STEPS)
        usable_w = max(1, rect.width() - margin_x * 2)
        gap = usable_w / max(1, total - 1)

        painter.setPen(QtGui.QPen(colors["line"], 2))
        painter.drawLine(margin_x, y, rect.width() - margin_x, y)

        for i, step in enumerate(MISSION_STEPS):
            x = int(margin_x + i * gap)

            if step == self.current_step:
                fill = colors["current_fill"]
                border = colors["current_border"]
                text = colors["current_text"]
            elif step in self.completed_steps:
                fill = colors["done_fill"]
                border = colors["done_border"]
                text = colors["done_text"]
            else:
                fill = colors["pending_fill"]
                border = colors["pending_border"]
                text = colors["pending_text"]

            painter.setPen(QtGui.QPen(border, 1.2))
            painter.setBrush(fill)
            painter.drawEllipse(QtCore.QPoint(x, y), radius, radius)

            painter.setPen(text)

            font = painter.font()
            font.setPointSize(7)
            font.setBold(True)
            painter.setFont(font)

            text_rect = QtCore.QRect(x - 24, y + 10, 48, 18)
            painter.drawText(
                text_rect,
                QtCore.Qt.AlignmentFlag.AlignCenter,
                step,
            )

        painter.end()


class ElevationGraphWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.points: List[tuple] = []
        self.current_theme = "dark"
        self.setMinimumHeight(90)

    def set_theme(self, theme_name: str):
        self.current_theme = "light" if str(theme_name).lower() == "light" else "dark"
        self.update()

    def _colors(self):
        if self.current_theme == "light":
            return {
                "bg": QtGui.QColor("#FFFFFF"),
                "grid": QtGui.QColor("#D0D0D0"),
                "axis": QtGui.QColor("#A0A0A0"),
                "text": QtGui.QColor("#111111"),
                "muted": QtGui.QColor("#555555"),
                "line": QtGui.QColor("#555555"),
                "point": QtGui.QColor("#777777"),
                "point_border": QtGui.QColor("#222222"),
            }

        return {
            "bg": QtGui.QColor("#101010"),
            "grid": QtGui.QColor("#3A3A3A"),
            "axis": QtGui.QColor("#777777"),
            "text": QtGui.QColor("#CCCCCC"),
            "muted": QtGui.QColor("#CCCCCC"),
            "line": QtGui.QColor("#D8D8D8"),
            "point": QtGui.QColor("#AAAAAA"),
            "point_border": QtGui.QColor("#FFFFFF"),
        }

    def set_profile(self, points: List[tuple]):
        self.points = list(points or [])
        self.update()

    def clear_profile(self):
        self.points = []
        self.update()

    def paintEvent(self, event):
        colors = self._colors()

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        painter.fillRect(rect, colors["bg"])

        left = 38
        right = 10
        top = 8
        bottom = 24

        plot = QtCore.QRect(
            left,
            top,
            max(10, rect.width() - left - right),
            max(10, rect.height() - top - bottom),
        )

        painter.setPen(QtGui.QPen(colors["grid"], 1))

        for i in range(0, 4):
            y = plot.bottom() - int(plot.height() * i / 3)
            painter.drawLine(plot.left(), y, plot.right(), y)

        for i in range(0, 5):
            x = plot.left() + int(plot.width() * i / 4)
            painter.drawLine(x, plot.top(), x, plot.bottom())

        painter.setPen(QtGui.QPen(colors["axis"], 1))
        painter.drawRect(plot)

        painter.setPen(colors["text"])
        font = painter.font()
        font.setPointSize(7)
        painter.setFont(font)

        painter.drawText(6, plot.top() + 8, "90°")
        painter.drawText(6, plot.center().y() + 4, "45°")
        painter.drawText(10, plot.bottom(), "0°")

        if not self.points:
            painter.setPen(colors["muted"])
            painter.drawText(
                plot,
                QtCore.Qt.AlignmentFlag.AlignCenter,
                "No elevation profile",
            )
            painter.end()
            return

        max_el = 90.0
        n = len(self.points)
        path = QtGui.QPainterPath()

        for i, (_t, el) in enumerate(self.points):
            x = plot.left() + (plot.width() * i / max(1, n - 1))
            y = plot.bottom() - (plot.height() * max(0.0, min(max_el, el)) / max_el)

            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        painter.setPen(QtGui.QPen(colors["line"], 2))
        painter.drawPath(path)

        max_index = 0
        max_value = -999.0

        for i, (_t, el) in enumerate(self.points):
            if el > max_value:
                max_value = el
                max_index = i

        max_x = plot.left() + (plot.width() * max_index / max(1, n - 1))
        max_y = plot.bottom() - (plot.height() * max(0.0, min(max_el, max_value)) / max_el)

        painter.setPen(QtGui.QPen(colors["point_border"], 1))
        painter.setBrush(colors["point"])
        painter.drawEllipse(QtCore.QPointF(max_x, max_y), 4, 4)

        painter.setPen(colors["text"])
        painter.drawText(
            QtCore.QRect(plot.left(), plot.bottom() + 4, plot.width(), 18),
            QtCore.Qt.AlignmentFlag.AlignCenter,
            f"AOS     TCA Max EL {max_value:.1f}°     LOS",
        )

        painter.end()


class OperatorChecklistWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.current_theme = "dark"

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Check", "Status"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setDefaultSectionSize(19)
        self.table.setMinimumHeight(122)
        self.table.setMaximumHeight(152)

        layout.addWidget(self.table)

    def set_theme(self, theme_name: str):
        self.current_theme = "light" if str(theme_name).lower() == "light" else "dark"

    def _status_color(self, ok: bool) -> QtGui.QColor:
        if self.current_theme == "light":
            return QtGui.QColor("#333333" if ok else "#777777")

        return QtGui.QColor("#D8D8D8" if ok else "#AFAFAF")

    def set_items(self, items: List[tuple]):
        self.table.setRowCount(len(items))

        for row, (name, ok, message) in enumerate(items):
            name_item = QtWidgets.QTableWidgetItem(str(name))
            status_text = f"OK - {message}" if ok else f"-- {message}"

            status_item = QtWidgets.QTableWidgetItem(status_text)
            status_item.setForeground(self._status_color(bool(ok)))

            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, status_item)


class MissionRecorder:
    def __init__(self):
        self.active = False
        self.folder: Optional[Path] = None
        self.log_file: Optional[Path] = None
        self.pass_info_file: Optional[Path] = None

    def start(self, sat_name: str, pass_info: dict):
        base = Path.cwd() / "Recordings"
        base.mkdir(parents=True, exist_ok=True)

        stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_UTC")
        folder = base / f"{_safe_filename(sat_name)}_{stamp}"
        folder.mkdir(parents=True, exist_ok=True)

        self.folder = folder
        self.log_file = folder / "mission_log.txt"
        self.pass_info_file = folder / "pass_info.json"
        self.active = True

        try:
            self.pass_info_file.write_text(
                json.dumps(pass_info, indent=2, default=str),
                encoding="utf-8",
            )
        except Exception:
            pass

        self.write_log("Mission recording started.")
        return folder

    def write_log(self, text: str):
        if not self.active or self.log_file is None:
            return

        try:
            now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
            with self.log_file.open("a", encoding="utf-8") as f:
                f.write(f"[{now}] {text}\n")
        except Exception:
            pass

    def stop(self):
        self.write_log("Mission recording stopped.")
        self.active = False
        return self.folder


class PassPredictionWindow(QtWidgets.QMainWindow):
    def __init__(
        self,
        parent=None,
        tle: Optional[List[str]] = None,
        sat_name: str = "Satellite",
        gs_lat: float = 0.0,
        gs_lon: float = 0.0,
        gs_alt: float = 0.0,
    ):
        super().__init__(parent)

        self.tle = tle
        self.sat_name = sat_name
        self.gs_lat = float(gs_lat)
        self.gs_lon = float(gs_lon)
        self.gs_alt = float(gs_alt)
        self.current_theme = self._read_theme(parent)

        self.setWindowTitle("Next Pass Prediction Table")
        self.resize(980, 460)
        self.setMinimumSize(820, 360)
        self.setStyleSheet(get_mission_qss(self.current_theme) + '\n/* MISSION_CONTROL_FILLETED_CLEAN_LAYOUT */\nQGroupBox {\n    border-radius: 8px;\n}\n\nQPushButton {\n    border-radius: 7px;\n    font-weight: normal;\n}\n\nQLineEdit,\nQTextEdit,\nQPlainTextEdit,\nQSpinBox,\nQDoubleSpinBox,\nQTableWidget,\nQTableView,\nQProgressBar {\n    border-radius: 7px;\n}\n\nQProgressBar {\n    min-height: 20px;\n    max-height: 22px;\n}\n')

        central = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        header = QtWidgets.QLabel("Next Pass Prediction Table")
        header.setObjectName("MissionTitle")

        self.info_label = QtWidgets.QLabel("--")

        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels(
            [
                "Satellite",
                "AOS",
                "TCA",
                "LOS",
                "Max EL",
                "Duration",
                "Direction",
                "Quality",
                "Score",
            ]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setDefaultSectionSize(22)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(4)

        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.refresh_btn.setObjectName("SmallDialogButton")
        self.refresh_btn.setFixedSize(76, 22)
        self.refresh_btn.clicked.connect(self.refresh_predictions)

        self.close_btn = QtWidgets.QPushButton("Close")
        self.close_btn.setObjectName("SmallDialogButton")
        self.close_btn.setFixedSize(76, 22)
        self.close_btn.clicked.connect(self.close)

        btn_row.addStretch(1)
        btn_row.addWidget(self.refresh_btn, 0)
        btn_row.addWidget(self.close_btn, 0)

        layout.addWidget(header)
        layout.addWidget(self.info_label)
        layout.addWidget(self.table, 1)
        layout.addLayout(btn_row)

        self.setCentralWidget(central)
        self.refresh_theme_styles(self.current_theme)
        self.refresh_predictions()

    def _read_theme(self, parent=None):
        try:
            if parent is not None and hasattr(parent, "current_theme"):
                return "light" if str(parent.current_theme).lower() == "light" else "dark"

            if parent is not None and hasattr(parent, "main_window"):
                theme_name = getattr(parent.main_window, "current_theme", None)
                if theme_name is not None:
                    return "light" if str(theme_name).lower() == "light" else "dark"

            app = QtWidgets.QApplication.instance()
            if app is not None:
                theme_name = app.property("theme_name")
                if theme_name is not None:
                    return "light" if str(theme_name).lower() == "light" else "dark"
        except Exception:
            pass

        return "dark"

    def refresh_theme_styles(self, theme_name=None):
        if theme_name is None:
            theme_name = self._read_theme(self.parent())

        self.current_theme = "light" if str(theme_name).lower() == "light" else "dark"
        self.setStyleSheet(get_mission_qss(self.current_theme) + '\n/* MISSION_CONTROL_FILLETED_CLEAN_LAYOUT */\nQGroupBox {\n    border-radius: 8px;\n}\n\nQPushButton {\n    border-radius: 7px;\n    font-weight: normal;\n}\n\nQLineEdit,\nQTextEdit,\nQPlainTextEdit,\nQSpinBox,\nQDoubleSpinBox,\nQTableWidget,\nQTableView,\nQProgressBar {\n    border-radius: 7px;\n}\n\nQProgressBar {\n    min-height: 20px;\n    max-height: 22px;\n}\n')

        if self.current_theme == "light":
            self.info_label.setStyleSheet("font-size: 8pt; color: #555555;")
            small_button_style = """
                QPushButton#SmallDialogButton {
                    background-color: #E6E6E6;
                    color: #111111;
                    border: 1px solid #9E9E9E;
                    border-radius: 6px;
                    padding: 1px 6px;
                    font-size: 8pt;
                    font-weight: normal;
                    min-height: 20px;
                    max-height: 22px;
                }

                QPushButton#SmallDialogButton:hover {
                    background-color: #DCDCDC;
                    border: 1px solid #777777;
                }

                QPushButton#SmallDialogButton:pressed {
                    background-color: #CFCFCF;
                }
            """
        else:
            self.info_label.setStyleSheet("font-size: 8pt; color: #DDDDDD;")
            small_button_style = """
                QPushButton#SmallDialogButton {
                    background-color: #3A3A3A;
                    color: #FFFFFF;
                    border: 1px solid #555555;
                    border-radius: 6px;
                    padding: 1px 6px;
                    font-size: 8pt;
                    font-weight: normal;
                    min-height: 20px;
                    max-height: 22px;
                }

                QPushButton#SmallDialogButton:hover {
                    background-color: #444444;
                    border: 1px solid #777777;
                }

                QPushButton#SmallDialogButton:pressed {
                    background-color: #2A2A2A;
                }
            """

        try:
            self.refresh_btn.setStyleSheet(small_button_style)
            self.close_btn.setStyleSheet(small_button_style)
        except Exception:
            pass

        self.update()

    def update_context(
        self,
        tle: List[str],
        sat_name: str,
        gs_lat: float,
        gs_lon: float,
        gs_alt: float = 0.0,
    ):
        self.tle = tle
        self.sat_name = sat_name
        self.gs_lat = float(gs_lat)
        self.gs_lon = float(gs_lon)
        self.gs_alt = float(gs_alt)
        self.refresh_predictions()

    def refresh_predictions(self):
        self.table.setRowCount(0)

        if not self.tle:
            self.info_label.setText("No TLE selected. Load and propagate a satellite first.")
            return

        self.info_label.setText(
            f"Satellite: {self.sat_name} | Ground Station: "
            f"{self.gs_lat:.6f}, {self.gs_lon:.6f}, {self.gs_alt:.1f} m | Window: next 24 hours"
        )

        QtWidgets.QApplication.processEvents(
            QtCore.QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents
        )

        passes = compute_next_passes(
            tle=self.tle,
            gs_lat=self.gs_lat,
            gs_lon=self.gs_lon,
            hours=24,
            step_s=120,
            max_passes=10,
        )

        self.table.setRowCount(len(passes))

        for row, p in enumerate(passes):
            direction = f"{p.get('start_az', 0.0):.0f}° → {p.get('end_az', 0.0):.0f}°"
            duration_min = p["duration_s"] / 60.0

            values = [
                self.sat_name,
                _format_dt(p["aos"]),
                _format_dt(p["tca"]),
                _format_dt(p["los"]),
                f"{p['max_el']:.1f}°",
                f"{duration_min:.1f} min",
                direction,
                p["quality"],
                f"{p['score']} / {p['score_label']}",
            ]

            for col, value in enumerate(values):
                item = QtWidgets.QTableWidgetItem(str(value))
                item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, item)

        if not passes:
            self.info_label.setText(
                f"Satellite: {self.sat_name} | No visible passes found in the next 24 hours."
            )


class MissionControlWindow(QtWidgets.QMainWindow):
    def __init__(self, main_window):
        super().__init__(main_window)

        self.main_window = main_window
        self.current_theme = self._read_theme_from_main_window()

        self.pass_list: List[Dict[str, Any]] = []
        self.active_pass: Optional[Dict[str, Any]] = None

        self.mission_running = False
        self.tracking_started_by_mission = False

        self._last_context_key = None
        self._pending_context_key = None
        self._last_log_message = ""
        self._pass_thread = None
        self._pass_worker = None

        self.recorder = MissionRecorder()
        self.record_folder = None
        self.signal_detected_once = False
        self.signal_threshold_dbfs = -55

        self.setWindowTitle("Mission Control Mode")
        self.resize(1080, 720)
        self.setMinimumSize(960, 640)
        self.setStyleSheet(get_mission_qss(self.current_theme))

        central = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        title_row = QtWidgets.QHBoxLayout()
        title_row.setSpacing(8)

        title = QtWidgets.QLabel("Mission Control Mode")
        title.setObjectName("MissionTitle")

        self.state_big_label = QtWidgets.QLabel("Idle")
        self.state_big_label.setObjectName("MissionState")
        self.state_big_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)

        title_row.addWidget(title, 1)
        title_row.addWidget(self.state_big_label, 0)

        self.timeline = MissionTimelineWidget()
        self.timeline.set_theme(self.current_theme)

        # Mission body uses a normal layout, not a splitter.
        # This prevents the vertical splitter/drag border from painting over
        # the left boxes, elevation graph, buttons, and mission log.
        self.mission_body = QtWidgets.QWidget()
        body_layout = QtWidgets.QHBoxLayout(self.mission_body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(10)

        left_widget = QtWidgets.QWidget()
        left_widget.setFixedWidth(360)
        left_widget.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Fixed,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        left_layout = QtWidgets.QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        right_widget = QtWidgets.QWidget()
        right_widget.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        right_layout = QtWidgets.QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        left_layout.addWidget(self._build_status_box(), 0)
        left_layout.addWidget(self._build_signal_box(), 0)
        left_layout.addWidget(self._build_rotor_safety_box(), 0)
        left_layout.addWidget(self._build_checklist_box(), 1)

        self.elevation_graph_box = self._build_elevation_graph_box()
        right_layout.addWidget(self.elevation_graph_box, 0)

        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("Mission Progress: %p%")
        self.progress.setFixedHeight(20)
        right_layout.addWidget(self.progress, 0)

        right_layout.addLayout(self._build_button_row(), 0)
        right_layout.addSpacing(6)

        self.mission_log_box = self._build_log_box()
        right_layout.addWidget(self.mission_log_box, 3)

        right_layout.setStretch(0, 0)
        right_layout.setStretch(1, 0)
        right_layout.setStretch(2, 0)
        right_layout.setStretch(3, 0)
        right_layout.setStretch(4, 3)

        body_layout.addWidget(left_widget, 0)
        body_layout.addWidget(right_widget, 1)

        root.addLayout(title_row)
        root.addWidget(self.timeline)
        root.addWidget(self.mission_body, 1)

        self.setCentralWidget(central)

        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._mission_tick)

        self.refresh_theme_styles(self.current_theme)
        QtCore.QTimer.singleShot(0, self._layout_mission_log_box)
        QtCore.QTimer.singleShot(120, self._layout_mission_log_box)
        QtCore.QTimer.singleShot(120, self.prepare_mission_context)


    def _mission_splitter_style(self) -> str:
        if str(getattr(self, "current_theme", "dark")).lower() == "light":
            return """
            QSplitter#MissionContentSplitter::handle {
                background-color: #D0D0D0;
                border: 0px solid transparent;
                border-radius: 6px;
                width: 6px;
            }

            QSplitter#MissionContentSplitter::handle:hover {
                background-color: #B8DFF0;
            }
            """

        return """
        QSplitter#MissionContentSplitter::handle {
            background-color: #4A4A4A;
            border: 0px solid transparent;
            border-radius: 6px;
            width: 6px;
        }

        QSplitter#MissionContentSplitter::handle:hover {
            background-color: #6A6A6A;
        }
        """

    def _refresh_mission_splitter_style(self):
        try:
            if hasattr(self, "content_split"):
                self.content_split.setStyleSheet(self._mission_splitter_style())
        except Exception:
            pass

    def _read_theme_from_main_window(self):
        try:
            theme_name = getattr(self.main_window, "current_theme", None)

            if theme_name is None:
                app = QtWidgets.QApplication.instance()
                if app is not None:
                    theme_name = app.property("theme_name")

            return "light" if str(theme_name).lower() == "light" else "dark"
        except Exception:
            return "dark"

    def _strong_text_color(self):
        if getattr(self, "current_theme", "dark") == "light":
            return "#111111"
        return "#FFFFFF"

    def _muted_text_color(self):
        if getattr(self, "current_theme", "dark") == "light":
            return "#555555"
        return "#CCCCCC"

    def refresh_theme_styles(self, theme_name=None):
        if theme_name is None:
            theme_name = self._read_theme_from_main_window()

        self.current_theme = "light" if str(theme_name).lower() == "light" else "dark"
        self.setStyleSheet(get_mission_qss(self.current_theme))

        try:
            self.timeline.set_theme(self.current_theme)
        except Exception:
            pass

        try:
            self.elevation_graph.set_theme(self.current_theme)
        except Exception:
            pass

        try:
            self.checklist.set_theme(self.current_theme)
        except Exception:
            pass

        try:
            self.signal_alert_label.setStyleSheet(f"color: {self._muted_text_color()};")
        except Exception:
            pass

        try:
            self._refresh_action_button_styles()
        except Exception:
            pass

        try:
            self._refresh_log_editor_style()
            QtCore.QTimer.singleShot(0, self._force_mission_log_size)
            QtCore.QTimer.singleShot(120, self._force_mission_log_size)
        except Exception:
            pass

        try:
            if hasattr(self, "_pass_window"):
                self._pass_window.refresh_theme_styles(self.current_theme)
        except Exception:
            pass

        self.update()

    def _build_status_box(self):
        status_box = QtWidgets.QGroupBox("Mission Status")
        status_layout = QtWidgets.QGridLayout(status_box)
        status_layout.setContentsMargins(8, 12, 8, 8)
        status_layout.setHorizontalSpacing(14)
        status_layout.setVerticalSpacing(4)

        self.sat_label = QtWidgets.QLabel("Satellite: --")
        self.aos_label = QtWidgets.QLabel("AOS: --")
        self.los_label = QtWidgets.QLabel("LOS: --")
        self.tca_label = QtWidgets.QLabel("TCA: --")
        self.countdown_label = QtWidgets.QLabel("Countdown: --")
        self.state_label = QtWidgets.QLabel("State: Idle")
        self.max_el_label = QtWidgets.QLabel("Max EL: --")
        self.gs_label = QtWidgets.QLabel("GS: --")
        self.quality_label = QtWidgets.QLabel("Quality: --")
        self.recording_label = QtWidgets.QLabel("Recording: Off")

        for lbl in [
            self.sat_label,
            self.aos_label,
            self.los_label,
            self.tca_label,
            self.countdown_label,
            self.state_label,
            self.max_el_label,
            self.gs_label,
            self.quality_label,
            self.recording_label,
        ]:
            lbl.setWordWrap(False)

        status_layout.addWidget(self.sat_label, 0, 0, 1, 2)
        status_layout.addWidget(self.state_label, 1, 0)
        status_layout.addWidget(self.quality_label, 1, 1)
        status_layout.addWidget(self.aos_label, 2, 0)
        status_layout.addWidget(self.los_label, 2, 1)
        status_layout.addWidget(self.tca_label, 3, 0)
        status_layout.addWidget(self.max_el_label, 3, 1)
        status_layout.addWidget(self.countdown_label, 4, 0)
        status_layout.addWidget(self.gs_label, 4, 1)
        status_layout.addWidget(self.recording_label, 5, 0, 1, 2)

        return status_box

    def _build_checklist_box(self):
        box = QtWidgets.QGroupBox("Operator Checklist")
        layout = QtWidgets.QVBoxLayout(box)
        layout.setContentsMargins(8, 12, 8, 8)

        self.checklist = OperatorChecklistWidget()
        self.checklist.set_theme(self.current_theme)
        layout.addWidget(self.checklist)
        return box

    def _build_signal_box(self):
        box = QtWidgets.QGroupBox("Signal Detection")
        layout = QtWidgets.QGridLayout(box)
        layout.setContentsMargins(8, 12, 8, 8)
        layout.setHorizontalSpacing(5)
        layout.setVerticalSpacing(4)

        self.signal_status_label = QtWidgets.QLabel("Signal: --")
        self.signal_rssi_label = QtWidgets.QLabel("RSSI: -- dBFS")
        self.signal_alert_label = QtWidgets.QLabel("Waiting for signal")
        self.signal_alert_label.setStyleSheet(f"color: {self._muted_text_color()};")

        self.signal_threshold_spin = QtWidgets.QSpinBox()
        self.signal_threshold_spin.setRange(-100, 0)
        self.signal_threshold_spin.setValue(self.signal_threshold_dbfs)
        self.signal_threshold_spin.setSuffix(" dBFS")
        self.signal_threshold_spin.setFixedHeight(21)
        self.signal_threshold_spin.valueChanged.connect(self._on_signal_threshold_changed)

        layout.addWidget(self.signal_status_label, 0, 0, 1, 2)
        layout.addWidget(self.signal_rssi_label, 1, 0, 1, 2)
        layout.addWidget(QtWidgets.QLabel("Threshold:"), 2, 0)
        layout.addWidget(self.signal_threshold_spin, 2, 1)
        layout.addWidget(self.signal_alert_label, 3, 0, 1, 2)
        return box

    def _build_rotor_safety_box(self):
        box = QtWidgets.QGroupBox("Rotor Safety")
        layout = QtWidgets.QGridLayout(box)
        layout.setContentsMargins(8, 12, 8, 8)
        layout.setHorizontalSpacing(5)
        layout.setVerticalSpacing(4)

        self.rotor_safety_chk = QtWidgets.QCheckBox("Enable limits")
        self.rotor_safety_chk.setChecked(True)

        self.min_az_spin = QtWidgets.QDoubleSpinBox()
        self.min_az_spin.setRange(0.0, 360.0)
        self.min_az_spin.setValue(0.0)
        self.min_az_spin.setSuffix("°")
        self.min_az_spin.setFixedHeight(21)

        self.max_az_spin = QtWidgets.QDoubleSpinBox()
        self.max_az_spin.setRange(0.0, 360.0)
        self.max_az_spin.setValue(360.0)
        self.max_az_spin.setSuffix("°")
        self.max_az_spin.setFixedHeight(21)

        self.min_el_spin = QtWidgets.QDoubleSpinBox()
        self.min_el_spin.setRange(0.0, 90.0)
        self.min_el_spin.setValue(0.0)
        self.min_el_spin.setSuffix("°")
        self.min_el_spin.setFixedHeight(21)

        self.max_el_spin = QtWidgets.QDoubleSpinBox()
        self.max_el_spin.setRange(0.0, 90.0)
        self.max_el_spin.setValue(90.0)
        self.max_el_spin.setSuffix("°")
        self.max_el_spin.setFixedHeight(21)

        self.emergency_stop_btn = QtWidgets.QPushButton("Emergency Stop")
        self.emergency_stop_btn.setFixedHeight(30)
        self.emergency_stop_btn.clicked.connect(self._emergency_stop_rotor)

        layout.addWidget(self.rotor_safety_chk, 0, 0, 1, 2)
        layout.addWidget(QtWidgets.QLabel("AZ:"), 1, 0)

        az_row = QtWidgets.QHBoxLayout()
        az_row.setContentsMargins(0, 0, 0, 0)
        az_row.setSpacing(4)
        az_row.addWidget(self.min_az_spin)
        az_row.addWidget(self.max_az_spin)

        az_widget = QtWidgets.QWidget()
        az_widget.setLayout(az_row)
        layout.addWidget(az_widget, 1, 1)

        layout.addWidget(QtWidgets.QLabel("EL:"), 2, 0)

        el_row = QtWidgets.QHBoxLayout()
        el_row.setContentsMargins(0, 0, 0, 0)
        el_row.setSpacing(4)
        el_row.addWidget(self.min_el_spin)
        el_row.addWidget(self.max_el_spin)

        el_widget = QtWidgets.QWidget()
        el_widget.setLayout(el_row)
        layout.addWidget(el_widget, 2, 1)
        layout.addWidget(self.emergency_stop_btn, 3, 0, 1, 2)
        return box

    def _build_elevation_graph_box(self):
        box = QtWidgets.QGroupBox("Elevation Graph")
        layout = QtWidgets.QVBoxLayout(box)
        layout.setContentsMargins(8, 12, 8, 8)

        self.elevation_graph = ElevationGraphWidget()
        self.elevation_graph.set_theme(self.current_theme)
        layout.addWidget(self.elevation_graph)
        return box

    def _mission_button_style(self, role: str = "normal") -> str:
        if role == "active":
            return """
            QPushButton {
                background-color: #ADD8E6;
                color: #111111;
                border: 1px solid #6CA6C1;
                border-radius: 7px;
                padding: 4px 8px;
                font-size: 8pt;
                font-weight: normal;
                min-height: 26px;
            }
            QPushButton:hover {
                background-color: #BFEAF7;
                border: 1px solid #5C9BB8;
            }
            QPushButton:pressed {
                background-color: #9CCFE0;
                border: 1px solid #4F8DAA;
            }
            """

        if self.current_theme == "light":
            return """
            QPushButton {
                background-color: #E6E6E6;
                color: #111111;
                border: 1px solid #BDBDBD;
                border-radius: 7px;
                padding: 4px 8px;
                font-size: 8pt;
                font-weight: normal;
                min-height: 26px;
            }
            QPushButton:hover {
                background-color: #DCDCDC;
                border: 1px solid #999999;
            }
            QPushButton:pressed {
                background-color: #CFCFCF;
            }
            """

        return """
        QPushButton {
            background-color: #3A3A3A;
            color: #FFFFFF;
            border: 1px solid #555555;
            border-radius: 7px;
            padding: 4px 8px;
            font-size: 8pt;
            font-weight: normal;
            min-height: 26px;
        }
        QPushButton:hover {
            background-color: #444444;
            border: 1px solid #777777;
        }
        QPushButton:pressed {
            background-color: #2A2A2A;
        }
        """

    def _style_action_button(self, button: QtWidgets.QPushButton, role: str = "normal"):
        button.setMinimumWidth(86)
        button.setMinimumHeight(24)
        button.setMaximumHeight(26)
        button.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        button.setProperty("mission_role", role)
        button.setStyleSheet(self._mission_button_style(role))

    def _refresh_action_button_styles(self):
        for btn in [
            getattr(self, "start_btn", None),
            getattr(self, "stop_btn", None),
            getattr(self, "refresh_btn", None),
            getattr(self, "pass_table_btn", None),
            getattr(self, "open_recording_btn", None),
            getattr(self, "clear_log_btn", None),
        ]:
            if btn is None:
                continue

            role = btn.property("mission_role") or "normal"
            btn.setStyleSheet(self._mission_button_style(role))

    def _build_button_row(self):
        button_row = QtWidgets.QHBoxLayout()
        button_row.setContentsMargins(0, 2, 0, 2)
        button_row.setSpacing(6)

        self.start_btn = QtWidgets.QPushButton("Start")
        self.start_btn.clicked.connect(self.start_mission)
        self._style_action_button(self.start_btn, "normal")

        self.stop_btn = QtWidgets.QPushButton("Stop")
        self.stop_btn.clicked.connect(self.stop_mission)
        self._style_action_button(self.stop_btn, "normal")

        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.prepare_mission_context)
        self._style_action_button(self.refresh_btn, "normal")

        self.pass_table_btn = QtWidgets.QPushButton("Pass Table")
        self.pass_table_btn.clicked.connect(self._open_pass_table)
        self._style_action_button(self.pass_table_btn, "normal")

        self.open_recording_btn = QtWidgets.QPushButton("Recording")
        self.open_recording_btn.clicked.connect(self._open_recording_folder)
        self._style_action_button(self.open_recording_btn, "normal")

        self.clear_log_btn = QtWidgets.QPushButton("Clear Log")
        self.clear_log_btn.clicked.connect(self._clear_log)
        self._style_action_button(self.clear_log_btn, "normal")

        button_row.addWidget(self.start_btn)
        button_row.addWidget(self.stop_btn)
        button_row.addWidget(self.refresh_btn)
        button_row.addWidget(self.pass_table_btn)
        button_row.addWidget(self.open_recording_btn)
        button_row.addWidget(self.clear_log_btn)

        return button_row

    def _refresh_log_editor_style(self):
        try:
            if self.current_theme == "light":
                self.mission_log_box.setStyleSheet(
                    """
                    QFrame#MissionLogBox {
                        background-color: #F7F7F7;
                        border: 1px solid #BDBDBD;
                        border-radius: 8px;
                    }

                    QLabel#MissionLogTitle {
                        color: #111111;
                        background-color: transparent;
                        font-size: 9pt;
                        font-weight: normal;
                    }

                    QPlainTextEdit#MissionLogEditor {
                        background-color: #FFFFFF;
                        color: #111111;
                        border: 1px solid #BDBDBD;
                        border-radius: 7px;
                        padding: 7px;
                        font-family: Consolas, Courier New, monospace;
                        font-size: 8pt;
                        selection-background-color: #ADD8E6;
                        selection-color: #111111;
                    }
                    """
                )
            else:
                self.mission_log_box.setStyleSheet(
                    """
                    QFrame#MissionLogBox {
                        background-color: #222222;
                        border: 1px solid #444444;
                        border-radius: 8px;
                    }

                    QLabel#MissionLogTitle {
                        color: #FFFFFF;
                        background-color: transparent;
                        font-size: 9pt;
                        font-weight: normal;
                    }

                    QPlainTextEdit#MissionLogEditor {
                        background-color: #000000;
                        color: #FFFFFF;
                        border: 1px solid #555555;
                        border-radius: 7px;
                        padding: 7px;
                        font-family: Consolas, Courier New, monospace;
                        font-size: 8pt;
                        selection-background-color: #ADD8E6;
                        selection-color: #111111;
                    }
                    """
                )
        except Exception:
            pass

    def _build_log_box(self):
        log_box = QtWidgets.QFrame()
        log_box.setObjectName("MissionLogBox")
        log_box.setMinimumHeight(330)
        log_box.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        log_layout = QtWidgets.QVBoxLayout(log_box)
        log_layout.setContentsMargins(10, 8, 10, 10)
        log_layout.setSpacing(6)

        self.mission_log_title = QtWidgets.QLabel("Mission Log")
        self.mission_log_title.setObjectName("MissionLogTitle")
        self.mission_log_title.setFixedHeight(22)
        self.mission_log_title.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter
        )
        self.mission_log_title.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setObjectName("MissionLogEditor")
        self.log.setReadOnly(True)
        self.log.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.log.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.log.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.log.setMaximumBlockCount(3000)

        # The log editor must fill the remaining Mission Log box height.
        self.log.setMinimumHeight(260)
        self.log.setMaximumHeight(16777215)
        self.log.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        log_font = QtGui.QFont("Consolas")
        log_font.setPointSize(8)
        log_font.setBold(False)
        self.log.setFont(log_font)

        log_layout.addWidget(self.mission_log_title, 0)
        log_layout.addWidget(self.log, 1)
        log_layout.setStretch(0, 0)
        log_layout.setStretch(1, 1)

        self._refresh_log_editor_style()
        QtCore.QTimer.singleShot(0, self._force_mission_log_size)
        QtCore.QTimer.singleShot(120, self._force_mission_log_size)

        return log_box

    def _layout_mission_log_box(self):
        try:
            if not hasattr(self, "mission_log_box") or not hasattr(self, "log"):
                return

            available = max(260, self.mission_log_box.height() - 46)
            self.log.setMinimumHeight(available)
            self.log.setMaximumHeight(16777215)
            self.log.updateGeometry()
            self.mission_log_box.updateGeometry()
        except Exception:
            pass

    def _force_mission_log_size(self):
        try:
            self.mission_log_box.setMinimumHeight(330)
            self.log.setMinimumHeight(max(260, self.mission_log_box.height() - 46))
            self.log.setMaximumHeight(16777215)
            self.log.updateGeometry()
            self.mission_log_box.updateGeometry()
        except Exception:
            pass

    def resizeEvent(self, event):
        super().resizeEvent(event)
        try:
            QtCore.QTimer.singleShot(0, self._force_mission_log_size)
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        try:
            QtCore.QTimer.singleShot(0, self._force_mission_log_size)
            QtCore.QTimer.singleShot(120, self._force_mission_log_size)
        except Exception:
            pass

    def _set_button_working_state(self, button, active: bool):
        try:
            button.setProperty("activeWorking", "true" if active else "false")
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()
        except Exception:
            pass

    def _on_signal_threshold_changed(self, value: int):
        self.signal_threshold_dbfs = int(value)

    def _set_state(self, text: str):
        self.state_label.setText(f"State: {text}")
        self.state_big_label.setText(text)

        if text == "Ready":
            self.timeline.set_step("PASS")
        elif text == "Calculating":
            self.timeline.set_step("TLE")
        elif text == "Waiting for AOS":
            self.timeline.set_step("WAIT")
        elif text == "Active Pass":
            self.timeline.set_step("TRACK")
        elif text == "Completed":
            self.timeline.set_step("DONE")
        elif text == "Stopped":
            self.timeline.set_step("DONE")
        elif text == "No TLE":
            self.timeline.set_step("TLE")

    def _append_log(self, text: str):
        text = str(text)

        if text == self._last_log_message:
            return

        self._last_log_message = text
        now = datetime.utcnow().strftime("%H:%M:%S UTC")
        line = f"[{now}] {text}"

        self.log.appendPlainText(line)
        self.recorder.write_log(text)

        cursor = self.log.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        self.log.setTextCursor(cursor)
        self.log.ensureCursorVisible()

    def _clear_log(self):
        self.log.clear()
        self._last_log_message = ""

    def _get_current_context(self):
        mw = self.main_window
        payload = None

        try:
            payload = mw.tle_panel._current_tle_payload()
        except Exception:
            payload = None

        if payload is None:
            return None

        tle = payload.get("tle")
        sat_name = payload.get("name") or payload.get("sat_name") or "Satellite"

        try:
            gs_lat = float(mw.tle_panel.gs_lat.value())
            gs_lon = float(mw.tle_panel.gs_lon.value())
            gs_alt = float(mw.tle_panel.gs_alt.value())
        except Exception:
            gs_lat = 0.0
            gs_lon = 0.0
            gs_alt = 0.0

        if not tle:
            return None

        return {
            "tle": tle,
            "sat_name": sat_name,
            "gs_lat": gs_lat,
            "gs_lon": gs_lon,
            "gs_alt": gs_alt,
        }

    def _context_key(self, ctx: dict):
        try:
            tle = ctx.get("tle") or []
            return (
                ctx.get("sat_name", ""),
                round(float(ctx.get("gs_lat", 0.0)), 6),
                round(float(ctx.get("gs_lon", 0.0)), 6),
                round(float(ctx.get("gs_alt", 0.0)), 2),
                tle[1] if len(tle) > 1 else "",
                tle[2] if len(tle) > 2 else "",
            )
        except Exception:
            return None

    def _get_current_rssi_dbfs(self):
        try:
            return int(self.main_window.sdr_panel.signal_meter.value())
        except Exception:
            return None

    def _update_signal_status(self):
        rssi = self._get_current_rssi_dbfs()

        if rssi is None:
            self.signal_status_label.setText("Signal: SDR unavailable")
            self.signal_rssi_label.setText("RSSI: -- dBFS")
            self.signal_alert_label.setText("No SDR meter")
            self.signal_alert_label.setStyleSheet(f"color: {self._muted_text_color()};")
            return False

        self.signal_rssi_label.setText(f"RSSI: {rssi} dBFS")

        if rssi >= self.signal_threshold_dbfs:
            self.signal_status_label.setText("Signal: Detected")
            self.signal_alert_label.setText("Signal detected")
            self.signal_alert_label.setStyleSheet(
                f"color: {self._strong_text_color()}; font-weight: bold;"
            )

            if not self.signal_detected_once:
                self.signal_detected_once = True
                self._append_log(f"Signal detected at {rssi} dBFS.")

            return True

        self.signal_status_label.setText("Signal: Weak / none")
        self.signal_alert_label.setText("Waiting for signal")
        self.signal_alert_label.setStyleSheet(f"color: {self._muted_text_color()};")
        return False

    def _update_checklist(self):
        ctx = self._get_current_context()
        rssi = self._get_current_rssi_dbfs()

        tle_ok = ctx is not None
        pass_ok = self.active_pass is not None
        sdr_ready = False
        rotor_ready = False
        doppler_ready = False

        try:
            sdr_ready = self.main_window.sdr_panel.sdr is not None
        except Exception:
            sdr_ready = False

        try:
            rotor_ready = bool(self.main_window.rotor_btn.isChecked())
        except Exception:
            rotor_ready = False

        try:
            doppler_ready = bool(self.main_window.start_doppler_btn.isChecked())
        except Exception:
            doppler_ready = False

        recording_ready = self.record_folder is not None or not self.mission_running
        signal_ok = rssi is not None and rssi >= self.signal_threshold_dbfs

        self.checklist.set_theme(self.current_theme)
        self.checklist.set_items(
            [
                ("TLE", tle_ok, "loaded" if tle_ok else "missing"),
                ("Pass", pass_ok, "ready" if pass_ok else "not ready"),
                ("SDR", sdr_ready, "started" if sdr_ready else "idle"),
                ("Doppler", doppler_ready, "enabled" if doppler_ready else "off"),
                ("Rotor", rotor_ready, "enabled" if rotor_ready else "optional"),
                ("Signal", signal_ok, "detected" if signal_ok else "waiting"),
                ("Record", recording_ready, "ready" if recording_ready else "not ready"),
            ]
        )

    def _emergency_stop_rotor(self):
        try:
            if self.main_window.rotor_btn.isChecked():
                self.main_window.rotor_btn.setChecked(False)
        except Exception:
            pass

        try:
            if hasattr(self.main_window, "_park_rotor"):
                self.main_window._park_rotor(force=True)
        except Exception:
            pass

        self._append_log("Emergency rotor stop triggered.")

    def prepare_mission_context(self):
        ctx = self._get_current_context()

        if ctx is None:
            self.active_pass = None
            self.pass_list = []
            self._set_state("No TLE")
            self.sat_label.setText("Satellite: --")
            self.aos_label.setText("AOS: --")
            self.los_label.setText("LOS: --")
            self.tca_label.setText("TCA: --")
            self.max_el_label.setText("Max EL: --")
            self.countdown_label.setText("Countdown: --")
            self.gs_label.setText("GS: --")
            self.quality_label.setText("Quality: --")
            self.recording_label.setText("Recording: Off")
            self.progress.setValue(0)
            self.elevation_graph.clear_profile()
            self._append_log("No valid TLE found. Load/select a satellite first.")
            self._update_checklist()
            return

        ctx_key = self._context_key(ctx)
        self.sat_label.setText(f"Satellite: {ctx['sat_name']}")
        self.gs_label.setText(
            f"GS: {ctx['gs_lat']:.4f}, {ctx['gs_lon']:.4f}, {ctx['gs_alt']:.1f} m"
        )

        if ctx_key == self._last_context_key and self.active_pass is not None:
            self._append_log("Mission context unchanged. Existing pass retained.")
            self._update_checklist()
            return

        if self._pass_thread is not None and self._pass_thread.isRunning():
            self._append_log("Pass calculation already running.")
            return

        self._pending_context_key = ctx_key
        self._set_state("Calculating")
        self.aos_label.setText("AOS: calculating...")
        self.los_label.setText("LOS: calculating...")
        self.tca_label.setText("TCA: calculating...")
        self.max_el_label.setText("Max EL: --")
        self.quality_label.setText("Quality: calculating...")
        self.progress.setValue(0)
        self.elevation_graph.clear_profile()
        self._append_log("Calculating next pass in background...")

        self._pass_thread = QtCore.QThread(self)
        self._pass_worker = PassComputeWorker(
            ctx_key=ctx_key,
            tle=ctx["tle"],
            gs_lat=ctx["gs_lat"],
            gs_lon=ctx["gs_lon"],
        )
        self._pass_worker.moveToThread(self._pass_thread)

        self._pass_thread.started.connect(self._pass_worker.run)
        self._pass_worker.finished.connect(self._on_pass_worker_finished)
        self._pass_worker.finished.connect(self._pass_thread.quit)
        self._pass_worker.finished.connect(self._pass_worker.deleteLater)
        self._pass_thread.finished.connect(self._pass_thread.deleteLater)
        self._pass_thread.finished.connect(self._clear_pass_thread_refs)

        self._pass_thread.start()
        self._update_checklist()

    def _clear_pass_thread_refs(self):
        self._pass_thread = None
        self._pass_worker = None

    def _on_pass_worker_finished(self, ctx_key, passes, error: str):
        if ctx_key != self._pending_context_key:
            return

        ctx = self._get_current_context()
        if ctx is None:
            return

        if error:
            self.active_pass = None
            self.pass_list = []
            self._set_state("No Pass Found")
            self.aos_label.setText("AOS: --")
            self.los_label.setText("LOS: --")
            self.tca_label.setText("TCA: --")
            self.max_el_label.setText("Max EL: --")
            self.quality_label.setText("Quality: --")
            self.elevation_graph.clear_profile()
            self._append_log(f"Pass calculation failed: {error}")
            self._update_checklist()
            return

        self.pass_list = list(passes or [])

        if not self.pass_list:
            self.active_pass = None
            self._set_state("No Pass Found")
            self.aos_label.setText("AOS: --")
            self.los_label.setText("LOS: --")
            self.tca_label.setText("TCA: --")
            self.max_el_label.setText("Max EL: --")
            self.quality_label.setText("Quality: --")
            self.countdown_label.setText("Countdown: --")
            self.progress.setValue(0)
            self.elevation_graph.clear_profile()
            self._append_log("No visible pass found in next 24 hours.")
            self._update_checklist()
            return

        self.active_pass = self.pass_list[0]
        self._last_context_key = ctx_key

        self.aos_label.setText(f"AOS: {_format_dt(self.active_pass['aos'])}")
        self.los_label.setText(f"LOS: {_format_dt(self.active_pass['los'])}")
        self.tca_label.setText(f"TCA: {_format_dt(self.active_pass['tca'])}")
        self.max_el_label.setText(f"Max EL: {self.active_pass['max_el']:.1f}°")
        self.quality_label.setText(
            f"Quality: {self.active_pass['score_label']} ({self.active_pass['score']}/100)"
        )
        self.elevation_graph.set_profile(self.active_pass.get("profile", []))
        self._set_state("Ready")
        self.timeline.set_step("PASS")
        self.progress.setValue(0)
        self._append_log(
            f"Mission prepared for {ctx['sat_name']} | "
            f"AOS {_format_short_dt(self.active_pass['aos'])} | "
            f"LOS {_format_short_dt(self.active_pass['los'])} | "
            f"Quality {self.active_pass['score_label']}"
        )
        self._update_checklist()

    def start_mission(self):
        if self.active_pass is None:
            self.prepare_mission_context()
            self._append_log("Mission will start after pass calculation is ready.")
            return

        ctx = self._get_current_context()
        if ctx is None:
            self._append_log("Mission cannot start because TLE context is missing.")
            return

        self.mission_running = True
        self._set_button_working_state(self.start_btn, True)
        self.tracking_started_by_mission = False
        self.signal_detected_once = False

        pass_info = {
            "satellite": ctx["sat_name"],
            "ground_station": {
                "lat": ctx["gs_lat"],
                "lon": ctx["gs_lon"],
                "alt_m": ctx["gs_alt"],
            },
            "aos": self.active_pass["aos"],
            "tca": self.active_pass["tca"],
            "los": self.active_pass["los"],
            "max_el": self.active_pass["max_el"],
            "duration_s": self.active_pass["duration_s"],
            "score": self.active_pass["score"],
            "score_label": self.active_pass["score_label"],
        }

        self.record_folder = self.recorder.start(ctx["sat_name"], pass_info)
        self.recording_label.setText(f"Recording: {self.record_folder.name}")

        try:
            if hasattr(self.main_window.sdr_panel, "start_auto_recording"):
                self.main_window.sdr_panel.start_auto_recording(self.record_folder)
        except Exception:
            pass

        self.timer.start()
        self._set_state("Waiting for AOS")
        self.timeline.set_step("WAIT")
        self._append_log("Mission started. Waiting for AOS.")
        self._update_checklist()

    def stop_mission(self):
        self.mission_running = False
        self._set_button_working_state(self.start_btn, False)
        self.timer.stop()

        try:
            if self.main_window.track_btn.isChecked():
                self.main_window.track_btn.setChecked(False)
        except Exception:
            pass

        try:
            if self.main_window.rotor_btn.isChecked():
                self.main_window.rotor_btn.setChecked(False)
        except Exception:
            pass

        try:
            if hasattr(self.main_window.sdr_panel, "stop_auto_recording"):
                self.main_window.sdr_panel.stop_auto_recording()
        except Exception:
            pass

        stopped_folder = self.recorder.stop()
        self._set_state("Stopped")
        self.timeline.set_step("DONE")
        self.progress.setValue(0)

        if stopped_folder:
            self.recording_label.setText(f"Saved: {stopped_folder.name}")
        else:
            self.recording_label.setText("Recording: Off")

        self._append_log("Mission stopped by operator.")
        self._update_checklist()

    def _activate_tracking(self):
        if self.tracking_started_by_mission:
            return

        self.timeline.set_step("AOS")

        try:
            if not self.main_window.start_doppler_btn.isChecked():
                self.main_window.start_doppler_btn.setChecked(True)
        except Exception:
            pass

        try:
            if not self.main_window.track_btn.isChecked():
                self.main_window.track_btn.setChecked(True)
        except Exception:
            pass

        try:
            safety_enabled = self.rotor_safety_chk.isChecked()
            if safety_enabled:
                if hasattr(self.main_window, "set_rotor_safety"):
                    self.main_window.set_rotor_safety(
                        enabled=True,
                        min_az=float(self.min_az_spin.value()),
                        max_az=float(self.max_az_spin.value()),
                        min_el=float(self.min_el_spin.value()),
                        max_el=float(self.max_el_spin.value()),
                    )

            if not self.main_window.rotor_btn.isChecked():
                self.main_window.rotor_btn.setChecked(True)
        except Exception:
            pass

        self.timeline.set_step("TRACK")
        self.tracking_started_by_mission = True
        self._append_log("AOS reached. Doppler, tracking, and rotor enabled.")
        self._update_checklist()

    def _complete_mission(self):
        self.mission_running = False
        self._set_button_working_state(self.start_btn, False)
        self.timer.stop()
        self.timeline.set_step("LOS")

        try:
            if self.main_window.track_btn.isChecked():
                self.main_window.track_btn.setChecked(False)
        except Exception:
            pass

        try:
            if self.main_window.rotor_btn.isChecked():
                self.main_window.rotor_btn.setChecked(False)
        except Exception:
            pass

        try:
            if hasattr(self.main_window.sdr_panel, "stop_auto_recording"):
                self.main_window.sdr_panel.stop_auto_recording()
        except Exception:
            pass

        stopped_folder = self.recorder.stop()
        self._set_state("Completed")
        self.timeline.set_step("DONE")
        self.progress.setValue(100)

        if stopped_folder:
            self.recording_label.setText(f"Saved: {stopped_folder.name}")
        else:
            self.recording_label.setText("Recording: Off")

        self._append_log("LOS reached. Mission completed and rotor parked.")
        self._update_checklist()

    def _mission_tick(self):
        if not self.mission_running or self.active_pass is None:
            return

        self._update_signal_status()
        self._update_checklist()

        now = datetime.utcnow()
        aos = self.active_pass["aos"]
        tca = self.active_pass["tca"]
        los = self.active_pass["los"]

        if now < aos:
            seconds_left = (aos - now).total_seconds()
            self._set_state("Waiting for AOS")
            self.timeline.set_step("WAIT")
            self.countdown_label.setText(f"Countdown: {_format_time_left(seconds_left)}")
            self.progress.setValue(0)
            return

        if aos <= now <= los:
            self._activate_tracking()
            total = max(1.0, (los - aos).total_seconds())
            elapsed = max(0.0, (now - aos).total_seconds())
            percent = int(max(0, min(100, (elapsed / total) * 100)))

            if now >= tca:
                self.timeline.set_step("TCA")
            else:
                self.timeline.set_step("TRACK")

            self._set_state("Active Pass")
            self.countdown_label.setText(
                f"To LOS: {_format_time_left((los - now).total_seconds())}"
            )
            self.progress.setValue(percent)
            return

        if now > los:
            self._complete_mission()

    def _open_pass_table(self):
        ctx = self._get_current_context()

        if ctx is None:
            self._append_log("Cannot open pass table. No valid TLE.")
            return

        win = PassPredictionWindow(
            self,
            tle=ctx["tle"],
            sat_name=ctx["sat_name"],
            gs_lat=ctx["gs_lat"],
            gs_lon=ctx["gs_lon"],
            gs_alt=ctx["gs_alt"],
        )

        win.refresh_theme_styles(self.current_theme)
        win.show()
        win.raise_()
        win.activateWindow()
        self._pass_window = win

    def _open_recording_folder(self):
        if self.record_folder is None:
            QtWidgets.QMessageBox.information(
                self,
                "Recording Folder",
                "No recording folder has been created yet.",
            )
            return

        QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(str(self.record_folder))
        )

    def show_on_preferred_screen(self, screen_index: int = 1):
        screens = QtWidgets.QApplication.screens()

        if screens:
            screen = screens[screen_index] if len(screens) > screen_index else screens[0]
            geometry = screen.availableGeometry()
            self.move(geometry.center() - self.rect().center())

        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event: QtGui.QCloseEvent):
        try:
            self.timer.stop()
        except Exception:
            pass

        if self.mission_running:
            try:
                self.stop_mission()
            except Exception:
                pass

        event.accept()