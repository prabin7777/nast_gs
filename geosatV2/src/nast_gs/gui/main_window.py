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
from nast_gs.prop.propagator import propagate_tle, current_state
from nast_gs.sdr.device import SimulatedSDR
from nast_gs.sdr.doppler import DopplerController
from nast_gs.rotor.controller import SimulatedRotor
from nast_gs.config import load_config, save_config
from nast_gs.ntp import get_ntp_time
import threading
from datetime import datetime as _dt, timezone as _tz


class _NtpSignals(QtCore.QObject):
    """Carries an NTP result from the worker thread back to the GUI thread."""
    done = QtCore.pyqtSignal(object, str)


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


def _is_light_theme() -> bool:
    app = QtWidgets.QApplication.instance()

    if app is None:
        return False

    return str(app.property("theme_name") or "dark").lower() == "light"


GLOBAL_SOFT_ROUNDED_ACTIVE_QSS = """
/* GLOBAL_SOFT_ROUNDED_ACTIVE_STYLE */

QGroupBox {
    border-radius: 7px;
}

QPushButton {
    border-radius: 6px;
    padding-left: 8px;
    padding-right: 8px;
    font-weight: normal;
}

QLineEdit,
QTextEdit,
QPlainTextEdit,
QComboBox,
QSpinBox,
QDoubleSpinBox,
QTableWidget,
QTableView,
QProgressBar {
    border-radius: 5px;
}

QTabWidget::pane,
QFrame,
QScrollArea {
    border-radius: 6px;
}

QSplitter::handle,
QSplitter::handle:horizontal {
    background-color: #4A4A4A;
    border: 0px solid transparent;
    border-radius: 3px;
    width: 7px;
}

QSplitter::handle:hover,
QSplitter::handle:horizontal:hover {
    background-color: #6A6A6A;
}

QPushButton:checked,
QPushButton[activeWorking="true"] {
    background-color: #ADD8E6;
    color: #111111;
    border: 1px solid #6CA6C1;
    border-radius: 6px;
    font-weight: normal;
}

QPushButton:checked:hover,
QPushButton[activeWorking="true"]:hover {
    background-color: #BFEAF7;
    color: #111111;
    border: 1px solid #5C9BB8;
}

QPushButton:checked:pressed,
QPushButton[activeWorking="true"]:pressed {
    background-color: #9CCFE0;
    color: #111111;
    border: 1px solid #4F8DAA;
}
"""


def apply_soft_rounded_active_style(app):
    if app is None:
        return

    current_qss = app.styleSheet()
    marker = "/* GLOBAL_SOFT_ROUNDED_ACTIVE_STYLE */"

    if marker in current_qss:
        current_qss = current_qss.split(marker)[0].rstrip()

    app.setStyleSheet(current_qss + "\n\n" + GLOBAL_SOFT_ROUNDED_ACTIVE_QSS)


