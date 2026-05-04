"""Frequency-domain feature extraction for sEMG signals.

Computes per-channel spectral features from a fixed-length window of EMG data
using Welch's method for power spectral density estimation.
"""

import numpy as np
from scipy import signal


class FreqDomainExtractor:
    """Extract frequency-domain features from windowed sEMG data.

    Input: ``(window_size, n_channels)`` array.
    Output: flat feature vector ``(n_features * n_channels,)``.

    Features (per channel):
      - MNF  (Mean Frequency)
      - MDF  (Median Frequency)
      - PKF  (Peak Frequency)
      - SPR  (Spectral Power Ratio: low/high band energy ratio)

    >>> extractor = FreqDomainExtractor(fs=500, n_channels=8)
    >>> data = np.random.randn(100, 8)
    >>> features = extractor.extract(data)
    >>> features.shape
    (32,)
    """

    FEATURE_NAMES = ["MNF", "MDF", "PKF", "SPR"]

    def __init__(self,
                 fs: float = 500.0,
                 n_channels: int = 8,
                 nperseg: int = 64,
                 low_band: tuple[float, float] = (20, 100),
                 high_band: tuple[float, float] = (100, 200)) -> None:
        self.fs = float(fs)
        self.n_channels = n_channels
        self.nperseg = min(int(nperseg), 256)
        self.low_band = tuple(low_band)
        self.high_band = tuple(high_band)

    @property
    def n_features(self) -> int:
        """Total number of features."""
        return len(self.FEATURE_NAMES) * self.n_channels

    @property
    def feature_names(self) -> list[str]:
        """Full list of feature names, one per vector element."""
        return [f"{name}_ch{i}" for name in self.FEATURE_NAMES
                for i in range(self.n_channels)]

    def extract(self, data: np.ndarray) -> np.ndarray:
        """Extract all frequency-domain features from *data*.

        Args:
            data: ``(window_size, n_channels)`` EMG window.

        Returns:
            Flat feature vector ``(n_features_total,)``.
        """
        if data.size == 0:
            return np.empty(0, dtype=np.float32)

        n_samples = data.shape[0]
        nperseg = min(self.nperseg, max(n_samples // 2, 16))

        features = []
        for ch in range(self.n_channels):
            x = data[:, ch].astype(np.float64)
            freqs, psd = self._psd(x, nperseg)
            features.append(self._mnf(freqs, psd))
            features.append(self._mdf(freqs, psd))
            features.append(self._pkf(freqs, psd))
            features.append(self._spr(freqs, psd))

        return np.array(features, dtype=np.float32)

    def extract_matrix(self, data: np.ndarray) -> np.ndarray:
        """Extract features and return as ``(n_feature_types, n_channels)`` matrix."""
        if data.size == 0:
            return np.empty((len(self.FEATURE_NAMES), 0), dtype=np.float32)

        n_samples = data.shape[0]
        nperseg = min(self.nperseg, max(n_samples // 2, 16))

        result = np.empty((len(self.FEATURE_NAMES), self.n_channels), dtype=np.float32)
        for ch in range(self.n_channels):
            x = data[:, ch].astype(np.float64)
            freqs, psd = self._psd(x, nperseg)
            result[0, ch] = self._mnf(freqs, psd)
            result[1, ch] = self._mdf(freqs, psd)
            result[2, ch] = self._pkf(freqs, psd)
            result[3, ch] = self._spr(freqs, psd)
        return result

    def _psd(self, x: np.ndarray, nperseg: int) -> tuple[np.ndarray, np.ndarray]:
        """Compute PSD via Welch's method. Returns (freqs, psd)."""
        freqs, psd = signal.welch(x, fs=self.fs, nperseg=nperseg,
                                  detrend='constant', scaling='density')
        return freqs, psd

    @staticmethod
    def _mnf(freqs: np.ndarray, psd: np.ndarray) -> float:
        """Mean frequency: centre of mass of the spectrum."""
        total = np.sum(psd)
        if total < 1e-12:
            return 0.0
        return float(np.sum(freqs * psd) / total)

    @staticmethod
    def _mdf(freqs: np.ndarray, psd: np.ndarray) -> float:
        """Median frequency: frequency that splits the spectrum power in half."""
        cumulative = np.cumsum(psd)
        total = cumulative[-1]
        if total < 1e-12:
            return 0.0
        half = total / 2.0
        idx = np.searchsorted(cumulative, half)
        idx = min(idx, len(freqs) - 1)
        return float(freqs[idx])

    @staticmethod
    def _pkf(freqs: np.ndarray, psd: np.ndarray) -> float:
        """Peak frequency: frequency with maximum power."""
        if np.max(psd) < 1e-12:
            return 0.0
        return float(freqs[np.argmax(psd)])

    def _spr(self, freqs: np.ndarray, psd: np.ndarray) -> float:
        """Spectral power ratio: low-band energy / high-band energy."""
        low_mask = (freqs >= self.low_band[0]) & (freqs <= self.low_band[1])
        high_mask = (freqs >= self.high_band[0]) & (freqs <= self.high_band[1])
        low_energy = np.sum(psd[low_mask])
        high_energy = np.sum(psd[high_mask])
        if high_energy < 1e-12:
            return 0.0
        return float(low_energy / high_energy)
