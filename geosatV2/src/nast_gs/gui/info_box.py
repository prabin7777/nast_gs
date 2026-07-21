from __future__ import annotations

from PyQt6 import QtWidgets, QtCore


DEFAULT_INFO_TEXTS = {
    "TLE Data": (
        "TLE Data section:\n\n"
        "Load a TLE file, select a satellite, view its NORAD ID, "
        "fetch updated TLE data, and preview the selected satellite on the map."
    ),

    "Propagation Parameters": (
        "Propagation Parameters section:\n\n"
        "Set satellite downlink frequency, ground station latitude, longitude, altitude, "
        "propagation duration, and time step before plotting the orbit path."
    ),

    "Pass Preview": (
        "Pass Preview section:\n\n"
        "Shows upcoming satellite passes such as AOS, LOS, TCA, and maximum elevation."
    ),

    "Camera Control": (
        "Camera Control section:\n\n"
        "Connect to the camera, preview live footage, save snapshots, and record video."
    ),

    "Camera Connection": (
        "Camera Connection section:\n\n"
        "Configure camera source, IP camera login, stream path, and connection mode."
    ),

    "Recording": (
        "Recording section:\n\n"
        "Start or stop video recording and save footage into the Recording folder."
    ),

    "Status": (
        "Status section:\n\n"
        "Shows current connection state, recording state, error messages, and save locations."
    ),

    "Rotor Hardware Communication Control": (
        "Rotor Hardware Communication Control:\n\n"
        "Connect to the antenna rotor hardware through serial port, set baud rate, "
        "choose protocol, test movement, and park the antenna."
    ),

    "NTP Time Sync Interface": (
        "NTP Time Sync Interface:\n\n"
        "Synchronizes system tracking time with network time for more accurate satellite pointing."
    ),

    "Automated System Interlocks": (
        "Automated System Interlocks:\n\n"
        "Safety controls for tracking, Doppler updates, and rotor enable/disable actions."
    ),

    "Dedicated SDR Preview Window": (
        "Dedicated SDR Preview Window:\n\n"
        "Opens SDR controls in a separate window for multi-screen operation."
    ),

    "Dedicated NTP Time Sync Window": (
        "Dedicated NTP Time Sync Window:\n\n"
        "Opens NTP time sync controls in a separate window."
    ),

    "Live Telemetry Data Feed": (
        "Live Telemetry Data Feed:\n\n"
        "Shows live satellite azimuth, elevation, range, range-rate, and tuned SDR frequency."
    ),
}


class InfoIconLabel(QtWidgets.QLabel):
    def __init__(self, parent_box: QtWidgets.QGroupBox, info_text: str):
        super().__init__("i", parent_box)

        self.parent_box = parent_box
        self.info_text = str(info_text or "").strip()

        self.setFixedSize(17, 17)
        self.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.setCursor(QtCore.Qt.CursorShape.WhatsThisCursor)
        self.setToolTip(self.info_text)

        self.setStyleSheet(
            """
            QLabel {
                background-color: #111111;
                color: #FFFFFF;
                border: 1px solid #777777;
                border-radius: 8px;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 8pt;
                font-weight: bold;
            }

            QLabel:hover {
                background-color: #3A3A3A;
                border: 1px solid #AAAAAA;
            }
            """
        )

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
        y = max(0, self.parent_box.height() - self.height() - margin)

        self.move(x, y)
        self.raise_()


def add_info_icons(root_widget: QtWidgets.QWidget):
    if root_widget is None:
        return

    group_boxes = root_widget.findChildren(QtWidgets.QGroupBox)

    for box in group_boxes:
        if box.property("_info_icon_added"):
            continue

        title = str(box.title() or "").strip()

        if not title:
            continue

        custom_info = box.property("info_text")

        if custom_info:
            info_text = str(custom_info)
        else:
            info_text = DEFAULT_INFO_TEXTS.get(
                title,
                f"{title}:\n\nThis section contains controls and information related to {title.lower()}."
            )

        icon = InfoIconLabel(box, info_text)

        box._info_icon_label = icon
        box.setProperty("_info_icon_added", True)