def set_button_active_working(button, active: bool):
    try:
        button.setProperty("activeWorking", "true" if active else "false")
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()
    except Exception:
        pass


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
        self.resize(980, 700)
        self.setMinimumSize(860, 620)
        self.setStyleSheet(self._help_qss())

        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        header_row = QtWidgets.QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)

        title = QtWidgets.QLabel("NAST Ground Station Operator Help")
        title.setObjectName("HelpTitle")

        subtitle = QtWidgets.QLabel(
            "Operation guide, panel meaning, mission workflow, safety and troubleshooting."
        )
        subtitle.setObjectName("HelpSubtitle")
        subtitle.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter
        )

        header_row.addWidget(title, 1)
        header_row.addWidget(subtitle, 2)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        self.tabs.addTab(self._quick_start_page(), "Quick Start")
        self.tabs.addTab(self._panels_page(), "Panels")
        self.tabs.addTab(self._mission_page(), "Mission")
        self.tabs.addTab(self._safety_page(), "Safety")
        self.tabs.addTab(self._about_page(), "About")

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)

        main_layout.addLayout(header_row, 0)
        main_layout.addWidget(self.tabs, 1)
        main_layout.addWidget(buttons, 0)

    def _help_qss(self) -> str:
        if _is_light_theme():
            return """
            QDialog {
                background-color: #F4F4F4;
                color: #111111;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 8pt;
            }

            QLabel#HelpTitle {
                font-size: 11pt;
                font-weight: bold;
                color: #111111;
            }

            QLabel#HelpSubtitle {
                font-size: 8pt;
                color: #555555;
            }

            QTabWidget::pane {
                border: 1px solid #C8C8C8;
                background: #FFFFFF;
            }

            QTabBar::tab {
                background: #E6E6E6;
                color: #111111;
                border: 1px solid #C8C8C8;
                padding: 5px 12px;
                min-height: 22px;
            }

            QTabBar::tab:selected {
                background: #FFFFFF;
                border-bottom: 1px solid #FFFFFF;
            }

            QFrame#HelpCard {
                background-color: #FFFFFF;
                border: 1px solid #CFCFCF;
            }

            QLabel#CardTitle {
                font-size: 10pt;
                font-weight: bold;
                color: #111111;
            }

            QLabel#CardText {
                font-size: 8.5pt;
                color: #111111;
            }

            QPushButton {
                min-height: 24px;
                min-width: 72px;
            }
            """

        return """
        QDialog {
            background-color: #1E1E1E;
            color: #FFFFFF;
            font-family: "Segoe UI", Arial, sans-serif;
            font-size: 8pt;
        }

        QLabel#HelpTitle {
            font-size: 11pt;
            font-weight: bold;
            color: #FFFFFF;
        }

        QLabel#HelpSubtitle {
            font-size: 8pt;
            color: #BBBBBB;
        }

        QTabWidget::pane {
            border: 1px solid #3A3A3A;
            background: #1E1E1E;
        }

        QTabBar::tab {
            background: #2C2C2C;
            color: #FFFFFF;
            border: 1px solid #3A3A3A;
            padding: 5px 12px;
            min-height: 22px;
        }

        QTabBar::tab:selected {
            background: #101010;
            border-bottom: 1px solid #101010;
        }

        QFrame#HelpCard {
            background-color: #101010;
            border: 1px solid #3A3A3A;
        }

        QLabel#CardTitle {
            font-size: 10pt;
            font-weight: bold;
            color: #FFFFFF;
        }

        QLabel#CardText {
            font-size: 8.5pt;
            color: #FFFFFF;
        }

        QPushButton {
            min-height: 24px;
            min-width: 72px;
        }
        """

    def _card(self, title: str, body: str) -> QtWidgets.QFrame:
        frame = QtWidgets.QFrame()
        frame.setObjectName("HelpCard")
        frame.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        layout = QtWidgets.QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        title_label = QtWidgets.QLabel(title)
        title_label.setObjectName("CardTitle")
        title_label.setWordWrap(True)

        body_label = QtWidgets.QLabel(body)
        body_label.setObjectName("CardText")
        body_label.setWordWrap(True)
        body_label.setTextFormat(QtCore.Qt.TextFormat.RichText)
        body_label.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignTop
        )
        body_label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        layout.addWidget(title_label, 0)
        layout.addWidget(body_label, 1)

        return frame

    def _page(self, left_title: str, left_body: str, right_title: str, right_body: str):
        page = QtWidgets.QWidget()

        outer = QtWidgets.QVBoxLayout(page)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(0)

        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        left_card = self._card(left_title, left_body)
        right_card = self._card(right_title, right_body)

        row.addWidget(left_card, 3)
        row.addWidget(right_card, 2)

        outer.addLayout(row, 1)

        return page

    def _quick_start_page(self):
        left = """
        <ol>
            <li><b>Load TLE:</b> Load a TLE file, paste TLE text, or fetch by NORAD ID.</li>
            <li><b>Select satellite:</b> Choose one satellite from the loaded TLE list.</li>
            <li><b>Set ground station:</b> Enter latitude, longitude and altitude.</li>
            <li><b>Set downlink:</b> Enter the expected satellite downlink frequency.</li>
            <li><b>Propagate:</b> Draw the satellite ground track on the map.</li>
            <li><b>Check pass:</b> Open Next Pass Prediction and check AOS, TCA and LOS.</li>
            <li><b>Start SDR:</b> Select backend, start SDR and observe RSSI/spectrum.</li>
            <li><b>Enable Doppler:</b> Start Doppler correction before or during the pass.</li>
            <li><b>Start Tracking:</b> Updates azimuth, elevation, range and live satellite marker.</li>
            <li><b>Enable Rotor:</b> Enable only when antenna hardware is ready.</li>
            <li><b>Mission Control:</b> Use it for automated pass workflow and recording.</li>
        </ol>

        <p><b>Recommended sequence:</b><br>
        TLE → Propagate → Pass Prediction → SDR → Doppler → Tracking → Rotor → Mission Control</p>
        """

        right = """
        <table width="100%" cellspacing="4">
            <tr><td><b>TLE</b></td><td>Loaded and selected</td></tr>
            <tr><td><b>Ground station</b></td><td>Correct latitude/longitude</td></tr>
            <tr><td><b>Map</b></td><td>Track visible</td></tr>
            <tr><td><b>Pass</b></td><td>AOS, TCA, LOS available</td></tr>
            <tr><td><b>SDR</b></td><td>Started when signal test is needed</td></tr>
            <tr><td><b>Doppler</b></td><td>Enabled during tracking</td></tr>
            <tr><td><b>Rotor</b></td><td>Enabled only when safe</td></tr>
        </table>

        <p><b>AOS:</b> Acquisition of Signal; satellite becomes visible.</p>
        <p><b>TCA:</b> Time of Closest Approach or highest pass point.</p>
        <p><b>LOS:</b> Loss of Signal; satellite leaves visibility.</p>
        <p><b>RSSI:</b> Approximate received signal strength.</p>
        <p><b>EL:</b> Elevation angle above horizon.</p>
        <p><b>AZ:</b> Antenna pointing azimuth.</p>
        """

        return self._page("Quick Start Workflow", left, "What to Check First", right)

    def _panels_page(self):
        left = """
        <p><b>TLE Data:</b> Load TLE file, paste TLE, select satellite, fetch NORAD TLE and check TLE age.</p>
        <p><b>Propagation Parameters:</b> Set time, duration, step size, ground station and downlink frequency.</p>
        <p><b>Map View:</b> Shows Street, Satellite and 3D orbit model with ground station and satellite path.</p>
        <p><b>SDR Control:</b> Select SDR backend, set frequency/sample rate, view spectrum and demodulate audio.</p>
        <p><b>Tracking / NTP:</b> Starts live tracking, NTP time sync and shows AZ, EL, range and range-rate.</p>
        <p><b>Rotor Control:</b> Moves real or simulated antenna rotor. Mission Control can apply safety limits.</p>
        """

        right = """
        <p><b>Street:</b> OpenStreetMap-based normal map.</p>
        <p><b>Satellite:</b> Satellite imagery layer.</p>
        <p><b>3D Model:</b> Canvas-based globe with orbit path.</p>

        <hr>

        <p><b>Center freq:</b> Main receive frequency.</p>
        <p><b>Sample rate:</b> SDR sample rate.</p>
        <p><b>Bandwidth:</b> Signal/audio bandwidth setting.</p>
        <p><b>Squelch:</b> Silences weak/no-signal audio.</p>
        <p><b>Save IQ:</b> Saves raw sample array.</p>
        <p><b>Save Audio:</b> Saves demodulated WAV audio.</p>

        <p>Keep Spectrum Window closed on slower PCs unless detailed spectrum monitoring is required.</p>
        """

        return self._page("Main Software Panels", left, "Map and SDR Controls", right)

    def _mission_page(self):
        left = """
        <p>Mission Control combines pass calculation, signal monitoring, rotor safety, checklist and recording.</p>

        <p><b>TLE:</b> TLE is missing or not ready.</p>
        <p><b>PASS:</b> Next visible pass is calculated.</p>
        <p><b>WAIT:</b> Mission is waiting for AOS.</p>
        <p><b>AOS:</b> Satellite becomes visible.</p>
        <p><b>TRACK:</b> Tracking, Doppler and rotor movement are active.</p>
        <p><b>TCA:</b> Closest/highest point of pass.</p>
        <p><b>LOS:</b> Satellite leaves visibility.</p>
        <p><b>DONE:</b> Mission is completed or stopped.</p>
        """

        right = """
        <p>When mission starts, a folder is created inside:</p>
        <p><code>Recordings/</code></p>

        <p><b>mission_log.txt:</b> Operator and mission events.</p>
        <p><b>pass_info.json:</b> AOS, TCA, LOS, score and ground station data.</p>
        <p><b>iq_samples.npy:</b> Raw SDR IQ samples if available.</p>
        <p><b>demod_audio.wav:</b> Demodulated audio if available.</p>

        <hr>

        <p><b>Excellent:</b> High elevation and longer duration.</p>
        <p><b>Good:</b> Useful pass for tracking.</p>
        <p><b>Weak:</b> Low elevation or short duration.</p>
        <p><b>Very Low:</b> Poor visibility.</p>
        """

        return self._page("Mission Control Workflow", left, "Mission Recording and Quality", right)

    def _safety_page(self):
        left = """
        <p><b>Rotor safety:</b></p>
        <ul>
            <li>Do not enable real rotor hardware until the antenna area is clear.</li>
            <li>Use azimuth and elevation limits before mission start.</li>
            <li>Use Emergency Stop if antenna movement is unexpected.</li>
            <li>When elevation is below horizon, rotor should park automatically.</li>
        </ul>

        <p><b>SDR safety:</b></p>
        <ul>
            <li>Check antenna connection before using real SDR.</li>
            <li>Use squelch to avoid loud noise during no-signal periods.</li>
            <li>Simulated SDR is only for testing GUI workflow.</li>
        </ul>
        """

        right = """
        <p><b>No map tiles:</b> Check internet connection.</p>
        <p><b>3D slow:</b> Use Street mode or reduce active windows on slower PCs.</p>
        <p><b>No audio:</b> Install sounddevice and start SDR.</p>
        <p><b>Audio noise:</b> Increase squelch threshold.</p>
        <p><b>No pass:</b> Check TLE, ground station and time.</p>
        <p><b>Rotor not moving:</b> Check rotor enable, serial port and safety limits.</p>

        <p>For smooth operation, keep unnecessary extra windows closed during Mission Control.</p>
        """

        return self._page("Safety Rules", left, "Troubleshooting", right)

    def _about_page(self):
        developer = "Er. Damodar Pokhrel, Abhiyan Jung Shah, Yubak Rawat"
        project = "Space Research Centre, Nepal Academy of Science and Technology (NAST) Ground Station"
        dev_email = "prabinpokharel7777@gmail.com, alokshah848@gmail.com"
        supervisor_name = "Er. Hari Ram Shrestha"
        supervisor_email = "haristha9@gmail.com"
        github = "https://github.com/prabin7777/nast_gs"

        left = f"""
        <p><b>Project:</b><br>{project}</p>
        <p><b>Developer:</b><br>{developer}</p>
        <p><b>Developer Email:</b><br>{dev_email}</p>
        <p><b>Supervisor:</b><br>{supervisor_name}</p>
        <p><b>Supervisor Email:</b><br>{supervisor_email}</p>
        <p><b>GitHub:</b><br>{github}</p>

        <p>This software is designed as a ground-station operator interface for satellite tracking,
        TLE propagation, SDR monitoring, Doppler correction, rotor control, pass prediction and mission workflow handling.</p>
        """

        right = """
        <ul>
            <li>TLE loading and satellite selection</li>
            <li>Street, Satellite and 3D orbit map</li>
            <li>Ground station marker and visibility reference</li>
            <li>Pass prediction table</li>
            <li>Mission Control workflow</li>
            <li>SDR spectrum and demod audio</li>
            <li>Doppler correction</li>
            <li>Rotor control and safety limits</li>
            <li>Camera monitor support</li>
            <li>Mission log and recording export</li>
        </ul>
        """

        return self._page("Project Information", left, "Major Features", right)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()

        self.current_theme = "dark"

        self._rotor_is_parked = False
        self._park_az = 100.0
        self._park_el = 90.0

        self._doppler_enabled = False
        self._rotor_enabled = False

        self.rotor_safety_enabled = False
        self.rotor_min_az = 0.0
        self.rotor_max_az = 360.0
        self.rotor_min_el = 0.0
        self.rotor_max_el = 90.0

        self._current_tle = None
        self._current_satellite_name = "Satellite"
        self._current_gs = (27.7000, 85.3200)
        self._downlink_hz = 145_800_000.0
        self._ntp_time = None
        self._ntp_offset = None  # timedelta: NTP time minus local clock
        self._ntp_signals = _NtpSignals(self)
        self._ntp_signals.done.connect(self._on_ntp_result)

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
            apply_soft_rounded_active_style(app)

        central = QtWidgets.QWidget()
        root_layout = QtWidgets.QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_header(), 0)

        # Main body layout:
        # Outer splitter: TLE panel width is draggable.
        # Inner splitter: SDR/right panel width is draggable.
        # Opaque resize is disabled to reduce QtWebEngine map paint-over while dragging.
        splitter_qss = self._splitter_style_for_theme()

        self.body_splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        self.body_splitter.setObjectName("BodySplitter")
        self.body_splitter.setChildrenCollapsible(False)
        self.body_splitter.setHandleWidth(7)
        self.body_splitter.setOpaqueResize(True)
        self.body_splitter.setStyleSheet(splitter_qss)

        self.tle_panel = TLEPanel()
        self.tle_panel.propagate_requested.connect(self.on_propagate)

        try:
            self.tle_panel.next_pass_requested.connect(self._open_pass_prediction_window)
        except Exception:
            pass

        left_scroll = QtWidgets.QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        left_scroll.setWidget(self.tle_panel)

        # TLE panel draggable limits: smaller than before, but still readable.
        left_scroll.setMinimumWidth(370)
        left_scroll.setMaximumWidth(450)
        left_scroll.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        self.map = MapWindow()

        try:
            self.map.set_theme(self.current_theme)
        except Exception:
            pass

        center_container = QtWidgets.QWidget()
        center_container.setMinimumWidth(420)
        center_container.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        center_layout = QtWidgets.QVBoxLayout(center_container)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        center_layout.addWidget(self.map.view, 1)

        right_panel = self._build_right_panel()

        # SDR/right panel draggable limits.
        right_panel.setMinimumWidth(360)
        right_panel.setMaximumWidth(460)
        right_panel.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        self.map_right_splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        self.map_right_splitter.setObjectName("MapRightSplitter")
        self.map_right_splitter.setChildrenCollapsible(False)
        self.map_right_splitter.setHandleWidth(7)
        self.map_right_splitter.setOpaqueResize(True)
        self.map_right_splitter.setStyleSheet(splitter_qss)

        self.map_right_splitter.addWidget(center_container)
        self.map_right_splitter.addWidget(right_panel)
        self.map_right_splitter.setStretchFactor(0, 1)
        self.map_right_splitter.setStretchFactor(1, 0)
        self.map_right_splitter.setSizes([790, 390])

        self.body_splitter.addWidget(left_scroll)
        self.body_splitter.addWidget(self.map_right_splitter)
        self.body_splitter.setStretchFactor(0, 0)
        self.body_splitter.setStretchFactor(1, 1)

        # Default TLE width is now smaller; user can drag it between 380 and 460.
        self.body_splitter.setSizes([390, 1190])

        root_layout.addWidget(self.body_splitter, 1)
        self._refresh_splitter_styles()

        self.setCentralWidget(central)

        self._tracking_timer = QtCore.QTimer(self)
        self._tracking_timer.setInterval(1000)
        self._tracking_timer.timeout.connect(self._on_tracking_tick)

        self.statusBar().showMessage("Ready")

        self._credit_lbl = QtWidgets.QLabel("Developed By Er. Damodar Pokhrel, Abhiyan Jung Shah, Yubak Rawat")
        self._credit_lbl.setObjectName("CreditLabel")
        self._credit_lbl.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter
        )
        self.statusBar().addPermanentWidget(self._credit_lbl)

        self._load_config_values()
        self._park_rotor(force=True)
        self._add_popout_buttons()

    def _add_popout_buttons(self):
        """Small pop-out button on each module: opens it in its own window."""
        from nast_gs.gui.popout import add_popout

        modules = [
            (getattr(self.tle_panel, "tle_box", None), "TLE Data"),
            (getattr(self.tle_panel, "prop_box", None), "Propagation Parameters"),
            (getattr(self.tle_panel, "pass_box", None), "Pass Prediction"),
            (getattr(self, "sdr_box", None), "SDR / Doppler Control"),
            (getattr(self, "tracking_box", None), "Tracking / NTP Control"),
            (getattr(self, "rotor_box", None), "Rotor Hardware Control"),
        ]

        self._popouts = {}

        for widget, title in modules:
            if widget is None:
                continue
            try:
                size = QtCore.QSize(560, 460) if title == "Pass Prediction" else None
                self._popouts[title] = add_popout(widget, title, size)
            except Exception:
                pass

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
        self.sdr_box = sdr_box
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
        self.start_doppler_btn.setProperty("activeWorkingButton", True)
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
        self.tracking_box = tracking_box
        tracking_box.setProperty("info_text", DEFAULT_INFO_TEXTS["Tracking / NTP Control"])

        tracking_layout = QtWidgets.QVBoxLayout(tracking_box)
        tracking_layout.setContentsMargins(7, 10, 7, 22)
        tracking_layout.setSpacing(5)

        self.track_btn = QtWidgets.QPushButton("Start Tracking")
        self.track_btn.setCheckable(True)
        self.track_btn.setProperty("activeWorkingButton", True)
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
        self.rotor_box = rotor_box
        rotor_box.setProperty("info_text", DEFAULT_INFO_TEXTS["Rotor Hardware Control"])

        rotor_layout = QtWidgets.QVBoxLayout(rotor_box)
        rotor_layout.setContentsMargins(7, 10, 7, 22)
        rotor_layout.setSpacing(6)

        self.rotor_btn = QtWidgets.QPushButton("Enable Rotor")
        self.rotor_btn.setCheckable(True)
        self.rotor_btn.setProperty("activeWorkingButton", True)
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

        if app is not None:
            app.setProperty("theme_name", self.current_theme)
            app.setProperty("current_theme", self.current_theme)

        apply_theme(app, self.current_theme)
        apply_soft_rounded_active_style(app)
        self._refresh_splitter_styles()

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
                if hasattr(self.mission_window, "refresh_theme_styles"):
                    self.mission_window.refresh_theme_styles(self.current_theme)
                else:
                    self.mission_window.update()
        except Exception:
            pass

        try:
            if self.pass_prediction_window is not None:
                if hasattr(self.pass_prediction_window, "refresh_theme_styles"):
                    self.pass_prediction_window.refresh_theme_styles(self.current_theme)
                else:
                    self.pass_prediction_window.update()
        except Exception:
            pass

        try:
            if hasattr(self, "tle_panel") and hasattr(self.tle_panel, "_force_tle_preview_default_size"):
                QtCore.QTimer.singleShot(0, self.tle_panel._force_tle_preview_default_size)
                QtCore.QTimer.singleShot(120, self.tle_panel._force_tle_preview_default_size)
                QtCore.QTimer.singleShot(300, self.tle_panel._force_tle_preview_default_size)
        except Exception:
            pass

        self.statusBar().showMessage(
            f"Theme changed to {self.current_theme.title()} Mode"
        )

    def _splitter_style_for_theme(self) -> str:
        if str(getattr(self, "current_theme", "dark")).lower() == "light":
            return """
            QSplitter#BodySplitter::handle,
            QSplitter#MapRightSplitter::handle {
                background-color: #D0D0D0;
                border: 0px solid transparent;
                border-radius: 3px;
                width: 7px;
            }

            QSplitter#BodySplitter::handle:hover,
            QSplitter#MapRightSplitter::handle:hover {
                background-color: #B8DFF0;
            }
            """

        return """
        QSplitter#BodySplitter::handle,
        QSplitter#MapRightSplitter::handle {
            background-color: #4A4A4A;
            border: 0px solid transparent;
            border-radius: 3px;
            width: 7px;
        }

        QSplitter#BodySplitter::handle:hover,
        QSplitter#MapRightSplitter::handle:hover {
            background-color: #6A6A6A;
        }
        """

    def _refresh_splitter_styles(self):
        try:
            qss = self._splitter_style_for_theme()

            if hasattr(self, "body_splitter"):
                self.body_splitter.setStyleSheet(qss)

            if hasattr(self, "map_right_splitter"):
                self.map_right_splitter.setStyleSheet(qss)
        except Exception:
            pass

    def _load_config_values(self):
        cfg = load_config() or {}

        # The app always starts with NAST (Satdobato, Lalitpur) as the ground
        # station; the TLE panel's defaults hold those coordinates. A different
        # station can still be typed in for the session.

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
                if hasattr(self.mission_window, "refresh_theme_styles"):
                    self.mission_window.refresh_theme_styles(self.current_theme)
            except Exception:
                pass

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

    def set_rotor_safety(
        self,
        enabled: bool,
        min_az: float = 0.0,
        max_az: float = 360.0,
        min_el: float = 0.0,
        max_el: float = 90.0,
    ):
        self.rotor_safety_enabled = bool(enabled)
        self.rotor_min_az = float(min_az)
        self.rotor_max_az = float(max_az)
        self.rotor_min_el = float(min_el)
        self.rotor_max_el = float(max_el)

    def _is_rotor_target_safe(self, az: float, el: float):
        if not self.rotor_safety_enabled:
            return True, ""

        safe_az = float(az)
        safe_el = float(el)

        if safe_az < self.rotor_min_az or safe_az > self.rotor_max_az:
            return False, "Rotor safety: azimuth outside limit"

        if safe_el < self.rotor_min_el or safe_el > self.rotor_max_el:
            return False, "Rotor safety: elevation outside limit"

        return True, ""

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

        ntp_now = self._ntp_now()
        if ntp_now is not None:
            start = ntp_now

        try:
            pts = propagate_tle(
                tle,
                start,
                minutes=opts["minutes"],
                step_s=opts["step_s"],
                gs_lat=opts["gs_lat"],
                gs_lon=opts["gs_lon"],
                gs_alt_m=opts.get("gs_alt", 0.0),
            )
        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Propagation Error",
                str(e),
            )
            return

        latlon = [(p["sublat"], p["sublon"]) for p in pts]

        try:
            self.map.set_track(self._current_satellite_name, latlon)
            self.map.set_ground_station(opts["gs_lat"], opts["gs_lon"])
        except Exception:
            pass

        self._current_tle = tle
        self._current_gs = (opts["gs_lat"], opts["gs_lon"])

        try:
            self.doppler_ctrl.center = self._downlink_hz
        except Exception:
            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)

        if self._doppler_enabled:
            # Doppler may have been enabled before a TLE existed; start tracking
            # now and apply an initial correction immediately.
            if not self._tracking_timer.isActive():
                self._tracking_timer.start()
            self._on_tracking_tick()
        else:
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

        gs_lat, gs_lon = self._current_gs
        now = datetime.utcnow()

        ntp_now = self._ntp_now()
        if ntp_now is not None:
            now = ntp_now

        try:
            st = current_state(self._current_tle, now, gs_lat, gs_lon)
        except Exception as e:
            self.statusBar().showMessage(f"Tracking update failed: {e}")
            return

        rr = st.get("range_rate_km_s", 0.0)

        try:
            self.doppler_ctrl.center = self._downlink_hz
        except Exception:
            self.doppler_ctrl = DopplerController(self.sdr, center_freq_hz=self._downlink_hz)

        try:
            tuned_hz = self.doppler_ctrl.apply_correction(rr)
        except Exception:
            tuned_hz = self._downlink_hz

        self._update_sdr_frequency_labels(tuned_hz)

        az = float(st.get("azdeg", 0.0))
        el = float(st.get("eldeg", 0.0))
        rng = float(st.get("range_km", 0.0))

        self.az_label.setText(f"AZ: {az:.2f}°")
        self.el_label.setText(f"EL: {el:.2f}°")
        self.range_label.setText(f"Range: {rng:.2f} km")
        self.rate_label.setText(f"Range rate: {rr:.4f} km/s")

        sublat = st.get("sublat", None)
        sublon = st.get("sublon", None)

        if sublat is not None and sublon is not None:
            try:
                self.map.set_satellite(self._current_satellite_name, sublat, sublon)
            except Exception:
                pass

        try:
            if self.sdr_panel and getattr(self.sdr_panel, "sdr", None) is not None:
                self.sdr_panel.apply_doppler(tuned_hz)
        except Exception:
            pass

        if self._rotor_enabled:
            try:
                if el <= 0.0:
                    self._park_rotor(force=False)
                    return

                is_safe, safety_message = self._is_rotor_target_safe(az, el)

                if not is_safe:
                    self.statusBar().showMessage(safety_message)
                    self._park_rotor(force=False)
                    return

                self._rotor_is_parked = False

                if getattr(self, "rotor_panel", None) and self.rotor_panel.has_rotor():
                    self.rotor_panel.set_rotor_angle(az, el)
                else:
                    self.rotor.set_az_el(az, el)

            except Exception as e:
                self.statusBar().showMessage(f"Rotor update failed: {e}")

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

    def _ntp_now(self):
        """Current UTC time corrected by the last NTP sync, or None.

        Uses the measured clock offset so tracking keeps advancing; the old code
        reused the single NTP timestamp, which froze the satellite in place.
        """
        if not self.use_ntp_chk.isChecked() or self._ntp_offset is None:
            return None
        return _dt.utcnow() + self._ntp_offset

    def _on_sync_ntp(self):
        # The network request runs on a worker thread so a slow or offline NTP
        # server can no longer freeze the window.
        if getattr(self, "_ntp_busy", False):
            return

        self._ntp_busy = True
        self.ntp_sync_btn.setEnabled(False)
        self.ntp_status_label.setText("NTP: syncing...")

        signals = self._ntp_signals

        def work():
            try:
                t = get_ntp_time()
                signals.done.emit(t, "")
            except Exception as e:
                signals.done.emit(None, str(e))

        threading.Thread(target=work, name="ntp-sync", daemon=True).start()

    def _on_ntp_result(self, t, error: str):
        self._ntp_busy = False

        try:
            self.ntp_sync_btn.setEnabled(True)
        except Exception:
            pass

        if t is None:
            self.ntp_status_label.setText("NTP: failed")
            self.statusBar().showMessage(f"NTP sync failed: {error}")
            return

        self._ntp_time = t
        self._ntp_offset = t.astimezone(_tz.utc).replace(tzinfo=None) - _dt.utcnow()
        self.ntp_status_label.setText(f"NTP: {t.isoformat()}")
        self.statusBar().showMessage(
            f"NTP sync successful (clock offset {self._ntp_offset.total_seconds():+.3f} s)"
        )

    def closeEvent(self, event: QtGui.QCloseEvent):
        try:
            if hasattr(self, "_tracking_timer"):
                self._tracking_timer.stop()
        except Exception:
            pass

        try:
            if getattr(self, "mission_window", None) is not None:
                if getattr(self.mission_window, "mission_running", False):
                    self.mission_window.stop_mission()
                self.mission_window.close()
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
            if getattr(self, "pass_prediction_window", None) is not None:
                self.pass_prediction_window.close()
        except Exception:
            pass

        event.accept()