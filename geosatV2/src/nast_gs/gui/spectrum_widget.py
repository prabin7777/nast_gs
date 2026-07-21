import numpy as np
import pyqtgraph as pg
from PyQt6 import QtWidgets


class SpectrumWidget(QtWidgets.QWidget):
    """
    GNU Radio-like spectrum with a 3D recessed glass CRT oscilloscope style frame.
    - Hann window
    - FFT shift
    - PSD in dB (10*log10(|X|^2))
    - DC removal
    - EMA averaging (stable trace)
    - fixed dB scale
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        # High-Contrast CRT Phosphor Vector Screen Layout
        self.plot = pg.PlotWidget()
        self.plot.setBackground("#05080C")
        self.plot.showGrid(x=True, y=True, alpha=0.25)

        # Outer Shadow Frame Wrapper to make the view look like a physical hardware insert
        self.setStyleSheet("""
            pg--PlotWidget {
                border-top: 3px solid #020406;
                border-left: 3px solid #020406;
                border-right: 1px solid #334455;
                border-bottom: 1px solid #334455;
                border-radius: 4px;
            }
        """)

        # Classic Bright-Green Luminescent Ray Emission Pen
        self.curve = self.plot.plot(pen=pg.mkPen((0, 255, 102), width=1.5))

        layout.addWidget(self.plot)

        # DSP Processing Parameters
        self.nfft = 4096
        self.avg_alpha = 0.15

        # GNU Radio typical ranges
        self.db_min = -140.0
        self.db_max = -20.0

        self._avg_psd = None
        self._window = np.hanning(self.nfft).astype(np.float32)

        self.plot.setYRange(self.db_min, self.db_max)
        
        # Grid Label Font Assignments Matching the Aerospace Deck Spec Sheet
        label_css = {'color': '#7F9BB3', 'font-size': '9pt', 'font-family': 'Consolas, Courier New'}
        self.plot.getAxis('left').setLabel("Amplitude", units="dB", **label_css)
        self.plot.getAxis('bottom').setLabel("Frequency", units="Hz", **label_css)

    def _psd_db(self, iq: np.ndarray) -> np.ndarray | None:
        if iq is None or len(iq) < 64:
            return None

        x = np.asarray(iq, dtype=np.complex64)

        if len(x) < self.nfft:
            tmp = np.zeros(self.nfft, dtype=np.complex64)
            tmp[: len(x)] = x
            x = tmp
        else:
            x = x[: self.nfft]

        # DC leakage isolation
        x = x - np.mean(x)

        # Apply Window Function
        x = x * self._window

        # Orthogonal Forward Fourier Domain Shift Transformation
        X = np.fft.fftshift(np.fft.fft(x, self.nfft))

        # Absolute Magnitude Conversion to Logarithmic Power Space Range
        p = (np.abs(X) ** 2).astype(np.float32)
        psd = 10.0 * np.log10(p + 1e-20).astype(np.float32)

        # Center LO-leakage spike normalization logic block
        mid = self.nfft // 2
        psd[mid - 2 : mid + 2] = np.mean(psd)

        # Exponential Moving Average Smoothing Filter Vector Track
        if self._avg_psd is None:
            self._avg_psd = psd
        else:
            a = self.avg_alpha
            self._avg_psd = (a * psd + (1.0 - a) * self._avg_psd).astype(np.float32)

        return self._avg_psd

    def update_from_iq(self, iq: np.ndarray, center_hz: float, sample_rate: float):
        psd = self._psd_db(iq)
        if psd is None:
            return

        center_hz = float(center_hz)
        sample_rate = float(sample_rate)

        freqs = np.linspace(center_hz - sample_rate / 2.0,
                            center_hz + sample_rate / 2.0,
                            len(psd))

        self.curve.setData(freqs, psd)