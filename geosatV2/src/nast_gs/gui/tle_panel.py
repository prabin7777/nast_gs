from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from typing import Optional, Dict, List
from datetime import datetime, timedelta
from pathlib import Path
import urllib.request
import urllib.parse
import json

from nast_gs.prop.propagator import current_state


def _is_light_theme() -> bool:
    app = QtWidgets.QApplication.instance()

    if app is None:
        return False

    return str(app.property("theme_name") or "dark").lower() == "light"


def _tle_cache_path() -> Path:
    folder = Path.home() / ".nast_gs"
    folder.mkdir(parents=True, exist_ok=True)

    return folder / "tle_cache.json"


def _extract_norad_from_line1(line1: str) -> str:
    line1 = str(line1).strip()

    if not line1.startswith("1 "):
        return ""

    try:
        return line1[2:7].strip()
    except Exception:
        return ""


def _clean_name(name: str) -> str:
    name = str(name or "").strip()

    if name:
        return name

    return "Satellite"


def _make_tle_text(name: str, line1: str, line2: str) -> str:
    return f"{_clean_name(name)}\n{line1.strip()}\n{line2.strip()}"


def _format_pass_time(dt: datetime) -> str:
    return dt.strftime("%H:%M:%S")


def parse_tle_blocks(text: str) -> List[Dict[str, str]]:
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    satellites = []
    i = 0

    while i < len(lines):
        if (
            i + 2 < len(lines)
            and lines[i + 1].startswith("1 ")
            and lines[i + 2].startswith("2 ")
        ):
            name = _clean_name(lines[i])
            line1 = lines[i + 1]
            line2 = lines[i + 2]
            norad_id = _extract_norad_from_line1(line1)

            satellites.append(
                {
                    "name": name,
                    "norad_id": norad_id,
                    "line1": line1,
                    "line2": line2,
                    "source": "file",
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                }
            )

            i += 3
            continue

        if (
            i + 1 < len(lines)
            and lines[i].startswith("1 ")
            and lines[i + 1].startswith("2 ")
        ):
            line1 = lines[i]
            line2 = lines[i + 1]
            norad_id = _extract_norad_from_line1(line1)
            name = f"OBJECT {norad_id}" if norad_id else "Satellite"

            satellites.append(
                {
                    "name": name,
                    "norad_id": norad_id,
                    "line1": line1,
                    "line2": line2,
                    "source": "file",
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                }
            )

            i += 2
            continue

        i += 1

    return satellites


class InfoIconLabel(QtWidgets.QLabel):
    def __init__(self, parent_box: QtWidgets.QGroupBox, info_text: str):
        super().__init__("i", parent_box)

        self.parent_box = parent_box
        self.info_text = str(info_text or "").strip()

        self.setObjectName("InfoIconLabel")
        self.setFixedSize(12, 12)
        self.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.setCursor(QtCore.Qt.CursorShape.WhatsThisCursor)
        self.setToolTip(self.info_text)

        self.parent_box.installEventFilter(self)
        self._reposition()
        self.raise_()
        self.show()

    def eventFilter(self, obj, event):
        if obj is self.parent_box:
            if event.type() in (
                QtCore.QEvent.Type.Resize,
                QtCore.QEvent.Type.Show,
                QtCore.QEvent.Type.LayoutRequest,
            ):
                self._reposition()

        return False

    def _reposition(self):
        margin = 7
        x = max(0, self.parent_box.width() - self.width() - margin)

        placement = str(self.parent_box.property("info_icon_placement") or "bottom_right")

        if placement == "tle_status_row":
            # Align with the Loaded Sat / Previewing status line.
            y = max(0, self.parent_box.height() - self.height() - 22)
        elif placement == "propagate_row":
            # Align with the Propagate button line.
            y = max(0, self.parent_box.height() - self.height() - 44)
        else:
            y = max(0, self.parent_box.height() - self.height() - margin)

        self.move(x, y)
        self.raise_()



def make_inline_info_icon(info_text: str):
    icon = QtWidgets.QLabel("i")
    icon.setObjectName("InlineInfoIconLabel")
    icon.setFixedSize(14, 14)
    icon.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
    icon.setCursor(QtCore.Qt.CursorShape.WhatsThisCursor)
    icon.setToolTip(str(info_text or "").strip())
    icon.setSizePolicy(
        QtWidgets.QSizePolicy.Policy.Fixed,
        QtWidgets.QSizePolicy.Policy.Fixed,
    )
    return icon

def add_info_icon(box: QtWidgets.QGroupBox, info_text: str):
    if box.property("_info_icon_added"):
        return None

    icon = InfoIconLabel(box, info_text)
    box._info_icon_label = icon
    box.setProperty("_info_icon_added", True)

    return icon

