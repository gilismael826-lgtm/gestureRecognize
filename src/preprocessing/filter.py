"""Real-time EMG filter: Butterworth bandpass 20-200 Hz + notch 50 Hz.

Uses SOS (second-order sections) for numerical stability. Maintains zi state
across calls for seamless filtering of continuous streaming data.
"""

from typing import Optional

import numpy as np
from scipy import signal


class EMGFilter:
    """Bandpass 20-200 Hz + notch 50 Hz filter for 8-channel sEMG.

    Filter order / design:
      - Bandpass: 4th-order Butterworth, SOS (2 sections)
      - Notch:    2nd-order Butterworth bandstop [49,51] Hz, SOS (1 section)

    State is stored per channel per SOS section so that consecutive calls to
    ``process()`` produce a continuous filtered stream without boundary
    artifacts.
    """

    def __init__(self,
                 fs: float = 500.0,
                 bp_low: float = 20.0,
                 bp_high: float = 200.0,
                 notch_low: float = 49.0,
                 notch_high: float = 51.0) -> None:
        self.fs = fs
        self.bp_sos = signal.butter(4, [bp_low, bp_high],
                                    btype='bandpass', fs=fs, output='sos')
        self.notch_sos = signal.butter(2, [notch_low, notch_high],
                                       btype='bandstop', fs=fs, output='sos')
        self.reset()

    def process(self, data: np.ndarray) -> np.ndarray:
        """Apply bandpass + notch to *data* (n_samples, 8).

        Returns filtered copy; updates internal zi state so the next call
        continues seamlessly.
        """
        if data.size == 0:
            return data.astype(np.float32)

        filtered, self._zi_bp = signal.sosfilt(
            self.bp_sos, data.T.astype(np.float64), zi=self._zi_bp)
        filtered, self._zi_notch = signal.sosfilt(
            self.notch_sos, filtered, zi=self._zi_notch)
        return filtered.T.astype(np.float32)

    def reset(self) -> None:
        """Clear filter state (call on disconnect)."""
        self._zi_bp: np.ndarray = np.zeros(
            (self.bp_sos.shape[0], 8, 2), dtype=np.float64)
        self._zi_notch: np.ndarray = np.zeros(
            (self.notch_sos.shape[0], 8, 2), dtype=np.float64)
