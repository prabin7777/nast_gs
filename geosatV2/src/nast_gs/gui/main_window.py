from PyQt6 import QtWidgets, QtCore, QtGui
from pathlib import Path
import sys

from .map_view import MapWindow
from .tle_panel import TLEPanel

try:
    from nast_gs.gui.mission_windows import MissionControlWindow, PassPredictionWindow
except Exception:
    MissionControlWindow = None
    PassPredictionWindow = None

from nast_gs.gui.theme_manager import apply_theme
from nast_gs.prop.propagator import propagate_tle
from nast_gs.sdr.device import SimulatedSDR
from nast_gs.sdr.doppler import DopplerController
from nast_gs.rotor.controller import SimulatedRotor
from nast_gs.config import load_config, save_config
from nast_gs.ntp import get_ntp_time


DEFAULT_INFO_TEXTS = {
    "SDR / Doppler Control": "Controls SDR device, Doppler correction, spectrum preview, IQ/audio saving.",
    "Tracking / NTP Control": "Starts satellite tracking and shows AZ, EL, range, range-rate, NTP and camera angle.",
    "Rotor Hardware Control": "Enables antenna rotor movement and serial rotor control.",
    "SDR Control": "Select SDR backend, frequency, sample rate, bandwidth and demodulation.",
    "Rotor Serial Settings": "Select COM port, baud rate, rotor protocol, test movement and park rotor.",
    "TLE Data": "Load TLE file, select satellite, update TLE and preview on map.",
    "Propagation Parameters": "Set downlink, ground station coordinates, duration and step size.",
}


def _asset_path(filename: str) -> str:
    if hasattr(sys, "_MEIPASS"):
        return str(Path(sys._MEIPASS) / "nast_gs" / "assets" / filename)

    return str(Path(__file__).resolve().parents[1] / "assets" / filename)


class InfoIconLabel(QtWidgets.QLabel):
    def __init__(self, parent_box: QtWidgets.QGroupBox, info_text: str):
        super().__init__("i", parent_box)

        self.parent_box = parent_box
        self.info_text = str(info_text or "").strip()

        self.setObjectName("InfoIconLabel")
        self.setFixedSize(13, 13)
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
        margin = 5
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


def add_info_icons(root_widget: QtWidgets.QWidget):
    if root_widget is None:
        return

    boxes = root_widget.findChildren(QtWidgets.QGroupBox)

    for box in boxes:
        if box.property("_info_icon_added"):
            continue

        title = str(box.title() or "").strip()

        if not title:
            continue

        info_text = box.property("info_text")

        if not info_text:
            info_text = DEFAULT_INFO_TEXTS.get(
                title,
                f"{title}: controls and information related to this section.",
            )

        add_info_icon(box, str(info_text))


class AboutDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Operator Help")
        self.setModal(True)
        self.resize(820, 560)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        title = QtWidgets.QLabel("NAST Ground Station Software")
        font = title.font()
        font.setPointSize(10)
        font.setBold(True)
        title.setFont(font)

        info = QtWidgets.QTextBrowser()
        info.setOpenExternalLinks(True)
        info.setReadOnly(True)

        developer = "Er. Damodar Pokhrel"
        project = "Space Research Centre, Nepal Academy of Science and Technology (NAST) Ground Station"
        dev_email = "prabinpokharel7777@gmail.com"
        supervisor_name = "Er. Hari Ram Shrestha"
        supervisor_email = "haristha9@gmail.com"
        github = "https://github.com/prabin7777/nast_gs"

        info.setHtml(
            f"""
            <style>
              body {{ font-family: Arial; font-size: 11px; }}
              li {{ margin-bottom: 5px; }}
            </style>

            <p><b>Project:</b><br>{project}</p>
            <p><b>Developer:</b><br>{developer}<br><b>Email:</b> {dev_email}</p>
            <p><b>Supervisor:</b><br>{supervisor_name}<br><b>Email:</b> {supervisor_email}</p>
            <p><b>GitHub:</b><br>{github}</p>

            <hr>

            <h3>Quick Operation</h3>
            <ol>
              <li>Load TLE file or paste TLE data.</li>
              <li>Set downlink frequency and ground station coordinates.</li>
              <li>Click Propagate to draw the satellite ground track.</li>
              <li>Use Next Pass Prediction Table to check upcoming visible passes.</li>
              <li>Open Mission Control to prepare and run a pass workflow.</li>
              <li>Start SDR device and Doppler updates.</li>
              <li>Start tracking to update AZ, EL, range and range-rate.</li>
              <li>Enable rotor if antenna hardware is connected.</li>
              <li>Open camera monitor to inspect antenna movement.</li>
            </ol>
            """
        )

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)

        layout.addWidget(title)
        layout.addWidget(info, 1)
        layout.addWidget(buttons)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()

        self.current_theme = "dark"

        self._rotor_is_parked = False
        self._park_az = 100.0
        self._park_el = 90.0

        self._doppler_enabled = False
        self._rotor_enabled = False
        self._current_tle = None
        self._current_satellite_name = "Satellite"
        self._current_gs = (27.7000, 85.3200)
        self._downlink_hz = 145_800_000.0
        self._ntp_time = None

        self.sdr = SimulatedSDR()
        self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)
        self.rotor = SimulatedRotor()

        self.camera_window = None
        self.camera_panel = None
        self.mission_window = None
        self.pass_prediction_window = None

        self.setWindowTitle("NAST_GS_DP_TRACKER_V1")
        self.resize(1500, 860)
        self.setMinimumSize(1180, 660)

        try:
            self.setWindowIcon(QtGui.QIcon(_asset_path("NAST_GS_TRACKER_1.png")))
        except Exception:
            pass

        app = QtWidgets.QApplication.instance()

        if app is not None:
            apply_theme(app, self.current_theme)

        central = QtWidgets.QWidget()
        root_layout = QtWidgets.QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_header(), 0)

        self.main_splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        self.main_splitter.setHandleWidth(8)
        self.main_splitter.setChildrenCollapsible(False)

        self.tle_panel = TLEPanel()
        self.tle_panel.propagate_requested.connect(self.on_propagate)

        try:
            self.tle_panel.next_pass_requested.connect(self._open_pass_prediction_window)
        except Exception:
            pass

        left_scroll = QtWidgets.QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setWidget(self.tle_panel)
        left_scroll.setMinimumWidth(360)
        left_scroll.setMaximumWidth(430)

        self.main_splitter.addWidget(left_scroll)

        self.map = MapWindow()

        try:
            self.map.set_theme(self.current_theme)
        except Exception:
            pass

        center_container = QtWidgets.QWidget()
        center_container.setMinimumWidth(620)

        center_layout = QtWidgets.QVBoxLayout(center_container)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        center_layout.addWidget(self.map.view, 1)

        self.main_splitter.addWidget(center_container)

        right_panel = self._build_right_panel()
        right_panel.setMinimumWidth(360)
        right_panel.setMaximumWidth(430)

        self.main_splitter.addWidget(right_panel)

        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setStretchFactor(2, 0)
        self.main_splitter.setSizes([380, 880, 390])

        root_layout.addWidget(self.main_splitter, 1)

        self.setCentralWidget(central)

        self._tracking_timer = QtCore.QTimer(self)
        self._tracking_timer.setInterval(1000)
        self._tracking_timer.timeout.connect(self._on_tracking_tick)

        self.statusBar().showMessage("Ready")

        self._credit_lbl = QtWidgets.QLabel("Developed By Er. Damodar Pokhrel")
        self._credit_lbl.setObjectName("CreditLabel")
        self._credit_lbl.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter
        )
        self.statusBar().addPermanentWidget(self._credit_lbl)

        self._load_config_values()
        self._park_rotor(force=True)

    def _build_header(self):
        header = QtWidgets.QWidget()
        header.setFixedHeight(56)
        header.setObjectName("TopHeader")

        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(8)

        self.nast_logo_lbl = QtWidgets.QLabel()
        self.nast_logo_lbl.setFixedSize(46, 42)
        self.nast_logo_lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)

        self.nepal_flag_lbl = QtWidgets.QLabel()
        self.nepal_flag_lbl.setFixedSize(46, 42)
        self.nepal_flag_lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)

        self._load_header_images()

        title_label = QtWidgets.QLabel(
            "Space Research Centre, Nepal Academy of Science and Technology (NAST)"
        )
        title_font = title_label.font()
        title_font.setFamily("Segoe UI")
        title_font.setPointSize(9)
        title_font.setBold(True)
        title_label.setFont(title_font)

        self.theme_btn = QtWidgets.QPushButton("Light Mode")
        self.theme_btn.setFixedHeight(24)
        self.theme_btn.setMinimumWidth(95)
        self.theme_btn.clicked.connect(self.toggle_theme)

        self.mission_control_btn = QtWidgets.QPushButton("Mission Control")
        self.mission_control_btn.setFixedHeight(24)
        self.mission_control_btn.setMinimumWidth(120)
        self.mission_control_btn.clicked.connect(self._open_mission_control_window)

        self.header_camera_btn = QtWidgets.QPushButton("Camera Monitor")
        self.header_camera_btn.setFixedHeight(24)
        self.header_camera_btn.setMinimumWidth(120)
        self.header_camera_btn.clicked.connect(self._open_camera_window)

        self.about_btn = QtWidgets.QPushButton("Operator Help")
        self.about_btn.setFixedHeight(24)
        self.about_btn.setMinimumWidth(105)
        self.about_btn.clicked.connect(self._open_about)

        layout.addWidget(self.nast_logo_lbl, 0)
        layout.addWidget(self.nepal_flag_lbl, 0)
        layout.addWidget(title_label, 1)
        layout.addWidget(self.theme_btn, 0)
        layout.addWidget(self.mission_control_btn, 0)
        layout.addWidget(self.header_camera_btn, 0)
        layout.addWidget(self.about_btn, 0)

        return header

    def _load_header_images(self):
        def set_pix(label: QtWidgets.QLabel, filename: str):
            path = _asset_path(filename)
            pixmap = QtGui.QPixmap(path)

            if pixmap.isNull():
                label.setText("")
                return

            pixmap = pixmap.scaled(
                label.width() - 4,
                label.height() - 4,
                QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                QtCore.Qt.TransformationMode.SmoothTransformation,
            )
            label.setPixmap(pixmap)

        set_pix(self.nast_logo_lbl, "NASTLogo.png")
        set_pix(self.nepal_flag_lbl, "NEPALFlag.png")

    def _build_right_panel(self):
        right_scroll = QtWidgets.QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        right_widget = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right_widget)
        right_layout.setContentsMargins(7, 7, 7, 7)
        right_layout.setSpacing(6)

        sdr_box = QtWidgets.QGroupBox("SDR / Doppler Control")
        sdr_box.setProperty("info_text", DEFAULT_INFO_TEXTS["SDR / Doppler Control"])

        sdr_layout = QtWidgets.QVBoxLayout(sdr_box)
        sdr_layout.setContentsMargins(7, 10, 7, 22)
        sdr_layout.setSpacing(6)

        self.sdr_tuned_label = QtWidgets.QLabel(
            f"SDR tuned: {self._downlink_hz / 1e6:.6f} MHz"
        )
        sdr_layout.addWidget(self.sdr_tuned_label)

        self.start_doppler_btn = QtWidgets.QPushButton("Start Doppler Updates")
        self.start_doppler_btn.setCheckable(True)
        self.start_doppler_btn.setFixedHeight(24)
        self.start_doppler_btn.toggled.connect(self.on_toggle_doppler)
        sdr_layout.addWidget(self.start_doppler_btn)

        from nast_gs.gui.sdr_panel import SDRPanel

        self.sdr_panel = SDRPanel()
        self.sdr_panel.device_started.connect(self._on_sdr_panel_started)
        self.sdr_panel.device_stopped.connect(self._on_sdr_panel_stopped)
        sdr_layout.addWidget(self.sdr_panel)

        right_layout.addWidget(sdr_box)

        tracking_box = QtWidgets.QGroupBox("Tracking / NTP Control")
        tracking_box.setProperty("info_text", DEFAULT_INFO_TEXTS["Tracking / NTP Control"])

        tracking_layout = QtWidgets.QVBoxLayout(tracking_box)
        tracking_layout.setContentsMargins(7, 10, 7, 22)
        tracking_layout.setSpacing(5)

        self.track_btn = QtWidgets.QPushButton("Start Tracking")
        self.track_btn.setCheckable(True)
        self.track_btn.setFixedHeight(24)
        self.track_btn.toggled.connect(self._on_toggle_tracking)
        tracking_layout.addWidget(self.track_btn)

        self.az_label = QtWidgets.QLabel("AZ: --°")
        self.el_label = QtWidgets.QLabel("EL: --°")
        self.range_label = QtWidgets.QLabel("Range: -- km")
        self.rate_label = QtWidgets.QLabel("Range rate: -- km/s")
        self.ntp_status_label = QtWidgets.QLabel("NTP: --")
        self.camera_angle_label = QtWidgets.QLabel("Camera AZ/EL: --° / --°")

        for label in [
            self.az_label,
            self.el_label,
            self.range_label,
            self.rate_label,
            self.ntp_status_label,
            self.camera_angle_label,
        ]:
            tracking_layout.addWidget(label)

        self.use_ntp_chk = QtWidgets.QCheckBox("Use NTP time for tracking")
        tracking_layout.addWidget(self.use_ntp_chk)

        self.ntp_sync_btn = QtWidgets.QPushButton("Sync NTP")
        self.ntp_sync_btn.setFixedHeight(24)
        self.ntp_sync_btn.clicked.connect(self._on_sync_ntp)
        tracking_layout.addWidget(self.ntp_sync_btn)

        self.compute_pass_btn = QtWidgets.QPushButton("Compute Pass")
        self.compute_pass_btn.setFixedHeight(24)
        self.compute_pass_btn.clicked.connect(self._on_compute_pass_clicked)
        tracking_layout.addWidget(self.compute_pass_btn)

        right_layout.addWidget(tracking_box)

        rotor_box = QtWidgets.QGroupBox("Rotor Hardware Control")
        rotor_box.setProperty("info_text", DEFAULT_INFO_TEXTS["Rotor Hardware Control"])

        rotor_layout = QtWidgets.QVBoxLayout(rotor_box)
        rotor_layout.setContentsMargins(7, 10, 7, 22)
        rotor_layout.setSpacing(6)

        self.rotor_btn = QtWidgets.QPushButton("Enable Rotor")
        self.rotor_btn.setCheckable(True)
        self.rotor_btn.setFixedHeight(24)
        self.rotor_btn.toggled.connect(self._on_toggle_rotor)
        rotor_layout.addWidget(self.rotor_btn)

        from nast_gs.gui.rotor_panel import RotorPanel

        self.rotor_panel = RotorPanel()
        rotor_layout.addWidget(self.rotor_panel)

        right_layout.addWidget(rotor_box)
        right_layout.addStretch(1)

        add_info_icons(right_widget)

        right_scroll.setWidget(right_widget)
        return right_scroll

    def toggle_theme(self):
        app = QtWidgets.QApplication.instance()

        if self.current_theme == "dark":
            self.current_theme = "light"
            self.theme_btn.setText("Dark Mode")
        else:
            self.current_theme = "dark"
            self.theme_btn.setText("Light Mode")

        apply_theme(app, self.current_theme)

        try:
            self.map.set_theme(self.current_theme)
        except Exception:
            pass

        try:
            if self.camera_window is not None:
                self.camera_window.refresh_theme_styles()
        except Exception:
            pass

        try:
            if self.mission_window is not None:
                self.mission_window.update()
        except Exception:
            pass

        try:
            if self.pass_prediction_window is not None:
                self.pass_prediction_window.update()
        except Exception:
            pass

        self.statusBar().showMessage(f"Theme changed to {self.current_theme.title()} Mode")

    def _load_config_values(self):
        cfg = load_config() or {}

        lat = cfg.get("gs_lat", None)
        lon = cfg.get("gs_lon", None)
        alt = cfg.get("gs_alt", None)

        if lat is not None and hasattr(self.tle_panel, "gs_lat"):
            self.tle_panel.gs_lat.setValue(float(lat))

        if lon is not None and hasattr(self.tle_panel, "gs_lon"):
            self.tle_panel.gs_lon.setValue(float(lon))

        if alt is not None and hasattr(self.tle_panel, "gs_alt"):
            self.tle_panel.gs_alt.setValue(float(alt))

        dl = cfg.get("downlink_hz", None)

        if dl is not None:
            try:
                self._downlink_hz = float(dl)
                self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)
                self._update_sdr_frequency_labels(self._downlink_hz)
            except Exception:
                pass

    def _open_about(self):
        AboutDialog(self).exec()

    def _open_mission_control_window(self):
        try:
            if MissionControlWindow is None:
                QtWidgets.QMessageBox.warning(
                    self,
                    "Mission Control",
                    "mission_windows.py is missing or has an import error.\n\n"
                    "Create this file:\nsrc/nast_gs/gui/mission_windows.py",
                )
                return

            if self.mission_window is None:
                self.mission_window = MissionControlWindow(self)

            try:
                self.mission_window.prepare_mission_context()
            except Exception:
                pass

            if hasattr(self.mission_window, "show_on_preferred_screen"):
                self.mission_window.show_on_preferred_screen(screen_index=1)
            else:
                self.mission_window.show()
                self.mission_window.raise_()
                self.mission_window.activateWindow()

            self.statusBar().showMessage("Mission Control opened")

        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Mission Control",
                f"Unable to open Mission Control:\n{e}",
            )

    def _open_camera_window(self):
        try:
            if self.camera_window is None:
                from nast_gs.gui.camera_panel import CameraWindow

                self.camera_window = CameraWindow(self, hide_on_close=True)
                self.camera_panel = self.camera_window.panel
                self.camera_panel.angle_estimated.connect(self._on_camera_angle_estimated)

            try:
                self.camera_window.refresh_theme_styles()
            except Exception:
                pass

            self.camera_window.show_on_preferred_screen(screen_index=1)
            self.statusBar().showMessage("Camera monitor opened")

        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Camera Monitor",
                f"Unable to open camera monitor:\n{e}",
            )

    def _open_pass_prediction_window(self):
        try:
            if PassPredictionWindow is None:
                QtWidgets.QMessageBox.warning(
                    self,
                    "Next Pass Prediction",
                    "mission_windows.py is missing or has an import error.\n\n"
                    "Create this file:\nsrc/nast_gs/gui/mission_windows.py",
                )
                return

            payload = None

            try:
                payload = self.tle_panel._current_tle_payload()
            except Exception:
                payload = None

            if payload is None:
                QtWidgets.QMessageBox.information(
                    self,
                    "Next Pass Prediction",
                    "Please load/select a valid TLE first.",
                )
                return

            try:
                gs_lat = float(self.tle_panel.gs_lat.value())
                gs_lon = float(self.tle_panel.gs_lon.value())
                gs_alt = float(self.tle_panel.gs_alt.value())
            except Exception:
                gs_lat = 0.0
                gs_lon = 0.0
                gs_alt = 0.0

            sat_name = payload.get("name", payload.get("sat_name", "Satellite"))

            if self.pass_prediction_window is None:
                self.pass_prediction_window = PassPredictionWindow(
                    self,
                    tle=payload["tle"],
                    sat_name=sat_name,
                    gs_lat=gs_lat,
                    gs_lon=gs_lon,
                    gs_alt=gs_alt,
                )
            else:
                self.pass_prediction_window.update_context(
                    tle=payload["tle"],
                    sat_name=sat_name,
                    gs_lat=gs_lat,
                    gs_lon=gs_lon,
                    gs_alt=gs_alt,
                )

            self.pass_prediction_window.show()
            self.pass_prediction_window.raise_()
            self.pass_prediction_window.activateWindow()

            self.statusBar().showMessage("Next Pass Prediction opened")

        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Next Pass Prediction",
                f"Unable to open next pass table:\n{e}",
            )

    def _on_camera_angle_estimated(self, az: float, el: float):
        self.camera_angle_label.setText(f"Camera AZ/EL: {az:.2f}° / {el:.2f}°")

    def _extract_tle_satellite_name(self, tle) -> str:
        try:
            if isinstance(tle, (list, tuple)):
                lines = [str(x).strip() for x in tle if str(x).strip()]
            else:
                lines = [line.strip() for line in str(tle).splitlines() if line.strip()]

            if not lines:
                return "Satellite"

            first = lines[0].strip()

            if first.startswith("1 ") or first.startswith("2 "):
                return "Satellite"

            return first

        except Exception:
            return "Satellite"

    def _update_sdr_frequency_labels(self, hz: float):
        self.sdr_tuned_label.setText(f"SDR tuned: {hz / 1e6:.6f} MHz")

        try:
            self.sdr_panel.freq_spin.setValue(float(hz))
        except Exception:
            pass

    def _park_rotor(self, force: bool = False):
        if (not force) and self._rotor_is_parked:
            return

        try:
            if getattr(self, "rotor_panel", None) and self.rotor_panel.has_rotor():
                self.rotor_panel.set_rotor_angle(self._park_az, self._park_el)
            else:
                self.rotor.set_az_el(self._park_az, self._park_el)

            self._rotor_is_parked = True

        except Exception:
            pass

    def _on_compute_pass_clicked(self):
        try:
            self._open_pass_prediction_window()
        except Exception as e:
            self.statusBar().showMessage(f"Compute pass failed: {e}")

    def on_propagate(self, opts: dict):
        tle = opts["tle"]

        self._current_satellite_name = opts.get(
            "sat_name",
            self._extract_tle_satellite_name(tle),
        )

        try:
            self.map.set_satellite_name(self._current_satellite_name)
        except Exception:
            pass

        downlink_hz = float(opts.get("downlink_hz", self._downlink_hz))
        self._downlink_hz = downlink_hz
        self._update_sdr_frequency_labels(self._downlink_hz)

        start = opts.get("start")

        if self.use_ntp_chk.isChecked() and self._ntp_time is not None:
            start = self._ntp_time

        pts = propagate_tle(
            tle,
            start,
            minutes=opts["minutes"],
            step_s=opts["step_s"],
            gs_lat=opts["gs_lat"],
            gs_lon=opts["gs_lon"],
            gs_alt_m=opts.get("gs_alt", 0.0),
        )

        latlon = [(p["sublat"], p["sublon"]) for p in pts]

        self.map.set_track(self._current_satellite_name, latlon)
        self.map.set_ground_station(opts["gs_lat"], opts["gs_lon"])

        try:
            self.map.set_theme(self.current_theme)
        except Exception:
            pass

        self._current_tle = tle
        self._current_gs = (opts["gs_lat"], opts["gs_lon"])

        try:
            self.doppler_ctrl.center = self._downlink_hz
        except Exception:
            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)

        try:
            if self.sdr_panel and getattr(self.sdr_panel, "sdr", None) is not None:
                self.sdr_panel.apply_doppler(self._downlink_hz)
        except Exception:
            pass

        cfg = load_config() or {}
        cfg["gs_lat"] = opts["gs_lat"]
        cfg["gs_lon"] = opts["gs_lon"]
        cfg["gs_alt"] = opts.get("gs_alt", 0.0)
        cfg["downlink_hz"] = float(self._downlink_hz)
        cfg["last_satellite_name"] = self._current_satellite_name
        cfg["last_norad_id"] = opts.get("norad_id", "")

        save_config(cfg)

        self.statusBar().showMessage(f"TLE updated for {self._current_satellite_name}")

    def on_toggle_doppler(self, checked: bool):
        self._doppler_enabled = checked

        if checked:
            self.start_doppler_btn.setText("Stop Doppler Updates")

            if getattr(self.sdr_panel, "sdr", None) is None:
                try:
                    self.sdr_panel.start_btn.setChecked(True)
                except Exception:
                    pass

            if getattr(self.sdr_panel, "sdr", None) is not None:
                self.sdr = self.sdr_panel.sdr

            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)

            if self._current_tle is not None:
                self._tracking_timer.start()

            self.statusBar().showMessage("Doppler updates started")

        else:
            self.start_doppler_btn.setText("Start Doppler Updates")

            try:
                self._tracking_timer.stop()
            except Exception:
                pass

            self.statusBar().showMessage("Doppler updates stopped")

    def _on_toggle_tracking(self, checked: bool):
        if checked:
            if self._current_tle is None:
                QtWidgets.QMessageBox.warning(
                    self,
                    "No TLE",
                    "Please load and propagate a TLE before starting tracking.",
                )
                self.track_btn.setChecked(False)
                return

            if not self.start_doppler_btn.isChecked():
                self.start_doppler_btn.setChecked(True)

            self._tracking_timer.start()
            self.track_btn.setText("Stop Tracking")
            self.statusBar().showMessage("Tracking started")

        else:
            self._tracking_timer.stop()
            self.track_btn.setText("Start Tracking")
            self.statusBar().showMessage("Tracking stopped")

            if self._rotor_enabled:
                self._park_rotor(force=True)

    def _on_tracking_tick(self):
        if not self._doppler_enabled or self._current_tle is None:
            return

        from datetime import datetime
        from nast_gs.prop.propagator import current_state

        gs_lat, gs_lon = self._current_gs
        now = datetime.utcnow()

        if self.use_ntp_chk.isChecked() and self._ntp_time is not None:
            now = self._ntp_time

        st = current_state(self._current_tle, now, gs_lat, gs_lon)
        rr = st.get("range_rate_km_s", 0.0)

        try:
            self.doppler_ctrl.center = self._downlink_hz
        except Exception:
            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)

        tuned_hz = self.doppler_ctrl.apply_correction(rr)
        self._update_sdr_frequency_labels(tuned_hz)

        az = st.get("azdeg", 0.0)
        el = st.get("eldeg", 0.0)
        rng = st.get("range_km", 0.0)

        self.az_label.setText(f"AZ: {az:.2f}°")
        self.el_label.setText(f"EL: {el:.2f}°")
        self.range_label.setText(f"Range: {rng:.2f} km")
        self.rate_label.setText(f"Range rate: {rr:.4f} km/s")

        sublat = st.get("sublat", None)
        sublon = st.get("sublon", None)

        if sublat is not None and sublon is not None:
            self.map.set_satellite(self._current_satellite_name, sublat, sublon)

        try:
            if self.sdr_panel and getattr(self.sdr_panel, "sdr", None) is not None:
                self.sdr_panel.apply_doppler(tuned_hz)
        except Exception:
            pass

        if self._rotor_enabled:
            try:
                if el <= 0.0:
                    self._park_rotor(force=False)
                else:
                    self._rotor_is_parked = False

                    if getattr(self, "rotor_panel", None) and self.rotor_panel.has_rotor():
                        self.rotor_panel.set_rotor_angle(az, el)
                    else:
                        self.rotor.set_az_el(az, el)

            except Exception:
                pass

    def _on_toggle_rotor(self, checked: bool):
        self._rotor_enabled = checked

        if checked:
            self.rotor_btn.setText("Disable Rotor")
            self._park_rotor(force=True)
            self.statusBar().showMessage("Rotor enabled")
        else:
            self.rotor_btn.setText("Enable Rotor")
            self._park_rotor(force=True)
            self.statusBar().showMessage("Rotor disabled")

    def _on_sdr_panel_started(self, sdr_device):
        try:
            self.sdr = sdr_device
            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)
            self.statusBar().showMessage("SDR device started")
        except Exception:
            pass

    def _on_sdr_panel_stopped(self):
        try:
            self.sdr = SimulatedSDR()
            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)
            self.statusBar().showMessage("SDR device stopped")
        except Exception:
            pass

    def _on_sync_ntp(self):
        try:
            t = get_ntp_time()
            self._ntp_time = t
            self.ntp_status_label.setText(f"NTP: {t.isoformat()}")
            self.statusBar().showMessage("NTP sync successful")

        except Exception as e:
            self.ntp_status_label.setText("NTP: failed")
            self.statusBar().showMessage(f"NTP sync failed: {e}")

    def closeEvent(self, event: QtGui.QCloseEvent):
        try:
            if hasattr(self, "_tracking_timer"):
                self._tracking_timer.stop()
        except Exception:
            pass

        try:
            if getattr(self, "sdr_panel", None) is not None:
                if hasattr(self.sdr_panel, "_stop_device_internal"):
                    self.sdr_panel._stop_device_internal(emit=True)
        except Exception:
            pass

        try:
            if getattr(self, "camera_window", None) is not None:
                self.camera_window.shutdown()
        except Exception:
            pass

        try:
            if getattr(self, "mission_window", None) is not None:
                self.mission_window.close()
        except Exception:
            pass

        try:
            if getattr(self, "pass_prediction_window", None) is not None:
                self.pass_prediction_window.close()
        except Exception:
            pass

        event.accept()