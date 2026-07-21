from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from nast_gs.prop.propagator import current_state


MISSION_QSS = """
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
    border-radius: 1px;
    margin-top: 8px;
    font-weight: normal;
    font-size: 8pt;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 7px;
    padding: 0 3px;
    color: #FFFFFF;
}

QPushButton {
    background-color: #3A3A3A;
    color: #FFFFFF;
    border: 1px solid #555555;
    border-radius: 1px;
    padding: 3px 7px;
    min-height: 22px;
    font-size: 8pt;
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

QPlainTextEdit {
    background-color: #101010;
    color: #FFFFFF;
    border: 1px solid #3A3A3A;
    border-radius: 1px;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 8pt;
    padding: 5px;
    selection-background-color: #555555;
}

QTableWidget, QTableView {
    background-color: #101010;
    color: #FFFFFF;
    gridline-color: #3A3A3A;
    border: 1px solid #3A3A3A;
    selection-background-color: #4E5A6A;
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
    border: 1px solid #3A3A3A;
    border-radius: 1px;
    text-align: center;
    min-height: 16px;
    max-height: 18px;
    font-size: 7.5pt;
}

QProgressBar::chunk {
    background-color: #666666;
}
"""


def _format_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def _format_time_left(seconds: float) -> str:
    seconds = max(0, int(seconds))

    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60

    return f"{h:02d}:{m:02d}:{s:02d}"


def _quality_from_elevation(max_el: float) -> str:
    if max_el >= 60:
        return "Excellent"
    if max_el >= 30:
        return "Good"
    if max_el >= 10:
        return "Weak"

    return "Very Low"


