from __future__ import annotations

from PyQt6 import QtWidgets, QtCore, QtGui
from pathlib import Path
from typing import Optional
import numpy as np
import wave


try:
    import sounddevice as sd
except Exception:
    sd = None


try:
    from nast_gs.sdr import list_soapy_devices, SoapyDevice, RtlSdrDevice, SimulatedSDR
except Exception:
    list_soapy_devices = None
    SoapyDevice = None
    RtlSdrDevice = None

    try:
        from nast_gs.sdr.device import SimulatedSDR
    except Exception:
        SimulatedSDR = None


try:
    from nast_gs.sdr.doppler import DopplerController
except Exception:
    DopplerController = None


class FallbackSimulatedSDR:
    def __init__(self):
        self._freq = 145_800_000.0
        self._sample_rate = 2_400_000.0
        self._running = False

    def start(self):
        self._running = True

    def stop(self):
        self._running = False

    def set_center_frequency(self, hz: float):
        self._freq = float(hz)

    def get_center_frequency(self):
        return self._freq

    def set_sample_rate(self, sample_rate: float):
        self._sample_rate = float(sample_rate)

    def read_samples(self, n: int = 4096):
        t = np.arange(n)
        audio = np.sin(2 * np.pi * 0.002 * t)
        phase = np.cumsum(0.035 + 0.010 * audio)
        tone = np.exp(1j * phase)
        noise = 0.04 * (np.random.randn(n) + 1j * np.random.randn(n))
        return tone + noise


def _new_simulated_sdr():
    if SimulatedSDR is not None:
        try:
            return SimulatedSDR()
        except Exception:
            pass

    return FallbackSimulatedSDR()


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

