"""Simple CW (continuous wave) demodulator utilities."""
import numpy as np


def cw_demod(iq: np.ndarray) -> np.ndarray:
    """Return envelope (amplitude) detector of IQ samples for CW tone audio output."""
    iq = np.asarray(iq, dtype=np.complex64)
    
    mag = np.abs(iq)
    # Simple DC bias removal
    mag = mag - np.mean(mag)
    
    # Normalize to prevent clipping on the audio output streams
    mx = np.max(np.abs(mag)) + 1e-12
    mag = mag / mx
    return mag.astype(np.float32)