def compute_next_passes(
    tle: List[str],
    gs_lat: float,
    gs_lon: float,
    hours: int = 24,
    step_s: int = 60,
    max_passes: int = 10,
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

        elif el > 0.0 and inside_pass:
            pass_end = t
            end_az = az

            if el > max_el:
                max_el = el
                tca_time = t

        elif el <= 0.0 and inside_pass:
            inside_pass = False

            if pass_start is not None and pass_end is not None and tca_time is not None:
                duration_s = max(0, int((pass_end - pass_start).total_seconds()))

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

        t += timedelta(seconds=step_s)

    return passes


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

        self.setWindowTitle("Next Pass Prediction Table")
        self.resize(900, 430)
        self.setMinimumSize(760, 340)
        self.setStyleSheet(MISSION_QSS)

        central = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        header = QtWidgets.QLabel("Next Pass Prediction Table")
        header.setObjectName("MissionTitle")

        self.info_label = QtWidgets.QLabel("--")
        self.info_label.setStyleSheet("font-size: 8pt; color: #DDDDDD;")

        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(8)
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
        btn_row.setSpacing(6)

        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.refresh_btn.setFixedHeight(24)
        self.refresh_btn.clicked.connect(self.refresh_predictions)

        self.close_btn = QtWidgets.QPushButton("Close")
        self.close_btn.setFixedHeight(24)
        self.close_btn.clicked.connect(self.close)

        btn_row.addStretch(1)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addWidget(self.close_btn)

        layout.addWidget(header)
        layout.addWidget(self.info_label)
        layout.addWidget(self.table, 1)
        layout.addLayout(btn_row)

        self.setCentralWidget(central)

        self.refresh_predictions()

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

        passes = compute_next_passes(
            tle=self.tle,
            gs_lat=self.gs_lat,
            gs_lon=self.gs_lon,
            hours=24,
            step_s=60,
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
        self.pass_list: List[Dict[str, Any]] = []
        self.active_pass: Optional[Dict[str, Any]] = None
        self.mission_running = False
        self.tracking_started_by_mission = False

        self._last_context_key = None
        self._last_log_message = ""

        self.setWindowTitle("Mission Control Mode")
        self.resize(880, 650)
        self.setMinimumSize(780, 560)
        self.setStyleSheet(MISSION_QSS)

        central = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(7)

        title_row = QtWidgets.QHBoxLayout()
        title_row.setSpacing(8)

        title = QtWidgets.QLabel("Mission Control Mode")
        title.setObjectName("MissionTitle")

        self.state_big_label = QtWidgets.QLabel("Idle")
        self.state_big_label.setObjectName("MissionState")
        self.state_big_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)

        title_row.addWidget(title, 1)
        title_row.addWidget(self.state_big_label, 0)

        status_box = QtWidgets.QGroupBox("Mission Status")
        status_layout = QtWidgets.QGridLayout(status_box)
        status_layout.setContentsMargins(8, 12, 8, 8)
        status_layout.setHorizontalSpacing(18)
        status_layout.setVerticalSpacing(6)

        self.sat_label = QtWidgets.QLabel("Satellite: --")
        self.aos_label = QtWidgets.QLabel("Next AOS: --")
        self.los_label = QtWidgets.QLabel("Next LOS: --")
        self.tca_label = QtWidgets.QLabel("TCA: --")
        self.countdown_label = QtWidgets.QLabel("Countdown: --")
        self.state_label = QtWidgets.QLabel("Mission State: Idle")
        self.max_el_label = QtWidgets.QLabel("Max Elevation: --")
        self.gs_label = QtWidgets.QLabel("Ground Station: --")

        status_layout.addWidget(self.sat_label, 0, 0)
        status_layout.addWidget(self.state_label, 0, 1)
        status_layout.addWidget(self.aos_label, 1, 0)
        status_layout.addWidget(self.los_label, 1, 1)
        status_layout.addWidget(self.tca_label, 2, 0)
        status_layout.addWidget(self.max_el_label, 2, 1)
        status_layout.addWidget(self.countdown_label, 3, 0)
        status_layout.addWidget(self.gs_label, 3, 1)

        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("Mission Progress: %p%")

        button_row = QtWidgets.QHBoxLayout()
        button_row.setSpacing(6)

        self.start_btn = QtWidgets.QPushButton("Start Mission")
        self.start_btn.setFixedHeight(26)
        self.start_btn.clicked.connect(self.start_mission)

        self.stop_btn = QtWidgets.QPushButton("Stop Mission")
        self.stop_btn.setFixedHeight(26)
        self.stop_btn.clicked.connect(self.stop_mission)

        self.refresh_btn = QtWidgets.QPushButton("Refresh Pass")
        self.refresh_btn.setFixedHeight(26)
        self.refresh_btn.clicked.connect(self.prepare_mission_context)

        self.pass_table_btn = QtWidgets.QPushButton("Open Pass Table")
        self.pass_table_btn.setFixedHeight(26)
        self.pass_table_btn.clicked.connect(self._open_pass_table)

        self.clear_log_btn = QtWidgets.QPushButton("Clear Log")
        self.clear_log_btn.setFixedHeight(26)
        self.clear_log_btn.clicked.connect(self._clear_log)

        button_row.addWidget(self.start_btn)
        button_row.addWidget(self.stop_btn)
        button_row.addWidget(self.refresh_btn)
        button_row.addWidget(self.pass_table_btn)
        button_row.addWidget(self.clear_log_btn)

        log_box = QtWidgets.QGroupBox("Mission Log")
        log_layout = QtWidgets.QVBoxLayout(log_box)
        log_layout.setContentsMargins(8, 12, 8, 8)
        log_layout.setSpacing(4)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        self.log.setMinimumHeight(260)
        self.log.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        log_font = QtGui.QFont("Consolas")
        log_font.setPointSize(8)
        self.log.setFont(log_font)

        log_layout.addWidget(self.log, 1)

        root.addLayout(title_row)
        root.addWidget(status_box, 0)
        root.addWidget(self.progress, 0)
        root.addLayout(button_row)
        root.addWidget(log_box, 1)

        self.setCentralWidget(central)

        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._mission_tick)

        self.prepare_mission_context()

    def _set_state(self, text: str):
        self.state_label.setText(f"Mission State: {text}")
        self.state_big_label.setText(text)

    def _append_log(self, text: str):
        text = str(text)

        if text == self._last_log_message:
            return

        self._last_log_message = text

        now = datetime.utcnow().strftime("%H:%M:%S UTC")
        self.log.appendPlainText(f"[{now}] {text}")

        cursor = self.log.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        self.log.setTextCursor(cursor)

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
        sat_name = payload.get("name", "Satellite")

        try:
            gs_lat = float(mw.tle_panel.gs_lat.value())
            gs_lon = float(mw.tle_panel.gs_lon.value())
            gs_alt = float(mw.tle_panel.gs_alt.value())
        except Exception:
            gs_lat = 0.0
            gs_lon = 0.0
            gs_alt = 0.0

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
                ctx.get("gs_lat", 0.0),
                ctx.get("gs_lon", 0.0),
                ctx.get("gs_alt", 0.0),
                tle[1] if len(tle) > 1 else "",
                tle[2] if len(tle) > 2 else "",
            )
        except Exception:
            return None

    def prepare_mission_context(self):
        ctx = self._get_current_context()

        if ctx is None:
            self._set_state("No TLE")
            self.sat_label.setText("Satellite: --")
            self.aos_label.setText("Next AOS: --")
            self.los_label.setText("Next LOS: --")
            self.tca_label.setText("TCA: --")
            self.max_el_label.setText("Max Elevation: --")
            self.countdown_label.setText("Countdown: --")
            self.gs_label.setText("Ground Station: --")
            self.progress.setValue(0)
            self._append_log("No valid TLE found. Load/select a satellite first.")
            return

        ctx_key = self._context_key(ctx)

        self.sat_label.setText(f"Satellite: {ctx['sat_name']}")
        self.gs_label.setText(
            f"Ground Station: {ctx['gs_lat']:.4f}, {ctx['gs_lon']:.4f}, {ctx['gs_alt']:.1f} m"
        )

        try:
            self.main_window.tle_panel._on_propagate()
        except Exception:
            pass

        if ctx_key == self._last_context_key and self.active_pass is not None:
            self._append_log("Mission context unchanged. Existing pass retained.")
            return

        self._last_context_key = ctx_key

        self.pass_list = compute_next_passes(
            tle=ctx["tle"],
            gs_lat=ctx["gs_lat"],
            gs_lon=ctx["gs_lon"],
            hours=24,
            step_s=60,
            max_passes=5,
        )

        if not self.pass_list:
            self.active_pass = None
            self._set_state("No Pass Found")
            self.aos_label.setText("Next AOS: --")
            self.los_label.setText("Next LOS: --")
            self.tca_label.setText("TCA: --")
            self.max_el_label.setText("Max Elevation: --")
            self.countdown_label.setText("Countdown: --")
            self.progress.setValue(0)
            self._append_log("No visible pass found in next 24 hours.")
            return

        self.active_pass = self.pass_list[0]

        self.aos_label.setText(f"Next AOS: {_format_dt(self.active_pass['aos'])}")
        self.los_label.setText(f"Next LOS: {_format_dt(self.active_pass['los'])}")
        self.tca_label.setText(f"TCA: {_format_dt(self.active_pass['tca'])}")
        self.max_el_label.setText(f"Max Elevation: {self.active_pass['max_el']:.1f}°")
        self._set_state("Ready")
        self.progress.setValue(0)

        self._append_log(
            f"Mission prepared for {ctx['sat_name']} | "
            f"AOS {_format_dt(self.active_pass['aos'])} | "
            f"LOS {_format_dt(self.active_pass['los'])}"
        )

    def start_mission(self):
        if self.active_pass is None:
            self.prepare_mission_context()

        if self.active_pass is None:
            self._append_log("Mission cannot start because no pass is available.")
            return

        self.mission_running = True
        self.tracking_started_by_mission = False
        self.timer.start()

        self._set_state("Waiting for AOS")
        self._append_log("Mission started. Waiting for AOS.")

    def stop_mission(self):
        self.mission_running = False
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

        self._set_state("Stopped")
        self.progress.setValue(0)
        self._append_log("Mission stopped by operator.")

    def _activate_tracking(self):
        if self.tracking_started_by_mission:
            return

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
            if not self.main_window.rotor_btn.isChecked():
                self.main_window.rotor_btn.setChecked(True)
        except Exception:
            pass

        self.tracking_started_by_mission = True
        self._append_log("AOS reached. Doppler, tracking, and rotor enabled.")

    def _complete_mission(self):
        self.mission_running = False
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

        self._set_state("Completed")
        self.progress.setValue(100)
        self._append_log("LOS reached. Mission completed and rotor parked.")

    def _mission_tick(self):
        if not self.mission_running or self.active_pass is None:
            return

        now = datetime.utcnow()
        aos = self.active_pass["aos"]
        los = self.active_pass["los"]

        if now < aos:
            seconds_left = (aos - now).total_seconds()
            self._set_state("Waiting for AOS")
            self.countdown_label.setText(f"Countdown to AOS: {_format_time_left(seconds_left)}")
            self.progress.setValue(0)
            return

        if aos <= now <= los:
            self._activate_tracking()

            total = max(1.0, (los - aos).total_seconds())
            elapsed = max(0.0, (now - aos).total_seconds())
            percent = int(max(0, min(100, (elapsed / total) * 100)))

            self._set_state("Active Pass")
            self.countdown_label.setText(
                f"Time to LOS: {_format_time_left((los - now).total_seconds())}"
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
        win.show()
        win.raise_()
        win.activateWindow()
        self._pass_window = win

    def show_on_preferred_screen(self, screen_index: int = 1):
        screens = QtWidgets.QApplication.screens()

        if screens:
            screen = screens[screen_index] if len(screens) > screen_index else screens[0]
            geometry = screen.availableGeometry()
            self.move(geometry.center() - self.rect().center())

        self.show()
        self.raise_()
        self.activateWindow()