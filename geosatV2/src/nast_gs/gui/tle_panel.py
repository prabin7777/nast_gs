from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from typing import Optional, Dict, List
from datetime import datetime
from pathlib import Path
import urllib.request
import urllib.parse
import json

from nast_gs.gui.pass_panel import PassPanel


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
    return name if name else "Satellite"


def _make_tle_text(name: str, line1: str, line2: str) -> str:
    return f"{_clean_name(name)}\n{line1.strip()}\n{line2.strip()}"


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
        margin = 4
        x = max(0, self.parent_box.width() - self.width() - margin)
        y = max(0, self.parent_box.height() - self.height() - margin)

        self.move(x, y)
        self.raise_()


def add_info_icon(box: QtWidgets.QGroupBox, info_text: str):
    if box.property("_info_icon_added"):
        return None

    icon = InfoIconLabel(box, info_text)
    box._info_icon_label = icon
    box.setProperty("_info_icon_added", True)

    return icon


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
    def __init__(
        self,
        parent: Optional[QtWidgets.QWidget] = None,
        default_height: int = 54,
        minimum_height: int = 42,
        maximum_height: int = 180,
    ):
        super().__init__(parent)

        self._dragging_resize = False
        self._resize_start_y = 0
        self._resize_start_height = default_height
        self._resize_zone = 7
        self._minimum_resize_height = minimum_height
        self._maximum_resize_height = maximum_height

        self.setMinimumHeight(minimum_height)
        self.setMaximumHeight(maximum_height)
        self.setFixedHeight(default_height)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.viewport().installEventFilter(self)

        self.setToolTip("Drag bottom edge to resize.")

    def _event_y(self, event) -> int:
        try:
            return int(event.position().y())
        except Exception:
            return int(event.y())

    def _event_global_y(self, event) -> int:
        try:
            return int(event.globalPosition().y())
        except Exception:
            return int(event.globalY())

    def _is_resize_area(self, event) -> bool:
        y = self._event_y(event)
        return y >= self.viewport().height() - self._resize_zone

    def eventFilter(self, watched, event):
        if watched is self.viewport():
            if event.type() == QtCore.QEvent.Type.MouseButtonPress:
                if (
                    event.button() == QtCore.Qt.MouseButton.LeftButton
                    and self._is_resize_area(event)
                ):
                    self._dragging_resize = True
                    self._resize_start_y = self._event_global_y(event)
                    self._resize_start_height = self.height()
                    self.viewport().setCursor(QtCore.Qt.CursorShape.SizeVerCursor)
                    event.accept()
                    return True

            elif event.type() == QtCore.QEvent.Type.MouseMove:
                if self._dragging_resize:
                    delta = self._event_global_y(event) - self._resize_start_y
                    new_height = self._resize_start_height + delta
                    new_height = max(self._minimum_resize_height, new_height)
                    new_height = min(self._maximum_resize_height, new_height)
                    self.setFixedHeight(new_height)
                    event.accept()
                    return True

                if self._is_resize_area(event):
                    self.viewport().setCursor(QtCore.Qt.CursorShape.SizeVerCursor)
                else:
                    self.viewport().setCursor(QtCore.Qt.CursorShape.IBeamCursor)

            elif event.type() == QtCore.QEvent.Type.MouseButtonRelease:
                if self._dragging_resize:
                    self._dragging_resize = False
                    self.viewport().setCursor(QtCore.Qt.CursorShape.IBeamCursor)
                    event.accept()
                    return True

        return super().eventFilter(watched, event)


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
        root_layout.setContentsMargins(3, 3, 3, 3)
        root_layout.setSpacing(3)

        tle_box = QtWidgets.QGroupBox("TLE Data")
        tle_box.setProperty(
            "info_text",
            "Load/select satellite TLE and preview it on the map."
        )

        tle_layout = QtWidgets.QVBoxLayout(tle_box)
        tle_layout.setContentsMargins(6, 8, 6, 16)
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
        self.load_button.setFixedHeight(20)
        self.load_button.clicked.connect(self._on_load_file)

        self.update_selected_btn = QtWidgets.QPushButton("Update")
        self.update_selected_btn.setFixedHeight(20)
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
        self.fetch_norad_btn.setFixedHeight(20)
        self.fetch_norad_btn.setFixedWidth(50)
        self.fetch_norad_btn.clicked.connect(self._on_fetch_norad)

        norad_row.addWidget(self._label("NORAD:"), 0, 0)
        norad_row.addWidget(self.norad_id, 0, 1)
        norad_row.addWidget(self.fetch_norad_btn, 0, 2)
        tle_layout.addLayout(norad_row)

        self.auto_preview_chk = SimpleTickCheckBox("Auto-preview selected satellite on map")
        self.auto_preview_chk.setChecked(True)
        tle_layout.addWidget(self.auto_preview_chk)

        tle_caption = QtWidgets.QLabel("TLE:")
        tle_caption.setMaximumHeight(14)
        tle_layout.addWidget(tle_caption)

        self.tle_text = ResizablePlainTextEdit(
            default_height=54,
            minimum_height=42,
            maximum_height=180,
        )
        self.tle_text.setPlaceholderText("Satellite name\nLine 1\nLine 2")
        tle_layout.addWidget(self.tle_text)

        status_row = QtWidgets.QHBoxLayout()
        status_row.setSpacing(4)

        self.loaded_count_label = QtWidgets.QLabel("Loaded: 0")
        self.loaded_count_label.setMaximumHeight(16)

        self.tle_status_label = QtWidgets.QLabel("Ready")
        self.tle_status_label.setWordWrap(False)
        self.tle_status_label.setMaximumHeight(16)
        self.tle_status_label.setToolTip("TLE operation status")

        status_row.addWidget(self.loaded_count_label, 0)
        status_row.addWidget(self.tle_status_label, 1)

        tle_layout.addLayout(status_row)

        root_layout.addWidget(tle_box)
        add_info_icon(tle_box, tle_box.property("info_text"))

        prop_box = QtWidgets.QGroupBox("Propagation Parameters")
        prop_box.setProperty(
            "info_text",
            "Set downlink frequency, ground station, duration and step size."
        )

        prop_grid = QtWidgets.QGridLayout(prop_box)
        prop_grid.setContentsMargins(6, 8, 6, 16)
        prop_grid.setHorizontalSpacing(4)
        prop_grid.setVerticalSpacing(3)
        prop_grid.setColumnStretch(0, 0)
        prop_grid.setColumnStretch(1, 1)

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
            prop_grid.addWidget(widget, row, 1)

        self.propagate_btn = QtWidgets.QPushButton("Propagate")
        self.propagate_btn.setFixedHeight(20)
        self.propagate_btn.clicked.connect(self._on_propagate)
        prop_grid.addWidget(self.propagate_btn, len(fields), 0, 1, 2)

        root_layout.addWidget(prop_box)
        add_info_icon(prop_box, prop_box.property("info_text"))

        self.pass_panel = PassPanel()
        self.pass_panel.setMaximumHeight(120)
        root_layout.addWidget(self.pass_panel)

        self.next_pass_btn = QtWidgets.QPushButton("Next Pass Prediction")
        self.next_pass_btn.setFixedHeight(20)
        self.next_pass_btn.clicked.connect(self.next_pass_requested.emit)
        root_layout.addWidget(self.next_pass_btn)

        root_layout.addStretch(1)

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
        norad = self.norad_id.text().strip()
        self._start_fetch_by_norad(norad)

    def _on_update_selected(self):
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