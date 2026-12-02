import numpy as np
from scipy.signal import firwin, lfilter, decimate, resample_poly


def fm_demod(iq: np.ndarray) -> np.ndarray:
    """Basic quadrature FM discriminator at the input sample rate.

    Returns instantaneous phase difference (radians/sample), same length as input.
    """
    iq = np.asarray(iq, dtype=np.complex64)
    if iq.size == 0:
        return np.zeros(0, dtype=np.float32)
    dphi = np.angle(iq[1:] * np.conj(iq[:-1]))
    return np.concatenate([[0.0], dphi]).astype(np.float32)


def fm_demod_to_audio(
    iq: np.ndarray,
    fs: float = 2400000.0,          # Aligned keyword parameter naming with sdr_panel call
    center_offset_hz: float = 0.0,  # Unused stub kept for fallback interface matching
    chan_bw_hz: float = 15000.0,    # Unused stub kept for fallback interface matching
    audio_fs: int = 48000,          # Aligned audio keyword naming
    deviation: float = 75000.0,
    deemph_tau: float = 75e-6,      # 75 µs
):
    """Proper Wideband FM (Broadcast FM) demodulation.

    Equivalent to SDR# / GNU Radio WBFM. Optimized with vector arithmetic to prevent audio lag.
    """
    iq = iq.astype(np.complex64, copy=False)
    fs_in = float(fs)

    # -------------------------------------------------
    # 1) RF channel filter (~200 kHz)
    # -------------------------------------------------
    rf_bw = 200000.0
    rf_taps = firwin(129, rf_bw, fs=fs_in)
    iq = lfilter(rf_taps, 1.0, iq)

    # -------------------------------------------------
    # 2) Decimate to ~240 ksps
    # -------------------------------------------------
    decim = int(fs_in // 240000)
    if decim < 1:
        decim = 1

    iq = decimate(iq, decim, ftype="fir", zero_phase=False)
    fs_if = fs_in / decim

    # -------------------------------------------------
    # 3) FM discriminator (quadrature)
    # -------------------------------------------------
    x = iq[1:] * np.conj(iq[:-1])
    fm = np.angle(x)
    fm = np.concatenate([fm, [0.0]]).astype(np.float32)

    # Normalize by deviation
    fm *= fs_if / (2.0 * np.pi * deviation)

    # -------------------------------------------------
    # 4) Audio LPF (~15 kHz)
    # -------------------------------------------------
    af_taps = firwin(101, 15000, fs=fs_if)
    fm = lfilter(af_taps, 1.0, fm)

    # -------------------------------------------------
    # 5) De-emphasis (Vectorized using Scipy lfilter to eliminate lag)
    # -------------------------------------------------
    alpha = np.exp(-1.0 / (fs_if * deemph_tau))
    # Difference equation coefficients for standard first-order IIR lowpass
    b = [1.0 - alpha]
    a = [1.0, -alpha]
    fm = lfilter(b, a, fm)

    # -------------------------------------------------
    # 6) Resample to audio rate (48 kHz)
    # -------------------------------------------------
    audio = resample_poly(fm, audio_fs, int(fs_if))

    # -------------------------------------------------
    # 7) Normalize
    # -------------------------------------------------
    audio -= np.mean(audio)
    peak = np.max(np.abs(audio)) + 1e-12
    audio = audio / peak * 0.8

    return audio.astype(np.float32)