from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from typing import Optional

try:
    import serial
    from serial.tools import list_ports
except Exception:
    serial = None
    list_ports = None


def _is_light_theme() -> bool:
    app = QtWidgets.QApplication.instance()

    if app is None:
        return False

    return str(app.property("theme_name") or "dark").lower() == "light"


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


class SimpleTickCheckBox(QtWidgets.QCheckBox):
    def __init__(self, text: str = "", parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(text, parent)

        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(18)

    def paintEvent(self, event):
        light = _is_light_theme()

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        box_size = 12
        box_x = 1
        box_y = int((self.height() - box_size) / 2)

        box_rect = QtCore.QRect(box_x, box_y, box_size, box_size)

        if light:
            border_color = QtGui.QColor("#888888")
            fill_color = QtGui.QColor("#FFFFFF")
            text_color = QtGui.QColor("#111111")
            tick_color = QtGui.QColor("#111111")
            disabled_text = QtGui.QColor("#888888")
        else:
            border_color = QtGui.QColor("#666666")
            fill_color = QtGui.QColor("#111111")
            text_color = QtGui.QColor("#FFFFFF")
            tick_color = QtGui.QColor("#FFFFFF")
            disabled_text = QtGui.QColor("#777777")

        if not self.isEnabled():
            text_color = disabled_text

        painter.setPen(QtGui.QPen(border_color, 1))
        painter.setBrush(fill_color)
        painter.drawRect(box_rect)

        if self.isChecked():
            painter.setPen(
                QtGui.QPen(
                    tick_color,
                    2,
                    QtCore.Qt.PenStyle.SolidLine,
                    QtCore.Qt.PenCapStyle.RoundCap,
                    QtCore.Qt.PenJoinStyle.RoundJoin,
                )
            )

            tick_path = QtGui.QPainterPath()
            tick_path.moveTo(box_x + 2.5, box_y + 6.5)
            tick_path.lineTo(box_x + 5.0, box_y + 9.0)
            tick_path.lineTo(box_x + 10.0, box_y + 3.0)

            painter.drawPath(tick_path)

        painter.setPen(text_color)

        text_x = box_x + box_size + 6
        font_metrics = painter.fontMetrics()
        text_y = int((self.height() + font_metrics.ascent() - font_metrics.descent()) / 2)

        painter.drawText(text_x, text_y, self.text())

        painter.end()

    def sizeHint(self):
        font_metrics = self.fontMetrics()

        width = 1 + 12 + 6 + font_metrics.horizontalAdvance(self.text()) + 4
        height = max(18, font_metrics.height() + 4)

        return QtCore.QSize(width, height)


class RotorPanel(QtWidgets.QWidget):
    def __init__(self, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)

        self._ser = None
        self._connected = False
        self._last_az = 0.0
        self._last_el = 0.0

        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        panel = QtWidgets.QGroupBox("Rotor Serial Settings")
        panel.setProperty(
            "info_text",
            "Rotor Serial Settings:\n\n"
            "Select serial COM port, baud rate, rotor protocol, and command template. "
            "Use Connect to open the rotor serial link. Test Move sends AZ=180 EL=45. "
            "Park Rotor sends AZ=100 EL=90."
        )

        panel_layout = QtWidgets.QGridLayout(panel)
        panel_layout.setContentsMargins(7, 9, 7, 22)
        panel_layout.setHorizontalSpacing(5)
        panel_layout.setVerticalSpacing(5)
        panel_layout.setColumnStretch(0, 0)
        panel_layout.setColumnStretch(1, 1)

        row = 0

        self.port_combo = QtWidgets.QComboBox()
        self.port_combo.setMinimumHeight(20)

        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.refresh_btn.setFixedHeight(22)
        self.refresh_btn.clicked.connect(self._refresh_ports)

        port_label = QtWidgets.QLabel("Port:")
        port_label.setFixedWidth(72)

        panel_layout.addWidget(port_label, row, 0)

        port_row_widget = QtWidgets.QWidget()
        port_row_layout = QtWidgets.QHBoxLayout(port_row_widget)
        port_row_layout.setContentsMargins(0, 0, 0, 0)
        port_row_layout.setSpacing(4)
        port_row_layout.addWidget(self.port_combo, 1)
        port_row_layout.addWidget(self.refresh_btn, 0)

        panel_layout.addWidget(port_row_widget, row, 1)
        row += 1

        self.baud_combo = QtWidgets.QComboBox()
        self.baud_combo.addItems(
            [
                "1200",
                "2400",
                "4800",
                "9600",
                "19200",
                "38400",
                "57600",
                "115200",
            ]
        )
        self.baud_combo.setCurrentText("4800")

        baud_label = QtWidgets.QLabel("Baud:")
        baud_label.setFixedWidth(72)

        panel_layout.addWidget(baud_label, row, 0)
        panel_layout.addWidget(self.baud_combo, row, 1)
        row += 1

        self.protocol_combo = QtWidgets.QComboBox()
        self.protocol_combo.addItems(["Prosistel", "EasyComm II", "Custom"])
        self.protocol_combo.setCurrentText("Prosistel")
        self.protocol_combo.currentTextChanged.connect(self._on_protocol_changed)

        protocol_label = QtWidgets.QLabel("Protocol:")
        protocol_label.setFixedWidth(72)

        panel_layout.addWidget(protocol_label, row, 0)
        panel_layout.addWidget(self.protocol_combo, row, 1)
        row += 1

        self.cmd_template_edit = QtWidgets.QLineEdit("P AZ{az:03.0f} EL{el:03.0f}")
        self.cmd_template_edit.setMinimumHeight(20)

        cmd_label = QtWidgets.QLabel("Command:")
        cmd_label.setFixedWidth(72)

        panel_layout.addWidget(cmd_label, row, 0)
        panel_layout.addWidget(self.cmd_template_edit, row, 1)
        row += 1

        self.binary_chk = SimpleTickCheckBox("Prosistel binary packet")
        panel_layout.addWidget(self.binary_chk, row, 0, 1, 2)
        row += 1

        self.connect_btn = QtWidgets.QPushButton("Connect")
        self.connect_btn.setCheckable(True)
        self.connect_btn.setFixedHeight(22)
        self.connect_btn.toggled.connect(self._on_connect_toggled)

        panel_layout.addWidget(self.connect_btn, row, 0, 1, 2)
        row += 1

        self.test_btn = QtWidgets.QPushButton("Test Move  AZ=180  EL=45")
        self.test_btn.setFixedHeight(22)
        self.test_btn.clicked.connect(self._on_test_move)

        panel_layout.addWidget(self.test_btn, row, 0, 1, 2)
        row += 1

        self.park_btn = QtWidgets.QPushButton("Park Rotor  AZ=100  EL=90")
        self.park_btn.setFixedHeight(22)
        self.park_btn.clicked.connect(self._on_park)

        panel_layout.addWidget(self.park_btn, row, 0, 1, 2)
        row += 1

        main_layout.addWidget(panel)

        add_info_icon(
            panel,
            panel.property("info_text"),
        )

        self._refresh_ports()
        self._on_protocol_changed(self.protocol_combo.currentText())

    def _refresh_ports(self):
        current = self.port_combo.currentText()
        self.port_combo.clear()

        ports = []

        if list_ports is not None:
            try:
                ports = list(list_ports.comports())
            except Exception:
                ports = []

        if ports:
            for p in ports:
                self.port_combo.addItem(p.device)

            if current:
                idx = self.port_combo.findText(current)

                if idx >= 0:
                    self.port_combo.setCurrentIndex(idx)

        else:
            self.port_combo.addItem("No ports found")

    def _on_protocol_changed(self, text: str):
        t = (text or "").strip()

        if t == "Prosistel":
            self.cmd_template_edit.setText("P AZ{az:03.0f} EL{el:03.0f}")
            self.binary_chk.setEnabled(True)

        elif t == "EasyComm II":
            self.cmd_template_edit.setText("AZ{az:03.1f} EL{el:03.1f}")
            self.binary_chk.setChecked(False)
            self.binary_chk.setEnabled(False)

        else:
            self.binary_chk.setChecked(False)
            self.binary_chk.setEnabled(True)

    def _on_connect_toggled(self, checked: bool):
        if checked:
            ok = self._connect_serial()

            if ok:
                self.connect_btn.setText("Disconnect")
            else:
                self.connect_btn.blockSignals(True)
                self.connect_btn.setChecked(False)
                self.connect_btn.blockSignals(False)
                self.connect_btn.setText("Connect")

        else:
            self._disconnect_serial()
            self.connect_btn.setText("Connect")

    def _connect_serial(self) -> bool:
        if serial is None:
            QtWidgets.QMessageBox.warning(
                self,
                "Serial Error",
                "pyserial is not installed.\n\nInstall it with:\npip install pyserial",
            )
            return False

        port = self.port_combo.currentText().strip()

        if not port or port == "No ports found":
            QtWidgets.QMessageBox.warning(
                self,
                "Serial Error",
                "No valid serial port selected.",
            )
            return False

        baud = int(self.baud_combo.currentText())

        try:
            self._ser = serial.Serial(port=port, baudrate=baud, timeout=0.25)
            self._connected = True
            return True

        except Exception as e:
            self._ser = None
            self._connected = False

            QtWidgets.QMessageBox.warning(
                self,
                "Serial Error",
                f"Unable to open serial port:\n{e}",
            )
            return False

    def _disconnect_serial(self):
        try:
            if self._ser is not None:
                self._ser.close()
        except Exception:
            pass

        self._ser = None
        self._connected = False

    def has_rotor(self) -> bool:
        return self._connected and self._ser is not None

    def set_rotor_angle(self, az: float, el: float):
        self._last_az = float(az)
        self._last_el = float(el)

        if not self.has_rotor():
            return

        try:
            if self.binary_chk.isChecked() and self.protocol_combo.currentText() == "Prosistel":
                self._send_binary_packet(self._last_az, self._last_el)
            else:
                self._send_text_command(self._last_az, self._last_el)

        except Exception:
            pass

    def _send_text_command(self, az: float, el: float):
        template = self.cmd_template_edit.text().strip()

        if not template:
            return

        try:
            cmd = template.format(az=float(az), el=float(el))
        except Exception:
            cmd = f"P AZ{az:03.0f} EL{el:03.0f}"

        if not cmd.endswith("\n"):
            cmd += "\n"

        self._write_bytes(cmd.encode("ascii", errors="ignore"))

    def _send_binary_packet(self, az: float, el: float):
        az_i = max(0, min(360, int(round(az))))
        el_i = max(0, min(180, int(round(el))))

        payload = bytearray(16)

        payload[0] = 0x57
        payload[1] = 0x00
        payload[2] = az_i & 0xFF
        payload[3] = (az_i >> 8) & 0xFF
        payload[4] = el_i & 0xFF
        payload[5] = (el_i >> 8) & 0xFF

        checksum = sum(payload[:15]) & 0xFF
        payload[15] = checksum

        self._write_bytes(bytes(payload))

    def _write_bytes(self, data: bytes):
        if not self.has_rotor():
            return

        try:
            self._ser.write(data)
            self._ser.flush()

        except Exception:
            self._disconnect_serial()

            self.connect_btn.blockSignals(True)
            self.connect_btn.setChecked(False)
            self.connect_btn.blockSignals(False)
            self.connect_btn.setText("Connect")

    def _on_test_move(self):
        self.set_rotor_angle(180.0, 45.0)

    def _on_park(self):
        self.set_rotor_angle(100.0, 90.0)

    def close_panel(self):
        self._disconnect_serial()