from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from typing import Optional
from pathlib import Path
from datetime import datetime
import urllib.parse
import json
import os
import base64
import time

try:
    import cv2
except Exception:
    cv2 = None


def _is_light_theme() -> bool:
    app = QtWidgets.QApplication.instance()

    if app is None:
        return False

    return str(app.property("theme_name") or "dark").lower() == "light"


def _camera_settings_path() -> Path:
    folder = Path.home() / ".nast_gs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "camera_login.json"


def _recording_folder() -> Path:
    folder = Path.cwd() / "Recording"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _snapshot_folder() -> Path:
    folder = Path.cwd() / "Snapshot"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _encode_password(password: str) -> str:
    if not password:
        return ""

    return base64.b64encode(password.encode("utf-8")).decode("ascii")


def _decode_password(encoded: str) -> str:
    if not encoded:
        return ""

    try:
        return base64.b64decode(encoded.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def _build_camera_source(login_data: dict):
    source = login_data.get("source_type", "USB / Laptop Camera")

    if source == "USB / Laptop Camera":
        return int(login_data.get("usb_camera_index", 0))

    if source == "Custom Stream URL":
        url = str(login_data.get("custom_url", "")).strip()

        if not url:
            raise RuntimeError("Full stream URL is missing.")

        return url

    ip = str(login_data.get("ip_address", "")).strip()
    username = str(login_data.get("username", "")).strip()
    password = _decode_password(str(login_data.get("password_encoded", "")))
    port = int(login_data.get("port", 554))
    path = str(login_data.get("stream_path", "/Streaming/Channels/101")).strip()

    if not ip:
        raise RuntimeError("Camera IP address is missing.")

    if not path.startswith("/"):
        path = "/" + path

    user_part = ""

    if username:
        safe_user = urllib.parse.quote(username, safe="")
        safe_pass = urllib.parse.quote(password, safe="")
        user_part = f"{safe_user}:{safe_pass}@"

    if source == "IP Camera - RTSP":
        return f"rtsp://{user_part}{ip}:{port}{path}"

    if source == "IP Camera - HTTP/MJPEG":
        return f"http://{user_part}{ip}:{port}{path}"

    raise RuntimeError("Unknown camera type selected.")


def _quality_settings(login_data: dict):
    quality = login_data.get("preview_mode", "Fast preview - low CPU")

    if quality == "Fast preview - low CPU":
        return 640, 360, 6.0

    if quality == "Medium preview":
        return 854, 480, 10.0

    return 1280, 720, 12.0


def _box_label_style() -> str:
    if _is_light_theme():
        return """
            QLabel {
                background-color: #FFFFFF;
                color: #111111;
                border: 1px solid #C8C8C8;
                border-radius: 2px;
                padding: 5px;
                font-size: 8pt;
            }
        """

    return """
        QLabel {
            background-color: #101010;
            color: #FFFFFF;
            border: 1px solid #3A3A3A;
            border-radius: 2px;
            padding: 5px;
            font-size: 8pt;
        }
    """


def _video_label_style() -> str:
    if _is_light_theme():
        return """
            QLabel {
                background-color: #FFFFFF;
                color: #555555;
                border: 1px solid #C8C8C8;
                border-radius: 2px;
                font-size: 9pt;
            }
        """

    return """
        QLabel {
            background-color: #101010;
            color: #BBBBBB;
            border: 1px solid #3A3A3A;
            border-radius: 2px;
            font-size: 9pt;
        }
    """


class CameraLoginDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, login_data: Optional[dict] = None):
        super().__init__(parent)

        self.setWindowTitle("Camera Login Settings")
        self.setModal(True)
        self.resize(500, 340)

        login_data = login_data or {}

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        title = QtWidgets.QLabel("Camera Login Settings")
        font = title.font()
        font.setPointSize(10)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        form_box = QtWidgets.QGroupBox("Private Camera Login")
        form_layout = QtWidgets.QFormLayout(form_box)
        form_layout.setContentsMargins(8, 10, 8, 8)
        form_layout.setSpacing(5)
        form_layout.setFieldGrowthPolicy(
            QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
        )

        self.source_combo = QtWidgets.QComboBox()
        self.source_combo.addItems(
            [
                "USB / Laptop Camera",
                "IP Camera - RTSP",
                "IP Camera - HTTP/MJPEG",
                "Custom Stream URL",
            ]
        )
        self.source_combo.currentTextChanged.connect(self._on_source_changed)

        self.camera_index_spin = QtWidgets.QSpinBox()
        self.camera_index_spin.setRange(0, 10)
        self.camera_index_spin.setValue(0)

        self.ip_edit = QtWidgets.QLineEdit()
        self.ip_edit.setPlaceholderText("Example: 192.168.1.64")

        self.username_edit = QtWidgets.QLineEdit()
        self.username_edit.setPlaceholderText("Camera ID / username")

        self.password_edit = QtWidgets.QLineEdit()
        self.password_edit.setPlaceholderText("Camera password")
        self.password_edit.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)

        self.port_spin = QtWidgets.QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(554)

        self.path_edit = QtWidgets.QLineEdit()
        self.path_edit.setText("/Streaming/Channels/101")

        self.custom_url_edit = QtWidgets.QLineEdit()
        self.custom_url_edit.setPlaceholderText("rtsp://user:pass@192.168.1.64:554/stream")

        self.quality_combo = QtWidgets.QComboBox()
        self.quality_combo.addItems(
            [
                "Fast preview - low CPU",
                "Medium preview",
                "HD preview - more CPU",
            ]
        )

        self.remember_login_chk = QtWidgets.QCheckBox("Save this login on this computer")
        self.remember_login_chk.setChecked(True)

        self.usb_label = QtWidgets.QLabel("USB camera:")
        self.ip_label = QtWidgets.QLabel("IP address:")
        self.username_label = QtWidgets.QLabel("ID / Username:")
        self.password_label = QtWidgets.QLabel("Password:")
        self.port_label = QtWidgets.QLabel("Port:")
        self.path_label = QtWidgets.QLabel("Stream path:")
        self.custom_label = QtWidgets.QLabel("Full URL:")

        form_layout.addRow("Camera type:", self.source_combo)
        form_layout.addRow(self.usb_label, self.camera_index_spin)
        form_layout.addRow(self.ip_label, self.ip_edit)
        form_layout.addRow(self.username_label, self.username_edit)
        form_layout.addRow(self.password_label, self.password_edit)
        form_layout.addRow(self.port_label, self.port_spin)
        form_layout.addRow(self.path_label, self.path_edit)
        form_layout.addRow(self.custom_label, self.custom_url_edit)
        form_layout.addRow("Preview mode:", self.quality_combo)
        form_layout.addRow("", self.remember_login_chk)

        layout.addWidget(form_box)

        note = QtWidgets.QLabel(
            "ID and password are hidden from the main camera screen. "
            "Use Fast preview if your PC becomes slow."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QtWidgets.QDialogButtonBox()
        buttons.addButton("Save Login", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Cancel", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

        self._apply_login_data(login_data)
        self._on_source_changed(self.source_combo.currentText())

    def _on_source_changed(self, source: str):
        is_usb = source == "USB / Laptop Camera"
        is_custom = source == "Custom Stream URL"
        is_ip = source in ("IP Camera - RTSP", "IP Camera - HTTP/MJPEG")

        self.usb_label.setVisible(is_usb)
        self.camera_index_spin.setVisible(is_usb)

        for widget in [
            self.ip_label,
            self.ip_edit,
            self.username_label,
            self.username_edit,
            self.password_label,
            self.password_edit,
            self.port_label,
            self.port_spin,
            self.path_label,
            self.path_edit,
        ]:
            widget.setVisible(is_ip)

        self.custom_label.setVisible(is_custom)
        self.custom_url_edit.setVisible(is_custom)

        if source == "IP Camera - RTSP":
            self.port_spin.setValue(554)

            if not self.path_edit.text().strip():
                self.path_edit.setText("/Streaming/Channels/101")

        elif source == "IP Camera - HTTP/MJPEG":
            self.port_spin.setValue(80)

            if not self.path_edit.text().strip():
                self.path_edit.setText("/video")

    def _apply_login_data(self, data: dict):
        source_type = data.get("source_type", "USB / Laptop Camera")
        idx = self.source_combo.findText(source_type)

        if idx >= 0:
            self.source_combo.setCurrentIndex(idx)

        self.camera_index_spin.setValue(int(data.get("usb_camera_index", 0)))
        self.ip_edit.setText(str(data.get("ip_address", "")))
        self.username_edit.setText(str(data.get("username", "")))
        self.password_edit.setText(_decode_password(str(data.get("password_encoded", ""))))
        self.port_spin.setValue(int(data.get("port", 554)))
        self.path_edit.setText(str(data.get("stream_path", "/Streaming/Channels/101")))
        self.custom_url_edit.setText(str(data.get("custom_url", "")))

        preview_mode = str(data.get("preview_mode", "Fast preview - low CPU"))
        qidx = self.quality_combo.findText(preview_mode)

        if qidx >= 0:
            self.quality_combo.setCurrentIndex(qidx)

        self.remember_login_chk.setChecked(bool(data.get("remember_login", True)))

    def get_login_data(self) -> dict:
        return {
            "source_type": self.source_combo.currentText(),
            "usb_camera_index": int(self.camera_index_spin.value()),
            "ip_address": self.ip_edit.text().strip(),
            "username": self.username_edit.text().strip(),
            "password_encoded": _encode_password(self.password_edit.text()),
            "port": int(self.port_spin.value()),
            "stream_path": self.path_edit.text().strip(),
            "custom_url": self.custom_url_edit.text().strip(),
            "preview_mode": self.quality_combo.currentText(),
            "remember_login": self.remember_login_chk.isChecked(),
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }


class CameraWorker(QtCore.QObject):
    frame_ready = QtCore.pyqtSignal(QtGui.QImage)
    status = QtCore.pyqtSignal(str)
    connected = QtCore.pyqtSignal()
    disconnected = QtCore.pyqtSignal()
    recording_status = QtCore.pyqtSignal(str)
    finished = QtCore.pyqtSignal()

    def __init__(self, login_data: dict, recording_dir: Path, snapshot_dir: Path):
        super().__init__()

        self.login_data = dict(login_data or {})
        self.recording_dir = recording_dir
        self.snapshot_dir = snapshot_dir

        self._running = False
        self._recording = False
        self._snapshot_requested = False
        self._stop_record_requested = False

        self.cap = None
        self.writer = None
        self.recording_path = None

        self.preview_width, self.preview_height, self.preview_fps = _quality_settings(
            self.login_data
        )

    def request_stop(self):
        self._running = False

    def request_snapshot(self):
        self._snapshot_requested = True

    def request_start_recording(self):
        self._recording = True
        self._stop_record_requested = False

    def request_stop_recording(self):
        self._stop_record_requested = True

    def run(self):
        if cv2 is None:
            self.status.emit("Status: OpenCV missing. Install opencv-python.")
            self.finished.emit()
            return

        self._running = True

        try:
            source = _build_camera_source(self.login_data)

            self.status.emit("Status: Connecting to camera...")

            if isinstance(source, int):
                self.cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)

                if not self.cap.isOpened():
                    self.cap.release()
                    self.cap = cv2.VideoCapture(source)

            else:
                os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
                    "rtsp_transport;tcp|stimeout;5000000|max_delay;500000"
                )

                self.cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)

                if not self.cap.isOpened():
                    self.cap.release()
                    self.cap = cv2.VideoCapture(source)

            if not self.cap or not self.cap.isOpened():
                self.status.emit("Status: Camera connection failed.")
                self.finished.emit()
                return

            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.preview_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.preview_height)
            self.cap.set(cv2.CAP_PROP_FPS, self.preview_fps)

            try:
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass

            self.status.emit("Status: Camera connected")
            self.connected.emit()

            frame_interval = 1.0 / max(1.0, float(self.preview_fps))
            last_emit = 0.0

            while self._running:
                ok, frame = self.cap.read()

                if not ok or frame is None:
                    self.status.emit("Status: Camera frame not received")
                    time.sleep(0.15)
                    continue

                frame = cv2.resize(
                    frame,
                    (int(self.preview_width), int(self.preview_height)),
                    interpolation=cv2.INTER_AREA,
                )

                if self._snapshot_requested:
                    self._snapshot_requested = False
                    self._save_snapshot(frame)

                if self._recording:
                    self._write_recording(frame)

                if self._stop_record_requested:
                    self._stop_record_requested = False
                    self._stop_writer()

                now = time.time()

                if now - last_emit >= frame_interval:
                    last_emit = now
                    q_img = self._frame_to_qimage(frame)
                    self.frame_ready.emit(q_img)

                time.sleep(0.005)

        except Exception as e:
            self.status.emit(f"Status: Camera error: {e}")

        finally:
            self._stop_writer()

            try:
                if self.cap is not None:
                    self.cap.release()
            except Exception:
                pass

            self.cap = None

            self.disconnected.emit()
            self.finished.emit()

    def _frame_to_qimage(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w

        q_img = QtGui.QImage(
            rgb.data,
            w,
            h,
            bytes_per_line,
            QtGui.QImage.Format.Format_RGB888,
        ).copy()

        return q_img

    def _save_snapshot(self, frame):
        try:
            filename = f"snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            path = self.snapshot_dir / filename
            cv2.imwrite(str(path), frame)
            self.status.emit(f"Status: Snapshot saved\n{path}")
        except Exception as e:
            self.status.emit(f"Status: Snapshot error: {e}")

    def _write_recording(self, frame):
        try:
            if self.writer is None:
                filename = f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
                self.recording_path = self.recording_dir / filename

                h, w = frame.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")

                self.writer = cv2.VideoWriter(
                    str(self.recording_path),
                    fourcc,
                    float(self.preview_fps),
                    (int(w), int(h)),
                )

                if not self.writer.isOpened():
                    filename = f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.avi"
                    self.recording_path = self.recording_dir / filename
                    fourcc = cv2.VideoWriter_fourcc(*"XVID")

                    self.writer = cv2.VideoWriter(
                        str(self.recording_path),
                        fourcc,
                        float(self.preview_fps),
                        (int(w), int(h)),
                    )

                if not self.writer.isOpened():
                    self.writer = None
                    self._recording = False
                    self.recording_status.emit("Recording: Failed to start")
                    return

                self.recording_status.emit(f"Recording: ON\nSaving to: {self.recording_path}")

            self.writer.write(frame)

        except Exception as e:
            self.recording_status.emit(f"Recording error: {e}")
            self._stop_writer()

    def _stop_writer(self):
        if self.writer is not None:
            try:
                self.writer.release()
            except Exception:
                pass

            saved_path = self.recording_path
            self.writer = None
            self.recording_path = None
            self._recording = False

            if saved_path:
                self.recording_status.emit(f"Recording: Saved\n{saved_path}")
            else:
                self.recording_status.emit("Recording: Off")


class CameraPanel(QtWidgets.QWidget):
    angle_estimated = QtCore.pyqtSignal(float, float)

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)

        self.recording_dir = _recording_folder()
        self.snapshot_dir = _snapshot_folder()

        self.login_data = {}
        self.camera_thread = None
        self.camera_worker = None
        self.camera_running = False

        self._build_ui()
        self._load_saved_login()
        self._update_login_status()
        self.refresh_theme_styles()

    def _build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(5)

        title = QtWidgets.QLabel("Camera Monitor")
        title_font = title.font()
        title_font.setPointSize(10)
        title_font.setBold(True)
        title.setFont(title_font)
        main_layout.addWidget(title)

        control_box = QtWidgets.QGroupBox("Camera Control")
        control_layout = QtWidgets.QVBoxLayout(control_box)
        control_layout.setContentsMargins(8, 10, 8, 8)
        control_layout.setSpacing(5)

        self.login_status_label = QtWidgets.QLabel("Login: Not configured")
        self.login_status_label.setWordWrap(True)

        button_grid = QtWidgets.QGridLayout()
        button_grid.setHorizontalSpacing(5)
        button_grid.setVerticalSpacing(5)

        self.login_btn = QtWidgets.QPushButton("Camera Login Settings")
        self.login_btn.clicked.connect(self.open_login_dialog)

        self.connect_btn = QtWidgets.QPushButton("Connect")
        self.connect_btn.clicked.connect(self.start_camera)

        self.disconnect_btn = QtWidgets.QPushButton("Disconnect")
        self.disconnect_btn.clicked.connect(self.stop_camera)
        self.disconnect_btn.setEnabled(False)

        self.snapshot_btn = QtWidgets.QPushButton("Save Snapshot")
        self.snapshot_btn.clicked.connect(self.save_snapshot)
        self.snapshot_btn.setEnabled(False)

        self.record_btn = QtWidgets.QPushButton("Start Recording")
        self.record_btn.clicked.connect(self.start_recording)
        self.record_btn.setEnabled(False)

        self.stop_record_btn = QtWidgets.QPushButton("Stop Recording")
        self.stop_record_btn.clicked.connect(self.stop_recording)
        self.stop_record_btn.setEnabled(False)

        self.open_recording_btn = QtWidgets.QPushButton("Open Recording Folder")
        self.open_recording_btn.clicked.connect(lambda: self._open_folder(self.recording_dir))

        self.open_snapshot_btn = QtWidgets.QPushButton("Open Snapshot Folder")
        self.open_snapshot_btn.clicked.connect(lambda: self._open_folder(self.snapshot_dir))

        self.forget_btn = QtWidgets.QPushButton("Forget Saved Login")
        self.forget_btn.clicked.connect(self._forget_saved_login)

        for button in [
            self.login_btn,
            self.connect_btn,
            self.disconnect_btn,
            self.snapshot_btn,
            self.record_btn,
            self.stop_record_btn,
            self.open_recording_btn,
            self.open_snapshot_btn,
            self.forget_btn,
        ]:
            button.setFixedHeight(22)

        button_grid.addWidget(self.login_btn, 0, 0)
        button_grid.addWidget(self.connect_btn, 0, 1)
        button_grid.addWidget(self.disconnect_btn, 1, 0)
        button_grid.addWidget(self.snapshot_btn, 1, 1)
        button_grid.addWidget(self.record_btn, 2, 0)
        button_grid.addWidget(self.stop_record_btn, 2, 1)
        button_grid.addWidget(self.open_recording_btn, 3, 0)
        button_grid.addWidget(self.open_snapshot_btn, 3, 1)
        button_grid.addWidget(self.forget_btn, 4, 0, 1, 2)

        control_layout.addWidget(self.login_status_label)
        control_layout.addLayout(button_grid)

        main_layout.addWidget(control_box, 0)

        self.video_label = QtWidgets.QLabel("No camera connected")
        self.video_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(360, 220)
        main_layout.addWidget(self.video_label, 1)

        status_box = QtWidgets.QGroupBox("Status")
        status_layout = QtWidgets.QVBoxLayout(status_box)
        status_layout.setContentsMargins(8, 10, 8, 8)
        status_layout.setSpacing(5)

        self.record_status_label = QtWidgets.QLabel("Recording: Off")
        self.record_status_label.setWordWrap(True)

        self.status_label = QtWidgets.QLabel(
            f"Status: Waiting for camera\n"
            f"Recording folder: {self.recording_dir}\n"
            f"Snapshot folder: {self.snapshot_dir}"
        )
        self.status_label.setWordWrap(True)

        status_layout.addWidget(self.record_status_label)
        status_layout.addWidget(self.status_label)

        main_layout.addWidget(status_box, 0)

    def refresh_theme_styles(self):
        try:
            box_style = _box_label_style()
            video_style = _video_label_style()

            self.login_status_label.setStyleSheet(box_style)
            self.record_status_label.setStyleSheet(box_style)
            self.status_label.setStyleSheet(box_style)
            self.video_label.setStyleSheet(video_style)
        except Exception:
            pass

    def open_login_dialog(self):
        dialog = CameraLoginDialog(self, self.login_data)

        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.login_data = dialog.get_login_data()
            self._update_login_status()

            if self.login_data.get("remember_login", True):
                self._save_login_info()

    def _update_login_status(self):
        source_type = self.login_data.get("source_type", "USB / Laptop Camera")

        if source_type == "USB / Laptop Camera":
            cam_no = self.login_data.get("usb_camera_index", 0)
            self.login_status_label.setText(f"Login: USB camera {cam_no}")

        elif source_type == "Custom Stream URL":
            self.login_status_label.setText("Login: Custom stream configured. Credentials hidden.")

        else:
            self.login_status_label.setText(
                f"Login: {source_type} configured. Credentials hidden."
            )

    def start_camera(self):
        if cv2 is None:
            QtWidgets.QMessageBox.warning(
                self,
                "OpenCV Missing",
                "OpenCV is required.\n\nInstall it using:\n\npip install opencv-python",
            )
            return

        if self.camera_running:
            return

        self.video_label.setText("Connecting camera...")
        self.status_label.setText("Status: Starting camera thread...")

        self.camera_thread = QtCore.QThread(self)
        self.camera_worker = CameraWorker(
            self.login_data,
            self.recording_dir,
            self.snapshot_dir,
        )

        self.camera_worker.moveToThread(self.camera_thread)

        self.camera_thread.started.connect(self.camera_worker.run)
        self.camera_worker.frame_ready.connect(self._show_frame)
        self.camera_worker.status.connect(self.status_label.setText)
        self.camera_worker.recording_status.connect(self.record_status_label.setText)
        self.camera_worker.connected.connect(self._on_camera_connected)
        self.camera_worker.disconnected.connect(self._on_camera_disconnected)
        self.camera_worker.finished.connect(self.camera_thread.quit)
        self.camera_worker.finished.connect(self.camera_worker.deleteLater)
        self.camera_thread.finished.connect(self.camera_thread.deleteLater)

        self.camera_thread.start()

    def stop_camera(self):
        self.stop_recording()

        if self.camera_worker is not None:
            self.camera_worker.request_stop()

        if self.camera_thread is not None:
            if not self.camera_thread.wait(1800):
                try:
                    self.camera_thread.terminate()
                    self.camera_thread.wait(500)
                except Exception:
                    pass

        self.camera_worker = None
        self.camera_thread = None

        self._on_camera_disconnected()

    def _on_camera_connected(self):
        self.camera_running = True

        self.connect_btn.setEnabled(False)
        self.disconnect_btn.setEnabled(True)
        self.snapshot_btn.setEnabled(True)
        self.record_btn.setEnabled(True)
        self.stop_record_btn.setEnabled(False)

    def _on_camera_disconnected(self):
        self.camera_running = False

        self.connect_btn.setEnabled(True)
        self.disconnect_btn.setEnabled(False)
        self.snapshot_btn.setEnabled(False)
        self.record_btn.setEnabled(False)
        self.stop_record_btn.setEnabled(False)

        self.video_label.setText("No camera connected")
        self.video_label.setPixmap(QtGui.QPixmap())

    def save_snapshot(self):
        if self.camera_worker is not None:
            self.camera_worker.request_snapshot()

    def start_recording(self):
        if self.camera_worker is not None:
            self.camera_worker.request_start_recording()
            self.record_btn.setEnabled(False)
            self.stop_record_btn.setEnabled(True)

    def stop_recording(self):
        if self.camera_worker is not None:
            self.camera_worker.request_stop_recording()

        self.record_btn.setEnabled(self.camera_running)
        self.stop_record_btn.setEnabled(False)

    def _show_frame(self, q_img: QtGui.QImage):
        pix = QtGui.QPixmap.fromImage(q_img)

        pix = pix.scaled(
            self.video_label.size(),
            QtCore.Qt.AspectRatioMode.KeepAspectRatio,
            QtCore.Qt.TransformationMode.FastTransformation,
        )

        self.video_label.setPixmap(pix)

    def _open_folder(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(folder)))

    def _save_login_info(self):
        try:
            _camera_settings_path().write_text(
                json.dumps(self.login_data, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def _load_saved_login(self):
        path = _camera_settings_path()

        if not path.exists():
            self.login_data = {
                "source_type": "USB / Laptop Camera",
                "usb_camera_index": 0,
                "preview_mode": "Fast preview - low CPU",
                "remember_login": True,
            }
            return

        try:
            self.login_data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self.login_data = {
                "source_type": "USB / Laptop Camera",
                "usb_camera_index": 0,
                "preview_mode": "Fast preview - low CPU",
                "remember_login": True,
            }

    def _forget_saved_login(self):
        path = _camera_settings_path()

        try:
            if path.exists():
                path.unlink()

            self.login_data = {
                "source_type": "USB / Laptop Camera",
                "usb_camera_index": 0,
                "preview_mode": "Fast preview - low CPU",
                "remember_login": True,
            }

            self._update_login_status()
            self.status_label.setText("Status: Saved login removed")

        except Exception as e:
            self.status_label.setText(f"Status: Could not remove saved login: {e}")

    def close_panel(self):
        self.stop_camera()


class CameraWindow(QtWidgets.QMainWindow):
    def __init__(self, parent=None, hide_on_close=True):
        super().__init__(parent)

        self.hide_on_close = hide_on_close

        self.setWindowTitle("NAST Ground Station - Camera Monitor")
        self.resize(900, 700)
        self.setMinimumSize(720, 560)
        self.setWindowFlag(QtCore.Qt.WindowType.Window, True)

        self.panel = CameraPanel(self)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.panel)

        self.setCentralWidget(scroll)

    def refresh_theme_styles(self):
        try:
            self.panel.refresh_theme_styles()
        except Exception:
            pass

    def show_on_preferred_screen(self, screen_index: int = 1):
        self.refresh_theme_styles()

        screens = QtGui.QGuiApplication.screens()

        if screens:
            screen = screens[screen_index] if len(screens) > screen_index else screens[0]
            geometry = screen.availableGeometry()
            self.move(geometry.center() - self.rect().center())

        self.show()
        self.raise_()
        self.activateWindow()

    def shutdown(self):
        self.hide_on_close = False

        try:
            self.panel.close_panel()
        except Exception:
            pass

        self.close()

    def closeEvent(self, event: QtGui.QCloseEvent):
        try:
            self.panel.close_panel()
        except Exception:
            pass

        if self.hide_on_close:
            self.hide()
            event.ignore()
            return

        event.accept()