TLE_ACTIVE_BUTTON_QSS = """
QPushButton {
    background-color: #ADD8E6;
    color: #111111;
    border: 1px solid #6CA6C1;
    border-radius: 6px;
    font-weight: normal;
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


TLE_SOFT_ROUNDED_QSS = """

QLabel#InlineInfoIconLabel {
    background-color: transparent;
    color: #DDDDDD;
    border: 1px solid #777777;
    border-radius: 7px;
    font-size: 8pt;
    font-weight: bold;
}

QLabel#InlineInfoIconLabel:hover {
    background-color: #ADD8E6;
    color: #111111;
    border: 1px solid #6CA6C1;
}


QLabel#PassPreviewStatusLabel {
    border: 1px solid #4A4A4A;
    border-radius: 5px;
    padding-left: 6px;
    padding-right: 6px;
    background-color: transparent;
    min-height: 18px;
    max-height: 20px;
}

QGroupBox {
    border-radius: 7px;
}

QPushButton {
    border-radius: 6px;
    font-weight: normal;
}

QLineEdit,
QTextEdit,
QPlainTextEdit,
QComboBox,
QSpinBox,
QDoubleSpinBox,
QTableWidget,
QTableView {
    border-radius: 5px;
}
"""


def set_button_active_working(button: Optional[QtWidgets.QPushButton], active: bool):
    if button is None:
        return

    try:
        button.setProperty("activeWorking", "true" if active else "false")

        if active:
            button.setStyleSheet(TLE_ACTIVE_BUTTON_QSS)
        else:
            button.setStyleSheet("")

        button.style().unpolish(button)
        button.style().polish(button)
        button.update()

    except Exception:
        pass


class TLEFetchWorker(QtCore.QObject):
    finished = QtCore.pyqtSignal(bool, str, dict)

    def __init__(self, norad_id: str):
        super().__init__()

        self.norad_id = str(norad_id).strip()

    def run(self):
        try:
            if not self.norad_id:
                raise RuntimeError("NORAD ID is empty.")

            if not self.norad_id.isdigit():
                raise RuntimeError("NORAD ID must contain numbers only.")

            query = urllib.parse.urlencode(
                {
                    "CATNR": self.norad_id,
                    "FORMAT": "TLE",
                }
            )

            url = f"https://celestrak.org/NORAD/elements/gp.php?{query}"

            request = urllib.request.Request(
                url,
                headers={"User-Agent": "NAST-Ground-Station/1.0"},
            )

            with urllib.request.urlopen(request, timeout=15) as response:
                text = response.read().decode("utf-8", errors="replace")

            parsed = parse_tle_blocks(text)

            if not parsed:
                raise RuntimeError("No TLE returned for this NORAD ID.")

            item = parsed[0]
            item["source"] = "celestrak"
            item["updated_at"] = datetime.now().isoformat(timespec="seconds")

            self.finished.emit(True, "TLE updated successfully.", item)

        except Exception as e:
            self.finished.emit(False, str(e), {})


class SimpleTickCheckBox(QtWidgets.QCheckBox):
    def __init__(self, text: str = "", parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(text, parent)

        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(16)
        self.setMaximumHeight(18)

    def paintEvent(self, event):
        light = _is_light_theme()

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        box_size = 10
        box_x = 1
        box_y = int((self.height() - box_size) / 2)
        box_rect = QtCore.QRect(box_x, box_y, box_size, box_size)

        if light:
            border_color = QtGui.QColor("#888888")
            fill_color = QtGui.QColor("#FFFFFF")
            text_color = QtGui.QColor("#111111")
            tick_color = QtGui.QColor("#111111")
        else:
            border_color = QtGui.QColor("#666666")
            fill_color = QtGui.QColor("#111111")
            text_color = QtGui.QColor("#FFFFFF")
            tick_color = QtGui.QColor("#FFFFFF")

        painter.setPen(QtGui.QPen(border_color, 1))
        painter.setBrush(fill_color)
        painter.drawRect(box_rect)

        if self.isChecked():
            painter.setPen(
                QtGui.QPen(
                    tick_color,
                    1.6,
                    QtCore.Qt.PenStyle.SolidLine,
                    QtCore.Qt.PenCapStyle.SquareCap,
                    QtCore.Qt.PenJoinStyle.MiterJoin,
                )
            )

            path = QtGui.QPainterPath()
            path.moveTo(box_x + 2.0, box_y + 5.5)
            path.lineTo(box_x + 4.3, box_y + 8.0)
            path.lineTo(box_x + 8.5, box_y + 2.0)
            painter.drawPath(path)

        painter.setPen(text_color)

        text_x = box_x + box_size + 5
        fm = painter.fontMetrics()
        text_y = int((self.height() + fm.ascent() - fm.descent()) / 2)
        painter.drawText(text_x, text_y, self.text())
        painter.end()


class ResizablePlainTextEdit(QtWidgets.QPlainTextEdit):
    """
    Fixed TLE preview editor.

    This editor is intentionally not draggable. The height is locked and is
    re-applied after theme/style changes so light mode cannot collapse it.
    """

    FIXED_TLE_PREVIEW_HEIGHT = 92

    def __init__(
        self,
        parent: Optional[QtWidgets.QWidget] = None,
        default_height: int = 92,
        minimum_height: int = 92,
        maximum_height: int = 92,
    ):
        super().__init__(parent)

        self._fixed_tle_height = int(default_height or self.FIXED_TLE_PREVIEW_HEIGHT)

        self.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTabStopDistance(24)
        self.setToolTip("TLE preview: satellite name, line 1 and line 2.")

        font = QtGui.QFont("Consolas")
        font.setPointSize(7)
        font.setBold(False)
        self.setFont(font)

        self.force_default_height()

    def sizeHint(self):
        hint = super().sizeHint()
        hint.setHeight(self._fixed_tle_height)
        return hint

    def minimumSizeHint(self):
        hint = super().minimumSizeHint()
        hint.setHeight(self._fixed_tle_height)
        return hint

    def force_default_height(self):
        self.setMinimumHeight(self._fixed_tle_height)
        self.setMaximumHeight(self._fixed_tle_height)
        self.setFixedHeight(self._fixed_tle_height)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        self.updateGeometry()
        self.viewport().update()

    def event(self, event):
        result = super().event(event)

        if event.type() in (
            QtCore.QEvent.Type.StyleChange,
            QtCore.QEvent.Type.PaletteChange,
            QtCore.QEvent.Type.FontChange,
            QtCore.QEvent.Type.ApplicationFontChange,
            QtCore.QEvent.Type.LayoutRequest,
        ):
            QtCore.QTimer.singleShot(0, self.force_default_height)
            QtCore.QTimer.singleShot(80, self.force_default_height)

        return result

    def showEvent(self, event):
        super().showEvent(event)
        QtCore.QTimer.singleShot(0, self.force_default_height)
        QtCore.QTimer.singleShot(120, self.force_default_height)


class PassPreviewPanel(QtWidgets.QWidget):
    def __init__(self, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)

        self._tle: Optional[List[str]] = None
        self._gs_lat = 0.0
        self._gs_lon = 0.0
        self._gs_alt = 0.0

        self._build_ui()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 10, 8)
        layout.setSpacing(5)

        self.status_label = QtWidgets.QLabel("No pass preview")
        self.status_label.setObjectName("PassPreviewStatusLabel")
        self.status_label.setMinimumHeight(20)
        self.status_label.setMaximumHeight(22)
        self.status_label.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter
        )

        top_row = QtWidgets.QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        label = QtWidgets.QLabel("Pass:")
        label.setFixedWidth(44)

        self.hours_spin = QtWidgets.QSpinBox()
        self.hours_spin.setRange(1, 168)
        self.hours_spin.setValue(40)
        self.hours_spin.setSuffix(" h")
        self.hours_spin.setFixedHeight(22)
        self.hours_spin.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        self.compute_btn = QtWidgets.QPushButton("Compute")
        self.compute_btn.setFixedHeight(24)
        self.compute_btn.setFixedWidth(82)
        self.compute_btn.clicked.connect(self.compute_preview)

        top_row.addWidget(label, 0)
        top_row.addWidget(self.hours_spin, 1)
        top_row.addWidget(self.compute_btn, 0)

        self.table = QtWidgets.QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["AOS", "LOS", "TCA", "EL", "Dur"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setDefaultSectionSize(22)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        for col in range(5):
            self.table.horizontalHeader().setSectionResizeMode(
                col,
                QtWidgets.QHeaderView.ResizeMode.Stretch,
            )

        self.table.setMinimumHeight(128)
        self.table.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        # Status is intentionally placed above controls/table.
        # It is not at the bottom anymore, so it cannot overlap the lower border/scrollbar.
        layout.addWidget(self.status_label, 0)
        layout.addLayout(top_row, 0)
        layout.addWidget(self.table, 1)


    def set_context(
        self,
        tle: List[str],
        start: datetime,
        gs_lat: float,
        gs_lon: float,
        gs_alt: float = 0.0,
    ):
        self._tle = tle
        self._gs_lat = float(gs_lat)
        self._gs_lon = float(gs_lon)
        self._gs_alt = float(gs_alt)

        self.compute_preview()

    def _find_passes(self, hours: int, step_s: int = 120, max_passes: int = 10):
        if not self._tle:
            return []

        now = datetime.utcnow()
        end_time = now + timedelta(hours=hours)

        passes = []
        inside_pass = False

        pass_start = None
        pass_end = None
        max_el = -999.0
        tca_time = None

        t = now

        while t <= end_time:
            try:
                st = current_state(self._tle, t, self._gs_lat, self._gs_lon)
                el = float(st.get("eldeg", -999.0))
            except Exception:
                el = -999.0

            if el > 0.0 and not inside_pass:
                inside_pass = True
                pass_start = t
                pass_end = t
                max_el = el
                tca_time = t

            elif el > 0.0 and inside_pass:
                pass_end = t

                if el > max_el:
                    max_el = el
                    tca_time = t

            elif el <= 0.0 and inside_pass:
                inside_pass = False

                if pass_start is not None and pass_end is not None and tca_time is not None:
                    duration_s = int((pass_end - pass_start).total_seconds())

                    if duration_s > 0:
                        passes.append(
                            {
                                "aos": pass_start,
                                "los": pass_end,
                                "tca": tca_time,
                                "max_el": max_el,
                                "duration_s": duration_s,
                            }
                        )

                        if len(passes) >= max_passes:
                            break

                pass_start = None
                pass_end = None
                max_el = -999.0
                tca_time = None

            t += timedelta(seconds=step_s)

        return passes

    def compute_preview(self):
        self.table.setRowCount(0)

        if not self._tle:
            self.status_label.setText("No pass preview")
            return

        try:
            hours = int(self.hours_spin.value())
            passes = self._find_passes(hours=hours, step_s=120, max_passes=10)

            if not passes:
                self.status_label.setText(f"No visible pass found in next {hours} h")
                return

            self.table.setRowCount(len(passes))

            for row, pass_item in enumerate(passes):
                duration_min = pass_item["duration_s"] / 60.0

                values = [
                    _format_pass_time(pass_item["aos"]),
                    _format_pass_time(pass_item["los"]),
                    _format_pass_time(pass_item["tca"]),
                    f"{pass_item['max_el']:.1f}°",
                    f"{duration_min:.1f} m",
                ]

                for col, value in enumerate(values):
                    item = QtWidgets.QTableWidgetItem(str(value))
                    item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, col, item)

            self.status_label.setText(f"Showing {len(passes)} pass preview(s)")

        except Exception as e:
            self.status_label.setText(f"Pass preview failed: {e}")


class TLEPanel(QtWidgets.QWidget):
    propagate_requested = QtCore.pyqtSignal(dict)
    next_pass_requested = QtCore.pyqtSignal()

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)

        en_loc = QtCore.QLocale(
            QtCore.QLocale.Language.English,
            QtCore.QLocale.Country.UnitedStates,
        )
        self.setLocale(en_loc)

        self._satellites: Dict[str, Dict[str, str]] = {}
        self._fetch_thread = None
        self._fetch_worker = None
        self._active_fetch_source_button = None

        self.setMinimumWidth(360)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        self._build_ui()
        self._load_cache()
        self._populate_satellite_list()

    def _label(self, text: str) -> QtWidgets.QLabel:
        label = QtWidgets.QLabel(text)
        label.setFixedWidth(54)
        label.setMinimumHeight(18)
        label.setMaximumHeight(20)
        label.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter
        )

        return label

    def _compact_field(self, widget):
        widget.setMinimumHeight(18)
        widget.setMaximumHeight(20)
        widget.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        return widget

    def _build_ui(self):
        root_layout = QtWidgets.QVBoxLayout(self)
        root_layout.setContentsMargins(6, 6, 12, 10)
        root_layout.setSpacing(6)

        tle_box = QtWidgets.QGroupBox("TLE Data")
        self.tle_box = tle_box
        tle_box.setProperty(
            "info_text",
            "Load/select satellite TLE and preview it on the map."
        )
        # Fixed TLE section height: large enough for 3-line TLE preview by default.
        tle_box.setFixedHeight(326)
        tle_box.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        tle_layout = QtWidgets.QVBoxLayout(tle_box)
        tle_layout.setContentsMargins(8, 10, 8, 12)
        tle_layout.setSpacing(3)

        sat_row = QtWidgets.QGridLayout()
        sat_row.setContentsMargins(0, 0, 0, 0)
        sat_row.setHorizontalSpacing(4)
        sat_row.setVerticalSpacing(2)
        sat_row.setColumnStretch(0, 0)
        sat_row.setColumnStretch(1, 1)

        self.satellite_combo = QtWidgets.QComboBox()
        self._compact_field(self.satellite_combo)
        self._setup_satellite_combo_view()
        self.satellite_combo.currentIndexChanged.connect(self._on_satellite_selected)

        sat_row.addWidget(self._label("Satellite:"), 0, 0)
        sat_row.addWidget(self.satellite_combo, 0, 1)

        tle_layout.addLayout(sat_row)

        self.selected_sat_label = QtWidgets.QLabel("Selected: --")
        self.selected_sat_label.setObjectName("SelectedSatelliteLabel")
        self.selected_sat_label.setWordWrap(False)
        self.selected_sat_label.setMinimumHeight(18)
        self.selected_sat_label.setMaximumHeight(20)
        self.selected_sat_label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        tle_layout.addWidget(self.selected_sat_label)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(4)

        self.load_button = QtWidgets.QPushButton("Load TLE")
        self.load_button.setFixedHeight(22)
        self.load_button.clicked.connect(self._on_load_file)

        self.update_selected_btn = QtWidgets.QPushButton("Update")
        self.update_selected_btn.setFixedHeight(22)
        self.update_selected_btn.clicked.connect(self._on_update_selected)

        btn_row.addWidget(self.load_button)
        btn_row.addWidget(self.update_selected_btn)

        tle_layout.addLayout(btn_row)

        norad_row = QtWidgets.QGridLayout()
        norad_row.setContentsMargins(0, 0, 0, 0)
        norad_row.setHorizontalSpacing(4)
        norad_row.setVerticalSpacing(2)
        norad_row.setColumnStretch(0, 0)
        norad_row.setColumnStretch(1, 1)

        self.norad_id = QtWidgets.QLineEdit()
        self.norad_id.setPlaceholderText("33591")
        self._compact_field(self.norad_id)

        self.fetch_norad_btn = QtWidgets.QPushButton("Fetch")
        self.fetch_norad_btn.setFixedHeight(22)
        self.fetch_norad_btn.setFixedWidth(60)
        self.fetch_norad_btn.clicked.connect(self._on_fetch_norad)

        norad_row.addWidget(self._label("NORAD:"), 0, 0)
        norad_row.addWidget(self.norad_id, 0, 1)
        norad_row.addWidget(self.fetch_norad_btn, 0, 2)

        tle_layout.addLayout(norad_row)

        self.auto_preview_chk = SimpleTickCheckBox("Auto-preview selected satellite on map")
        self.auto_preview_chk.setChecked(False)
        tle_layout.addWidget(self.auto_preview_chk)

        tle_caption = QtWidgets.QLabel("TLE:")
        tle_caption.setMaximumHeight(14)
        tle_layout.addWidget(tle_caption)

        self.tle_text = ResizablePlainTextEdit(
            default_height=92,
            minimum_height=92,
            maximum_height=92,
        )
        self.tle_text.setPlaceholderText("Satellite name\nLine 1\nLine 2")
        tle_layout.addWidget(self.tle_text)

        status_row = QtWidgets.QHBoxLayout()
        status_row.setSpacing(4)

        self.loaded_count_label = QtWidgets.QLabel("Loaded Sat: 0")
        self.loaded_count_label.setMinimumHeight(16)
        self.loaded_count_label.setMaximumHeight(18)

        self.tle_status_label = QtWidgets.QLabel("Ready")
        self.tle_status_label.setWordWrap(False)
        self.tle_status_label.setMinimumHeight(16)
        self.tle_status_label.setMaximumHeight(18)
        self.tle_status_label.setToolTip("TLE operation status")

        status_row.addWidget(self.loaded_count_label, 0)
        status_row.addWidget(self.tle_status_label, 1)

        tle_layout.addLayout(status_row)

        root_layout.addWidget(tle_box, 0)
        add_info_icon(tle_box, tle_box.property("info_text"))

        prop_box = QtWidgets.QGroupBox("Propagation Parameters")
        prop_box.setProperty(
            "info_text",
            "Set downlink frequency, ground station, duration and step size."
        )
        # Keep propagation compact so the pass table and bottom button remain visible.
        prop_box.setFixedHeight(214)
        prop_box.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        prop_grid = QtWidgets.QGridLayout(prop_box)
        prop_grid.setContentsMargins(8, 14, 10, 24)
        prop_grid.setHorizontalSpacing(6)
        prop_grid.setVerticalSpacing(4)
        prop_grid.setColumnStretch(0, 0)
        prop_grid.setColumnStretch(1, 1)
        prop_grid.setColumnStretch(2, 0)

        self.downlink_freq = QtWidgets.QDoubleSpinBox()
        self.downlink_freq.setRange(100e3, 6e9)
        self.downlink_freq.setDecimals(0)
        self.downlink_freq.setValue(145_800_000.0)
        self.downlink_freq.setSuffix(" Hz")

        self.gs_lat = QtWidgets.QDoubleSpinBox()
        self.gs_lat.setRange(-90.0, 90.0)
        self.gs_lat.setDecimals(6)
        self.gs_lat.setValue(25.0)

        self.gs_lon = QtWidgets.QDoubleSpinBox()
        self.gs_lon.setRange(-180.0, 180.0)
        self.gs_lon.setDecimals(6)
        self.gs_lon.setValue(-80.0)

        self.gs_alt = QtWidgets.QDoubleSpinBox()
        self.gs_alt.setRange(-500.0, 10000.0)
        self.gs_alt.setDecimals(1)
        self.gs_alt.setValue(5.0)
        self.gs_alt.setSuffix(" m")

        self.minutes = QtWidgets.QSpinBox()
        self.minutes.setRange(1, 1440)
        self.minutes.setValue(90)

        self.step_s = QtWidgets.QSpinBox()
        self.step_s.setRange(1, 3600)
        self.step_s.setValue(60)

        fields = [
            ("Downlink:", self.downlink_freq),
            ("GS Lat:", self.gs_lat),
            ("GS Lon:", self.gs_lon),
            ("GS Alt:", self.gs_alt),
            ("Minutes:", self.minutes),
            ("Step:", self.step_s),
        ]

        for row, (label_text, widget) in enumerate(fields):
            self._compact_field(widget)
            prop_grid.addWidget(self._label(label_text), row, 0)
            prop_grid.addWidget(widget, row, 1, 1, 2)

        self.propagate_btn = QtWidgets.QPushButton("Propagate")
        self.propagate_btn.setFixedHeight(26)
        self.propagate_btn.setFixedWidth(320)
        self.propagate_btn.clicked.connect(self._on_propagate)

        prop_row = len(fields)

        prop_grid.addWidget(
            self.propagate_btn,
            prop_row,
            0,
            1,
            3,
            QtCore.Qt.AlignmentFlag.AlignHCenter,
        )

        root_layout.addWidget(prop_box, 0)
        prop_box.setProperty("info_icon_placement", "bottom_right")
        add_info_icon(
            prop_box,
            "Propagation parameters. Set downlink frequency, ground station location, propagation window, and time step.",
        )


        self.pass_panel = PassPreviewPanel()
        self.pass_panel.setMinimumHeight(205)
        self.pass_panel.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )
        root_layout.addWidget(self.pass_panel, 1)

        self.next_pass_btn = QtWidgets.QPushButton("Next Pass Prediction")
        self.next_pass_btn.setFixedHeight(28)
        self.next_pass_btn.clicked.connect(self._on_next_pass_clicked)

        next_pass_row = QtWidgets.QHBoxLayout()
        next_pass_row.setContentsMargins(6, 4, 10, 8)
        next_pass_row.setSpacing(0)
        next_pass_row.addWidget(self.next_pass_btn, 1)

        root_layout.addLayout(next_pass_row, 0)

        root_layout.setStretch(0, 0)
        root_layout.setStretch(1, 0)
        root_layout.setStretch(2, 1)
        root_layout.setStretch(3, 0)

        self.setStyleSheet(TLE_SOFT_ROUNDED_QSS)
        self._force_tle_preview_default_size()

        # Re-apply after Qt finishes the first layout pass.
        # This prevents the startup/default preview from collapsing to one line.
        QtCore.QTimer.singleShot(0, self._force_tle_preview_default_size)
        QtCore.QTimer.singleShot(120, self._force_tle_preview_default_size)
        QtCore.QTimer.singleShot(300, self._force_tle_preview_default_size)

    def _force_tle_preview_default_size(self):
        try:
            self.tle_text.force_default_height()
            self.tle_text.updateGeometry()

            # Keep the parent TLE Data group stable after light/dark theme changes.
            try:
                self.tle_box.setFixedHeight(326)
            except Exception:
                pass

            self.updateGeometry()
        except Exception:
            pass

    def changeEvent(self, event):
        super().changeEvent(event)

        if event.type() in (
            QtCore.QEvent.Type.StyleChange,
            QtCore.QEvent.Type.PaletteChange,
            QtCore.QEvent.Type.FontChange,
            QtCore.QEvent.Type.ApplicationFontChange,
        ):
            QtCore.QTimer.singleShot(0, self._force_tle_preview_default_size)
            QtCore.QTimer.singleShot(120, self._force_tle_preview_default_size)

    def _on_next_pass_clicked(self):
        set_button_active_working(self.next_pass_btn, True)
        QtCore.QTimer.singleShot(350, lambda: set_button_active_working(self.next_pass_btn, False))
        self.next_pass_requested.emit()

    def _setup_satellite_combo_view(self):
        self.satellite_combo.setMinimumContentsLength(18)
        self.satellite_combo.setMaxVisibleItems(7)
        self.satellite_combo.setSizeAdjustPolicy(
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )

        popup_view = QtWidgets.QListView(self.satellite_combo)
        popup_view.setMinimumWidth(320)
        popup_view.setMaximumWidth(460)
        popup_view.setSpacing(0)
        popup_view.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        popup_view.setTextElideMode(QtCore.Qt.TextElideMode.ElideRight)

        self.satellite_combo.setView(popup_view)

    def _satellite_key(self, item: Dict[str, str]) -> str:
        norad = str(item.get("norad_id", "")).strip()
        name = str(item.get("name", "")).strip()

        if norad:
            return norad

        return name.upper()

    def _satellite_display_label(self, item: Dict[str, str]) -> str:
        name = str(item.get("name", "Satellite")).strip()
        norad = str(item.get("norad_id", "")).strip()

        if norad:
            return f"{name} | NORAD: {norad}"

        return name

    def _load_cache(self):
        path = _tle_cache_path()

        if not path.exists():
            return

        try:
            data = json.loads(path.read_text(encoding="utf-8"))

            for item in data.get("satellites", []):
                if item.get("line1", "").startswith("1 ") and item.get("line2", "").startswith("2 "):
                    key = self._satellite_key(item)
                    self._satellites[key] = item

        except Exception:
            self._satellites = {}

    def _save_cache(self):
        try:
            data = {
                "saved_at": datetime.now().isoformat(timespec="seconds"),
                "satellites": list(self._satellites.values()),
            }

            _tle_cache_path().write_text(
                json.dumps(data, indent=2),
                encoding="utf-8",
            )

        except Exception:
            pass

    def _populate_satellite_list(self, select_key: Optional[str] = None):
        self.satellite_combo.blockSignals(True)
        self.satellite_combo.clear()

        items = sorted(
            self._satellites.values(),
            key=lambda item: str(item.get("name", "")).upper(),
        )

        for item in items:
            label = self._satellite_display_label(item)
            key = self._satellite_key(item)

            self.satellite_combo.addItem(label, key)

            index = self.satellite_combo.count() - 1
            self.satellite_combo.setItemData(
                index,
                label,
                QtCore.Qt.ItemDataRole.ToolTipRole,
            )

        self.satellite_combo.blockSignals(False)

        self.loaded_count_label.setText(f"Loaded Sat: {len(items)}")

        if not items:
            self.tle_text.clear()
            self.norad_id.clear()
            self.selected_sat_label.setText("Selected: --")
            self.tle_status_label.setText("Ready")
            return

        if select_key:
            index = self.satellite_combo.findData(select_key)

            if index >= 0:
                self.satellite_combo.setCurrentIndex(index)

        if self.satellite_combo.currentIndex() < 0:
            self.satellite_combo.setCurrentIndex(0)

        self._apply_selected_satellite(auto_preview=False)

    def _current_satellite_item(self) -> Optional[Dict[str, str]]:
        key = self.satellite_combo.currentData()

        if key and key in self._satellites:
            return self._satellites[key]

        parsed = parse_tle_blocks(self.tle_text.toPlainText())

        if parsed:
            return parsed[0]

        return None

    def _apply_selected_satellite(self, auto_preview: bool = True):
        item = self._current_satellite_item()

        if not item:
            return

        name = item.get("name", "Satellite")
        norad = item.get("norad_id", "")
        line1 = item.get("line1", "")
        line2 = item.get("line2", "")

        self.norad_id.setText(norad)
        self.tle_text.setPlainText(_make_tle_text(name, line1, line2))
        self._force_tle_preview_default_size()

        full_selected_text = f"Selected: {name}"

        if norad:
            full_selected_text += f" | NORAD: {norad}"

        self.selected_sat_label.setText(full_selected_text)
        self.selected_sat_label.setToolTip(full_selected_text)

        short_status = f"Selected: {name}"

        if norad:
            short_status += f" | {norad}"

        self.tle_status_label.setText(short_status)
        self.tle_status_label.setToolTip(full_selected_text)

        if auto_preview and self.auto_preview_chk.isChecked():
            self._on_propagate()

    def _on_satellite_selected(self, _index=None):
        self._apply_selected_satellite(auto_preview=True)

    def _on_load_file(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Open TLE file",
            str(Path.cwd()),
            "TLE Files (*.tle *.txt);;All Files (*)",
        )

        if not fn:
            return

        try:
            text = Path(fn).read_text(encoding="utf-8", errors="replace")
            parsed = parse_tle_blocks(text)

            if not parsed:
                QtWidgets.QMessageBox.warning(
                    self,
                    "Invalid TLE File",
                    "No valid TLE blocks were found in this file.",
                )
                return

            first_key = None

            for item in parsed:
                item["source"] = str(fn)
                item["updated_at"] = datetime.now().isoformat(timespec="seconds")

                key = self._satellite_key(item)

                if first_key is None:
                    first_key = key

                self._satellites[key] = item

            self._save_cache()
            self._populate_satellite_list(select_key=first_key)

            self.tle_status_label.setText(f"Loaded {len(parsed)} satellites")

            if self.auto_preview_chk.isChecked():
                self._on_propagate()

        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Load TLE Error",
                str(e),
            )

    def _on_fetch_norad(self):
        self._active_fetch_source_button = self.fetch_norad_btn
        norad = self.norad_id.text().strip()
        self._start_fetch_by_norad(norad)

    def _on_update_selected(self):
        self._active_fetch_source_button = self.update_selected_btn
        item = self._current_satellite_item()

        if item and item.get("norad_id"):
            norad = item.get("norad_id")
        else:
            norad = self.norad_id.text().strip()

        self._start_fetch_by_norad(norad)

    def _start_fetch_by_norad(self, norad: str):
        norad = str(norad or "").strip()

        if not norad:
            QtWidgets.QMessageBox.information(
                self,
                "NORAD ID Missing",
                "Please enter or select a NORAD ID first.",
            )
            return

        self.tle_status_label.setText(f"Fetching {norad}...")

        self.fetch_norad_btn.setEnabled(False)
        self.update_selected_btn.setEnabled(False)
        set_button_active_working(self._active_fetch_source_button, True)

        self._fetch_thread = QtCore.QThread(self)
        self._fetch_worker = TLEFetchWorker(norad)
        self._fetch_worker.moveToThread(self._fetch_thread)

        self._fetch_thread.started.connect(self._fetch_worker.run)
        self._fetch_worker.finished.connect(self._on_fetch_finished)
        self._fetch_worker.finished.connect(self._fetch_thread.quit)
        self._fetch_worker.finished.connect(self._fetch_worker.deleteLater)
        self._fetch_thread.finished.connect(self._fetch_thread.deleteLater)

        self._fetch_thread.start()

    def _on_fetch_finished(self, ok: bool, message: str, item: dict):
        self.fetch_norad_btn.setEnabled(True)
        self.update_selected_btn.setEnabled(True)
        set_button_active_working(self.fetch_norad_btn, False)
        set_button_active_working(self.update_selected_btn, False)
        self._active_fetch_source_button = None

        if not ok:
            self.tle_status_label.setText("NORAD update failed")
            QtWidgets.QMessageBox.warning(
                self,
                "NORAD Update Failed",
                message,
            )
            return

        key = self._satellite_key(item)
        self._satellites[key] = item

        self._save_cache()
        self._populate_satellite_list(select_key=key)

        self.tle_status_label.setText(f"Updated: {item.get('norad_id', '--')}")

        if self.auto_preview_chk.isChecked():
            self._on_propagate()

    def _current_tle_payload(self) -> Optional[dict]:
        typed_tle = parse_tle_blocks(self.tle_text.toPlainText())

        if typed_tle:
            item = typed_tle[0]
        else:
            item = self._current_satellite_item()

        if not item:
            return None

        name = item.get("name", "Satellite")
        norad = item.get("norad_id", "")
        line1 = item.get("line1", "")
        line2 = item.get("line2", "")

        if not line1.startswith("1 ") or not line2.startswith("2 "):
            return None

        return {
            "name": name,
            "norad_id": norad,
            "tle": [name.strip(), line1.strip(), line2.strip()],
        }

    def _on_propagate(self):
        set_button_active_working(self.propagate_btn, True)
        QtCore.QTimer.singleShot(350, lambda: set_button_active_working(self.propagate_btn, False))
        payload = self._current_tle_payload()

        if not payload:
            QtWidgets.QMessageBox.warning(
                self,
                "Invalid TLE",
                "Please provide a valid TLE with 3 lines:\n"
                "Satellite name\nLine 1\nLine 2",
            )
            return

        tle = payload["tle"]

        opts = {
            "tle": tle,
            "sat_name": payload["name"],
            "norad_id": payload["norad_id"],
            "minutes": int(self.minutes.value()),
            "step_s": int(self.step_s.value()),
            "gs_lat": float(self.gs_lat.value()),
            "gs_lon": float(self.gs_lon.value()),
            "gs_alt": float(self.gs_alt.value()),
            "downlink_hz": float(self.downlink_freq.value()),
            "start": datetime.utcnow(),
        }

        try:
            self.pass_panel.set_context(
                tle,
                opts["start"],
                opts["gs_lat"],
                opts["gs_lon"],
                opts["gs_alt"],
            )
        except Exception:
            pass

        try:
            item = {
                "name": payload["name"],
                "norad_id": payload["norad_id"],
                "line1": tle[1],
                "line2": tle[2],
                "source": "manual",
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            }

            key = self._satellite_key(item)
            self._satellites[key] = item
            self._save_cache()

        except Exception:
            pass

        self.propagate_requested.emit(opts)

        status = f"Previewing: {payload['name']}"

        if payload["norad_id"]:
            status += f" | {payload['norad_id']}"

        self.tle_status_label.setText(status)
        self.tle_status_label.setToolTip(status)