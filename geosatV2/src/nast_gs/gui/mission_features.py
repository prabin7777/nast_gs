from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import json
import re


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


def safe_filename(text: str) -> str:
    text = str(text or "Satellite").strip()
    text = re.sub(r"[^A-Za-z0-9_\\-]+", "_", text)
    text = text.strip("_")
    return text or "Satellite"


def pass_quality_score(max_el: float, duration_s: int, signal_dbfs: Optional[float] = None):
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


class MissionTimelineWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.current_step = "TLE"
        self.completed_steps = set()

        self.setMinimumHeight(56)
        self.setMaximumHeight(62)

    def set_step(self, step: str):
        step = str(step or "").upper()

        if step not in MISSION_STEPS:
            return

        self.current_step = step

        current_index = MISSION_STEPS.index(step)
        self.completed_steps = set(MISSION_STEPS[:current_index])

        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        painter.fillRect(rect, QtGui.QColor("#1E1E1E"))

        margin_x = 18
        y = 28
        radius = 8

        total = len(MISSION_STEPS)
        usable_w = max(1, rect.width() - margin_x * 2)
        gap = usable_w / max(1, total - 1)

        line_pen = QtGui.QPen(QtGui.QColor("#555555"), 2)
        painter.setPen(line_pen)
        painter.drawLine(margin_x, y, rect.width() - margin_x, y)

        for i, step in enumerate(MISSION_STEPS):
            x = int(margin_x + i * gap)

            if step == self.current_step:
                fill = QtGui.QColor("#E04B4B")
                border = QtGui.QColor("#FFFFFF")
                text = QtGui.QColor("#FFFFFF")
            elif step in self.completed_steps:
                fill = QtGui.QColor("#3C7F4E")
                border = QtGui.QColor("#A7E2B2")
                text = QtGui.QColor("#CFEBD4")
            else:
                fill = QtGui.QColor("#303030")
                border = QtGui.QColor("#777777")
                text = QtGui.QColor("#CCCCCC")

            painter.setPen(QtGui.QPen(border, 1.5))
            painter.setBrush(fill)
            painter.drawEllipse(QtCore.QPoint(x, y), radius, radius)

            painter.setPen(text)
            font = painter.font()
            font.setPointSize(7)
            font.setBold(True)
            painter.setFont(font)

            text_rect = QtCore.QRect(x - 24, y + 12, 48, 18)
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
        self.aos_label = ""
        self.tca_label = ""
        self.los_label = ""

        self.setMinimumHeight(120)

    def set_profile(self, points: List[tuple], aos_label: str = "", tca_label: str = "", los_label: str = ""):
        self.points = list(points or [])
        self.aos_label = aos_label
        self.tca_label = tca_label
        self.los_label = los_label
        self.update()

    def clear_profile(self):
        self.points = []
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        painter.fillRect(rect, QtGui.QColor("#101010"))

        left = 42
        right = 12
        top = 10
        bottom = 28

        plot = QtCore.QRect(
            left,
            top,
            max(10, rect.width() - left - right),
            max(10, rect.height() - top - bottom),
        )

        painter.setPen(QtGui.QPen(QtGui.QColor("#444444"), 1))

        for i in range(0, 4):
            y = plot.bottom() - int(plot.height() * i / 3)
            painter.drawLine(plot.left(), y, plot.right(), y)

        for i in range(0, 5):
            x = plot.left() + int(plot.width() * i / 4)
            painter.drawLine(x, plot.top(), x, plot.bottom())

        painter.setPen(QtGui.QPen(QtGui.QColor("#777777"), 1))
        painter.drawRect(plot)

        painter.setPen(QtGui.QColor("#FFFFFF"))
        font = painter.font()
        font.setPointSize(7)
        painter.setFont(font)

        painter.drawText(6, plot.top() + 8, "90°")
        painter.drawText(6, plot.center().y() + 4, "45°")
        painter.drawText(10, plot.bottom(), "0°")

        if not self.points:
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

        painter.setPen(QtGui.QPen(QtGui.QColor("#FF4D4D"), 2))
        painter.drawPath(path)

        max_index = 0
        max_value = -999.0

        for i, (_t, el) in enumerate(self.points):
            if el > max_value:
                max_value = el
                max_index = i

        max_x = plot.left() + (plot.width() * max_index / max(1, n - 1))
        max_y = plot.bottom() - (plot.height() * max(0.0, min(max_el, max_value)) / max_el)

        painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 1))
        painter.setBrush(QtGui.QColor("#FF4D4D"))
        painter.drawEllipse(QtCore.QPointF(max_x, max_y), 4, 4)

        painter.setPen(QtGui.QColor("#FFFFFF"))
        painter.drawText(
            QtCore.QRect(plot.left(), plot.bottom() + 4, plot.width(), 18),
            QtCore.Qt.AlignmentFlag.AlignCenter,
            f"AOS      TCA Max EL {max_value:.1f}°      LOS",
        )

        painter.end()


class OperatorChecklistWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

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
        self.table.verticalHeader().setDefaultSectionSize(20)
        self.table.setMinimumHeight(130)

        layout.addWidget(self.table)

    def set_items(self, items: List[tuple]):
        self.table.setRowCount(len(items))

        for row, (name, ok, message) in enumerate(items):
            name_item = QtWidgets.QTableWidgetItem(str(name))

            if ok:
                status_text = f"✓ {message}"
                color = QtGui.QColor("#A7E2B2")
            else:
                status_text = f"✕ {message}"
                color = QtGui.QColor("#FF9A9A")

            status_item = QtWidgets.QTableWidgetItem(status_text)
            status_item.setForeground(color)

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
        folder = base / f"{safe_filename(sat_name)}_{stamp}"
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