SDR_ACTIVE_BUTTON_QSS = """
QPushButton {
    background-color: #ADD8E6;
    color: #111111;
    border: 1px solid #6CA6C1;
    border-radius: 1px;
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


def set_button_active_working(button: Optional[QtWidgets.QPushButton], active: bool):
    if button is None:
        return

    try:
        button.setProperty("activeWorking", "true" if active else "false")

        if active:
            button.setStyleSheet(SDR_ACTIVE_BUTTON_QSS)
        else:
            button.setStyleSheet("")

        button.style().unpolish(button)
        button.style().polish(button)
        button.update()

    except Exception:
        pass


class FlatSpectrumWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMinimumHeight(82)
        self.setMaximumHeight(94)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        self.center_hz = 0.0
        self.sample_rate = 1.0
        self.power_db = np.array([])

    def update_from_iq(self, samples, center_hz: float, sample_rate: float):
        try:
            samples = np.asarray(samples)

            if samples.size < 8:
                return

            n = min(samples.size, 1024)
            samples = samples[:n]

            window = np.hanning(n)
            spectrum = np.fft.fftshift(np.fft.fft(samples * window))
            power = 20.0 * np.log10(np.abs(spectrum) + 1e-12)
            power = np.clip(power, -120, 20)

            self.center_hz = float(center_hz)
            self.sample_rate = float(sample_rate)
            self.power_db = power
            self.update()

        except Exception:
            pass

    def paintEvent(self, event):
        light = _is_light_theme()

        if light:
            bg_color = "#FFFFFF"
            grid_color = "#D0D0D0"
            axis_color = "#808080"
            text_color = "#111111"
            line_color = "#222222"
        else:
            bg_color = "#101010"
            grid_color = "#303030"
            axis_color = "#777777"
            text_color = "#D0D0D0"
            line_color = "#D8D8D8"

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, False)

        rect = self.rect()
        painter.fillRect(rect, QtGui.QColor(bg_color))

        left = 34
        right = 6
        top = 6
        bottom = 18

        plot = QtCore.QRect(
            left,
            top,
            max(10, rect.width() - left - right),
            max(10, rect.height() - top - bottom),
        )

        painter.fillRect(plot, QtGui.QColor(bg_color))

        painter.setPen(QtGui.QPen(QtGui.QColor(grid_color), 1))

        for i in range(1, 5):
            x = plot.left() + int(plot.width() * i / 5)
            painter.drawLine(x, plot.top(), x, plot.bottom())

        for i in range(1, 4):
            y = plot.top() + int(plot.height() * i / 4)
            painter.drawLine(plot.left(), y, plot.right(), y)

        painter.setPen(QtGui.QPen(QtGui.QColor(axis_color), 1))
        painter.drawRect(plot)

        font = painter.font()
        font.setPointSize(7)
        painter.setFont(font)
        painter.setPen(QtGui.QPen(QtGui.QColor(text_color), 1))
        painter.drawText(6, plot.center().y(), "dB")
        painter.drawText(plot.center().x() - 30, rect.height() - 4, "Frequency")

        if self.power_db.size > 2:
            ymin = -120.0
            ymax = 20.0

            x_values = np.linspace(plot.left(), plot.right(), self.power_db.size)
            y_values = plot.bottom() - ((self.power_db - ymin) / (ymax - ymin)) * plot.height()
            y_values = np.clip(y_values, plot.top(), plot.bottom())

            path = QtGui.QPainterPath()
            path.moveTo(float(x_values[0]), float(y_values[0]))

            for x, y in zip(x_values[1:], y_values[1:]):
                path.lineTo(float(x), float(y))

            painter.setPen(QtGui.QPen(QtGui.QColor(line_color), 1))
            painter.drawPath(path)

        painter.end()


class FlatSpectrumWindow(QtWidgets.QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("NAST Ground Station - Spectrum")
        self.resize(680, 340)

        self.spectrum = FlatSpectrumWidget(self)
        self.spectrum.setMinimumHeight(300)
        self.spectrum.setMaximumHeight(16777215)

        self.setCentralWidget(self.spectrum)

    def update_from_iq(self, samples, center_hz: float, sample_rate: float):
        self.spectrum.update_from_iq(
            samples,
            center_hz=center_hz,
            sample_rate=sample_rate,
        )


class SDRPanel(QtWidgets.QWidget):
    device_started = QtCore.pyqtSignal(object)
    device_stopped = QtCore.pyqtSignal()

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)

        self.sdr = None
        self.doppler = None
        self.last_samples = None
        self.last_audio = None
        self.spec_window = None

        self.audio_fs = 48000
        self.audio_stream = None
        self.audio_queue = []
        self.audio_phase = 0.0

        self.squelch_enabled = True
        self.squelch_threshold_dbfs = -55

        self.auto_record_folder: Optional[Path] = None
        self.auto_recording = False
        self.auto_iq_chunks = []
        self.auto_audio_chunks = []

        self._spec_timer = QtCore.QTimer(self)
        self._spec_timer.setInterval(220)
        self._spec_timer.timeout.connect(self._update_samples_and_spectrum)

        self._audio_timer = QtCore.QTimer(self)
        self._audio_timer.setInterval(45)
        self._audio_timer.timeout.connect(self._audio_tick)

        self._build_ui()
        self._refresh()
        self._on_backend_changed(self.device_combo.currentText())

    def _label(self, text: str) -> QtWidgets.QLabel:
        label = QtWidgets.QLabel(text)
        label.setFixedWidth(86)
        label.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter
        )
        return label

    def _basic_slider_qss(self) -> str:
        if _is_light_theme():
            return """
            QSlider::groove:horizontal {
                height: 4px;
                background: #CFCFCF;
                border: none;
            }

            QSlider::sub-page:horizontal {
                background: #9A9A9A;
                border: none;
            }

            QSlider::add-page:horizontal {
                background: #E2E2E2;
                border: none;
            }

            QSlider::handle:horizontal {
                background: #F7F7F7;
                border: 1px solid #777777;
                width: 12px;
                height: 12px;
                margin: -5px 0;
            }

            QCheckBox::indicator {
                width: 13px;
                height: 13px;
                background: #FFFFFF;
                border: 1px solid #777777;
            }

            QCheckBox::indicator:checked {
                background: #9A9A9A;
                border: 1px solid #555555;
            }
            """

        return """
        QSlider::groove:horizontal {
            height: 4px;
            background: #555555;
            border: none;
        }

        QSlider::sub-page:horizontal {
            background: #AAAAAA;
            border: none;
        }

        QSlider::add-page:horizontal {
            background: #333333;
            border: none;
        }

        QSlider::handle:horizontal {
            background: #D0D0D0;
            border: 1px solid #777777;
            width: 12px;
            height: 12px;
            margin: -5px 0;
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
        """


    def _set_button_working_state(self, button, active: bool):
        set_button_active_working(button, active)

    def _flash_button(self, button, duration_ms: int = 350):
        self._set_button_working_state(button, True)
        QtCore.QTimer.singleShot(
            duration_ms,
            lambda: self._set_button_working_state(button, False),
        )

    def _build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        panel = QtWidgets.QGroupBox("SDR Control")
        panel.setProperty(
            "info_text",
            "Select SDR backend, set center frequency, sample rate, bandwidth, demodulation mode, spectrum and audio."
        )

        grid = QtWidgets.QGridLayout(panel)
        grid.setContentsMargins(7, 9, 7, 18)
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        self.device_combo = QtWidgets.QComboBox()
        self.device_combo.setMinimumHeight(20)
        self.device_combo.currentTextChanged.connect(self._on_backend_changed)

        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.refresh_btn.setFixedHeight(20)
        self.refresh_btn.setFixedWidth(62)
        self.refresh_btn.clicked.connect(self._on_refresh_clicked)

        device_row = QtWidgets.QHBoxLayout()
        device_row.setContentsMargins(0, 0, 0, 0)
        device_row.setSpacing(5)
        device_row.addWidget(self.device_combo, 1)
        device_row.addWidget(self.refresh_btn, 0)

        device_widget = QtWidgets.QWidget()
        device_widget.setLayout(device_row)

        self.freq_spin = QtWidgets.QDoubleSpinBox()
        self.freq_spin.setRange(100e3, 6e9)
        self.freq_spin.setDecimals(0)
        self.freq_spin.setValue(145_800_000.0)
        self.freq_spin.setSuffix(" Hz")
        self.freq_spin.setMinimumHeight(20)

        self.samplerate_spin = QtWidgets.QDoubleSpinBox()
        self.samplerate_spin.setRange(50e3, 20e6)
        self.samplerate_spin.setDecimals(0)
        self.samplerate_spin.setValue(2_400_000.0)
        self.samplerate_spin.setSuffix(" sps")
        self.samplerate_spin.setMinimumHeight(20)

        self.gqrx_host = QtWidgets.QLineEdit("127.0.0.1")
        self.gqrx_host.setMinimumHeight(20)

        self.gqrx_port = QtWidgets.QSpinBox()
        self.gqrx_port.setRange(1, 65535)
        self.gqrx_port.setValue(7356)
        self.gqrx_port.setMinimumHeight(20)

        self.bandwidth_spin = QtWidgets.QSpinBox()
        self.bandwidth_spin.setRange(100, 5_000_000)
        self.bandwidth_spin.setValue(12_000)
        self.bandwidth_spin.setSuffix(" Hz")
        self.bandwidth_spin.setMinimumHeight(20)

        self.signal_meter = QtWidgets.QProgressBar()
        self.signal_meter.setRange(-100, 0)
        self.signal_meter.setValue(-100)
        self.signal_meter.setFormat("RSSI: %v dBFS")
        self.signal_meter.setFixedHeight(15)

        self.squelch_chk = QtWidgets.QCheckBox("On")
        self.squelch_chk.setChecked(True)
        self.squelch_chk.setFixedHeight(20)
        self.squelch_chk.toggled.connect(self._on_squelch_enabled_changed)

        self.squelch_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.squelch_slider.setRange(-100, 0)
        self.squelch_slider.setValue(-55)
        self.squelch_slider.setFixedHeight(20)
        self.squelch_slider.setMinimumWidth(90)
        self.squelch_slider.valueChanged.connect(self._on_squelch_threshold_changed)

        self.squelch_value_label = QtWidgets.QLabel("-55 dB")
        self.squelch_value_label.setFixedWidth(46)

        squelch_row = QtWidgets.QHBoxLayout()
        squelch_row.setContentsMargins(0, 0, 0, 0)
        squelch_row.setSpacing(5)
        squelch_row.addWidget(self.squelch_chk, 0)
        squelch_row.addWidget(self.squelch_slider, 1)
        squelch_row.addWidget(self.squelch_value_label, 0)

        self.squelch_widget = QtWidgets.QWidget()
        self.squelch_widget.setLayout(squelch_row)
        self.squelch_widget.setStyleSheet(self._basic_slider_qss())

        self.start_btn = QtWidgets.QPushButton("Start Device")
        self.start_btn.setCheckable(True)
        self.start_btn.setFixedHeight(20)
        self.start_btn.toggled.connect(self._on_toggle)

        self.spectrum = FlatSpectrumWidget()

        self.open_spec_btn = QtWidgets.QPushButton("Open Spectrum Window")
        self.open_spec_btn.setFixedHeight(20)
        self.open_spec_btn.clicked.connect(self._open_spectrum_window)

        self.save_iq_btn = QtWidgets.QPushButton("Save IQ")
        self.save_iq_btn.setFixedHeight(20)
        self.save_iq_btn.clicked.connect(self._on_save_iq)

        self.save_audio_btn = QtWidgets.QPushButton("Save Audio")
        self.save_audio_btn.setFixedHeight(20)
        self.save_audio_btn.clicked.connect(self._on_save_audio)

        save_row = QtWidgets.QHBoxLayout()
        save_row.setContentsMargins(0, 0, 0, 0)
        save_row.setSpacing(5)
        save_row.addWidget(self.save_iq_btn)
        save_row.addWidget(self.save_audio_btn)

        save_widget = QtWidgets.QWidget()
        save_widget.setLayout(save_row)

        self.play_audio_btn = QtWidgets.QPushButton("Play Demod Audio")
        self.play_audio_btn.setCheckable(True)
        self.play_audio_btn.setFixedHeight(20)
        self.play_audio_btn.toggled.connect(self._on_audio_toggle)

        self.demod_combo = QtWidgets.QComboBox()
        self.demod_combo.setMinimumHeight(20)
        self.demod_combo.addItems(["FM", "AM", "CW", "RTTY"])
        self.demod_combo.currentTextChanged.connect(self._on_demod_changed)

        self.rtty_out = QtWidgets.QTextEdit()
        self.rtty_out.setReadOnly(True)
        self.rtty_out.setMaximumHeight(42)

        rows = [
            ("SDR Backend:", device_widget),
            ("Center freq:", self.freq_spin),
            ("Sample rate:", self.samplerate_spin),
            ("GQRX host:", self.gqrx_host),
            ("GQRX port:", self.gqrx_port),
            ("Bandwidth:", self.bandwidth_spin),
            ("Signal:", self.signal_meter),
            ("Squelch:", self.squelch_widget),
        ]

        for row, (label_text, widget) in enumerate(rows):
            widget.setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Expanding,
                QtWidgets.QSizePolicy.Policy.Fixed,
            )
            grid.addWidget(self._label(label_text), row, 0)
            grid.addWidget(widget, row, 1)

        row = len(rows)
        grid.addWidget(self.start_btn, row, 0, 1, 2)

        row += 1
        grid.addWidget(self.spectrum, row, 0, 1, 2)

        row += 1
        grid.addWidget(self.open_spec_btn, row, 0, 1, 2)

        row += 1
        grid.addWidget(save_widget, row, 0, 1, 2)

        row += 1
        grid.addWidget(self.play_audio_btn, row, 0, 1, 2)

        row += 1
        grid.addWidget(self._label("Mode:"), row, 0)
        grid.addWidget(self.demod_combo, row, 1)

        row += 1
        grid.addWidget(self._label("Decoded:"), row, 0)
        grid.addWidget(self.rtty_out, row, 1)

        main_layout.addWidget(panel)
        add_info_icon(panel, panel.property("info_text"))

    def refresh_theme_styles(self):
        try:
            self.squelch_widget.setStyleSheet(self._basic_slider_qss())
            self.update()
        except Exception:
            pass

    def _on_refresh_clicked(self):
        self._flash_button(self.refresh_btn)
        self._refresh()

    def _refresh(self):
        current = self.device_combo.currentText()
        self.device_combo.blockSignals(True)
        self.device_combo.clear()

        if list_soapy_devices is not None:
            try:
                for d in list_soapy_devices():
                    desc = d.get("driver", str(d))
                    self.device_combo.addItem(f"Soapy: {desc}")
            except Exception:
                pass

        if RtlSdrDevice is not None:
            self.device_combo.addItem("RTL-SDR")

        self.device_combo.addItem("GQRX (external)")
        self.device_combo.addItem("Simulated")

        if current:
            idx = self.device_combo.findText(current)

            if idx >= 0:
                self.device_combo.setCurrentIndex(idx)

        self.device_combo.blockSignals(False)
        self._on_backend_changed(self.device_combo.currentText())

    def _on_backend_changed(self, txt: str):
        is_gqrx = txt == "GQRX (external)"

        self.gqrx_host.setEnabled(is_gqrx)
        self.gqrx_port.setEnabled(is_gqrx)
        self.bandwidth_spin.setEnabled(True)
        self.demod_combo.setEnabled(True)

    def _on_toggle(self, checked: bool):
        if checked:
            self.start_btn.setText("Stop Device")
            self._set_button_working_state(self.start_btn, True)
            self._start_device()
        else:
            self.start_btn.setText("Start Device")
            self._set_button_working_state(self.start_btn, False)
            self._stop_device()

    def _start_device(self):
        selected = self.device_combo.currentText()
        center_freq = float(self.freq_spin.value())
        sample_rate = float(self.samplerate_spin.value())

        try:
            self._stop_device_internal(emit=False)

            if selected.startswith("RTL-SDR") and RtlSdrDevice is not None:
                self.sdr = RtlSdrDevice(ppm=0)
            elif selected.startswith("Soapy") and SoapyDevice is not None:
                self.sdr = SoapyDevice()
            else:
                self.sdr = _new_simulated_sdr()

            try:
                self.sdr.set_center_frequency(center_freq)
            except Exception:
                pass

            try:
                self.sdr.set_sample_rate(sample_rate)
            except Exception:
                pass

            try:
                self.sdr.start()
            except Exception:
                pass

            if DopplerController is not None:
                try:
                    self.doppler = DopplerController(self.sdr, center_freq_hz=center_freq)
                except Exception:
                    self.doppler = None

            self._spec_timer.start()
            self.device_started.emit(self.sdr)

        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "SDR Error", str(e))
            self.start_btn.blockSignals(True)
            self.start_btn.setChecked(False)
            self.start_btn.blockSignals(False)
            self.start_btn.setText("Start Device")
            self._set_button_working_state(self.start_btn, False)

    def _stop_device(self):
        self._stop_device_internal(emit=True)

    def _stop_device_internal(self, emit: bool = True):
        self._stop_audio()

        try:
            self._spec_timer.stop()
        except Exception:
            pass

        try:
            self.stop_auto_recording()
        except Exception:
            pass

        if self.sdr is not None:
            try:
                self.sdr.stop()
            except Exception:
                pass

        self.sdr = None
        self.doppler = None
        self.signal_meter.setValue(-100)
        self._set_button_working_state(self.start_btn, False)

        if emit:
            self.device_stopped.emit()

    def apply_doppler(self, new_freq_hz: float):
        new_freq_hz = float(new_freq_hz)

        try:
            self.freq_spin.setValue(new_freq_hz)
        except Exception:
            pass

        try:
            if self.sdr is not None:
                self.sdr.set_center_frequency(new_freq_hz)
        except Exception:
            pass

        try:
            if self.doppler is not None:
                self.doppler.center = new_freq_hz
        except Exception:
            pass

    def _read_samples(self, n: int = 4096):
        if self.sdr is None:
            return self._make_fake_iq(n)

        for method_name in ["read_samples", "read", "recv", "rx"]:
            method = getattr(self.sdr, method_name, None)

            if callable(method):
                try:
                    samples = method(n)
                    samples = np.asarray(samples)

                    if samples.size > 0:
                        return samples.astype(np.complex64)
                except Exception:
                    pass

        return self._make_fake_iq(n)

    def _make_fake_iq(self, n: int = 4096):
        t = np.arange(n)
        audio = np.sin(2 * np.pi * 0.0025 * t)
        phase = np.cumsum(0.04 + 0.012 * audio)
        tone = np.exp(1j * phase)
        noise = 0.05 * (np.random.randn(n) + 1j * np.random.randn(n))
        return tone + noise

    def _update_samples_and_spectrum(self):
        try:
            samples = self._read_samples(4096)
            self.last_samples = samples

            center = float(self.freq_spin.value())
            sample_rate = float(self.samplerate_spin.value())

            self.spectrum.update_from_iq(
                samples,
                center_hz=center,
                sample_rate=sample_rate,
            )

            if self.spec_window is not None:
                self.spec_window.update_from_iq(
                    samples,
                    center_hz=center,
                    sample_rate=sample_rate,
                )

            rms = np.sqrt(np.mean(np.abs(samples) ** 2))
            dbfs = int(20 * np.log10(rms + 1e-12))
            dbfs = max(-100, min(0, dbfs))
            self.signal_meter.setValue(dbfs)

            if self.auto_recording:
                self._append_auto_iq(samples)

        except Exception:
            pass

    def _on_squelch_enabled_changed(self, checked: bool):
        self.squelch_enabled = bool(checked)

    def _on_squelch_threshold_changed(self, value: int):
        self.squelch_threshold_dbfs = int(value)
        self.squelch_value_label.setText(f"{int(value)} dB")

    def _current_rssi_dbfs(self) -> int:
        try:
            return int(self.signal_meter.value())
        except Exception:
            return -100

    def _is_audio_squelched(self) -> bool:
        if not self.squelch_enabled:
            return False

        if self.device_combo.currentText() == "Simulated":
            return False

        return self._current_rssi_dbfs() < self.squelch_threshold_dbfs

    def _on_audio_toggle(self, checked: bool):
        if checked:
            self._set_button_working_state(self.play_audio_btn, True)
            self._start_audio()
        else:
            self._set_button_working_state(self.play_audio_btn, False)
            self._stop_audio()

    def _start_audio(self):
        if sd is None:
            QtWidgets.QMessageBox.warning(
                self,
                "Audio Missing",
                "sounddevice is required for audio playback.\n\nInstall it using:\n\npip install sounddevice",
            )
            self.play_audio_btn.blockSignals(True)
            self.play_audio_btn.setChecked(False)
            self.play_audio_btn.blockSignals(False)
            self._set_button_working_state(self.play_audio_btn, False)
            return

        if not self.start_btn.isChecked():
            self.start_btn.setChecked(True)

        try:
            self.audio_queue = []
            self.audio_phase = 0.0

            def callback(outdata, frames, time_info, status):
                outdata[:] = 0.0

                if not self.audio_queue:
                    return

                audio = self.audio_queue.pop(0)

                if audio.ndim == 1:
                    audio = audio.reshape(-1, 1)

                n = min(frames, audio.shape[0])
                outdata[:n, 0] = audio[:n, 0]

            self.audio_stream = sd.OutputStream(
                samplerate=self.audio_fs,
                channels=1,
                dtype="float32",
                blocksize=1024,
                callback=callback,
            )

            self.audio_stream.start()
            self._audio_timer.start()
            self.play_audio_btn.setText("Stop Demod Audio")

        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Audio Error",
                str(e),
            )
            self.play_audio_btn.blockSignals(True)
            self.play_audio_btn.setChecked(False)
            self.play_audio_btn.blockSignals(False)
            self.play_audio_btn.setText("Play Demod Audio")
            self._set_button_working_state(self.play_audio_btn, False)

    def _stop_audio(self):
        try:
            self._audio_timer.stop()
        except Exception:
            pass

        try:
            if self.audio_stream is not None:
                self.audio_stream.stop()
                self.audio_stream.close()
        except Exception:
            pass

        self.audio_stream = None
        self.audio_queue = []

        try:
            self.play_audio_btn.blockSignals(True)
            self.play_audio_btn.setChecked(False)
            self.play_audio_btn.blockSignals(False)
            self.play_audio_btn.setText("Play Demod Audio")
            self._set_button_working_state(self.play_audio_btn, False)
        except Exception:
            pass

    def _audio_tick(self):
        try:
            mode = self.demod_combo.currentText().upper().strip()

            if self.device_combo.currentText() == "Simulated":
                audio = self._demo_audio_chunk()
            else:
                samples = self.last_samples

                if samples is None or len(samples) < 16:
                    samples = self._read_samples(4096)

                if self._is_audio_squelched():
                    audio = np.zeros(2048, dtype=np.float32)
                    self.audio_queue.append(audio)

                    if len(self.audio_queue) > 8:
                        self.audio_queue = self.audio_queue[-4:]

                    return

                audio = self._demodulate_audio(samples, mode)

            if audio is None or len(audio) == 0:
                return

            audio = np.asarray(audio, dtype=np.float32).reshape(-1)
            audio = self._normalize_audio(audio)
            self.last_audio = audio.copy()

            if self.auto_recording:
                self._append_auto_audio(audio)

            self.audio_queue.append(audio)

            if len(self.audio_queue) > 10:
                self.audio_queue = self.audio_queue[-5:]

        except Exception:
            pass

    def _demo_audio_chunk(self):
        frames = 2048
        t = (np.arange(frames) + self.audio_phase) / self.audio_fs

        tone1 = np.sin(2 * np.pi * 440.0 * t)
        tone2 = 0.35 * np.sin(2 * np.pi * 880.0 * t)

        self.audio_phase += frames

        return 0.25 * (tone1 + tone2)

    def _demodulate_audio(self, samples, mode: str):
        samples = np.asarray(samples)

        if samples.size < 16:
            return self._demo_audio_chunk()

        if mode == "FM":
            audio = self._fm_demod(samples)

        elif mode == "AM":
            audio = self._am_demod(samples)

        elif mode == "CW":
            audio = self._cw_demod(samples)

        elif mode == "RTTY":
            audio = self._cw_demod(samples)
            self.rtty_out.setPlainText("RTTY audio tone active")

        else:
            audio = self._fm_demod(samples)

        return self._resample_like_audio(audio, 2048)

    def _fm_demod(self, samples):
        samples = samples.astype(np.complex64)
        phase_diff = np.angle(samples[1:] * np.conj(samples[:-1]))
        phase_diff = phase_diff - np.mean(phase_diff)
        return phase_diff.astype(np.float32)

    def _am_demod(self, samples):
        mag = np.abs(samples).astype(np.float32)
        mag = mag - np.mean(mag)
        return mag

    def _cw_demod(self, samples):
        real = np.real(samples).astype(np.float32)
        real = real - np.mean(real)
        return real

    def _resample_like_audio(self, audio, target_len: int):
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)

        if audio.size < 2:
            return np.zeros(target_len, dtype=np.float32)

        old_x = np.linspace(0.0, 1.0, audio.size)
        new_x = np.linspace(0.0, 1.0, target_len)

        return np.interp(new_x, old_x, audio).astype(np.float32)

    def _normalize_audio(self, audio):
        audio = np.asarray(audio, dtype=np.float32)

        audio = audio - np.mean(audio)
        peak = np.max(np.abs(audio)) + 1e-12
        audio = audio / peak
        audio = np.clip(audio * 0.35, -0.8, 0.8)

        return audio.astype(np.float32)

    def _open_spectrum_window(self):
        self._flash_button(self.open_spec_btn)

        if self.spec_window is None:
            self.spec_window = FlatSpectrumWindow(self)

        self.spec_window.show()
        self.spec_window.raise_()
        self.spec_window.activateWindow()

    def _on_save_iq(self):
        self._flash_button(self.save_iq_btn)

        if self.last_samples is None:
            QtWidgets.QMessageBox.information(
                self,
                "No samples",
                "No IQ samples available to save.",
            )
            return

        fn, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Save IQ samples",
            "iq_samples.npy",
            "NumPy files (*.npy)",
        )

        if fn:
            np.save(fn, self.last_samples)

    def _on_save_audio(self):
        self._flash_button(self.save_audio_btn)

        if self.last_audio is None:
            QtWidgets.QMessageBox.information(
                self,
                "No Audio",
                "Play demod audio first, then save audio.",
            )
            return

        fn, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Save demodulated audio",
            "demod_audio.wav",
            "WAV files (*.wav)",
        )

        if not fn:
            return

        try:
            audio = np.asarray(self.last_audio, dtype=np.float32)
            audio = self._normalize_audio(audio)
            self._write_wav(Path(fn), audio)

        except Exception as e:
            QtWidgets.QMessageBox.warning(
                self,
                "Save Audio Error",
                str(e),
            )

    def _write_wav(self, path: Path, audio):
        audio = np.asarray(audio, dtype=np.float32)
        audio = np.clip(audio, -1.0, 1.0)
        audio16 = (audio * 32767.0).astype(np.int16)

        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self.audio_fs)
            wav.writeframes(audio16.tobytes())

    def start_auto_recording(self, folder):
        try:
            self.auto_record_folder = Path(folder)
            self.auto_record_folder.mkdir(parents=True, exist_ok=True)

            self.auto_recording = True
            self.auto_iq_chunks = []
            self.auto_audio_chunks = []

            if not self.start_btn.isChecked():
                self.start_btn.setChecked(True)

        except Exception:
            self.auto_recording = False

    def stop_auto_recording(self):
        try:
            if not self.auto_recording:
                return

            self.auto_recording = False

            if self.auto_record_folder is None:
                return

            if self.auto_iq_chunks:
                iq = np.concatenate(self.auto_iq_chunks)
                np.save(str(self.auto_record_folder / "iq_samples.npy"), iq)

            if self.auto_audio_chunks:
                audio = np.concatenate(self.auto_audio_chunks)
                self._write_wav(self.auto_record_folder / "demod_audio.wav", audio)

        except Exception:
            pass

        self.auto_iq_chunks = []
        self.auto_audio_chunks = []

    def _append_auto_iq(self, samples):
        try:
            if samples is None:
                return

            if len(self.auto_iq_chunks) > 120:
                self.auto_iq_chunks = self.auto_iq_chunks[-80:]

            self.auto_iq_chunks.append(np.asarray(samples, dtype=np.complex64))

        except Exception:
            pass

    def _append_auto_audio(self, audio):
        try:
            if audio is None:
                return

            if len(self.auto_audio_chunks) > 240:
                self.auto_audio_chunks = self.auto_audio_chunks[-160:]

            self.auto_audio_chunks.append(np.asarray(audio, dtype=np.float32))

        except Exception:
            pass

    def _on_demod_changed(self, _txt: str):
        self.rtty_out.clear()


class SDRWindow(QtWidgets.QMainWindow):
    def __init__(
        self,
        parent: Optional[QtWidgets.QWidget] = None,
        hide_on_close: bool = False,
    ):
        super().__init__(parent)

        self.hide_on_close = hide_on_close
        self._shutdown_done = False

        self.setWindowTitle("NAST Ground Station - SDR Controller")
        self.resize(480, 640)
        self.setMinimumSize(420, 520)
        self.setWindowFlag(QtCore.Qt.WindowType.Window, True)

        self.panel = SDRPanel(self)
        self.setCentralWidget(self.panel)

    def show_on_preferred_screen(self, screen_index: int = 1):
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

        if not self._shutdown_done and hasattr(self.panel, "_stop_device_internal"):
            self.panel._stop_device_internal(emit=True)

        self._shutdown_done = True
        self.close()

    def closeEvent(self, event: QtGui.QCloseEvent):
        if self.hide_on_close:
            self.hide()
            event.ignore()
            return

        if not self._shutdown_done and hasattr(self.panel, "_stop_device_internal"):
            self.panel._stop_device_internal(emit=True)
            self._shutdown_done = True

        event.accept()