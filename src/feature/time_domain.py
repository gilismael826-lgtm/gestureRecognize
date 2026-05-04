"""Time-domain feature extraction for sEMG signals.

Computes per-channel statistical features from a fixed-length window of EMG data.
Commonly used features in sEMG pattern recognition: MAV, RMS, WL, ZC, SSC, VAR, IEMG.
"""

import numpy as np


class TimeDomainExtractor:
    """Extract time-domain features from windowed sEMG data.

    Input: ``(window_size, n_channels)`` array.
    Output: flat feature vector ``(n_features * n_channels,)``.

    Features (per channel):
      - MAV  (Mean Absolute Value)
      - RMS  (Root Mean Square)
      - WL   (Waveform Length)
      - ZC   (Zero Crossing count)
      - SSC  (Slope Sign Change count)
      - VAR  (Variance)
      - IEMG (Integrated EMG)

    >>> extractor = TimeDomainExtractor(n_channels=8)
    >>> data = np.random.randn(100, 8)
    >>> features = extractor.extract(data)
    >>> features.shape
    (56,)
    """

    FEATURE_NAMES = ["MAV", "RMS", "WL", "ZC", "SSC", "VAR", "IEMG"]

    def __init__(self,
                 n_channels: int = 8,
                 zc_threshold: float = 1e-6,
                 ssc_threshold: float = 1e-6) -> None:
        self.n_channels = n_channels
        self.zc_threshold = float(zc_threshold)
        self.ssc_threshold = float(ssc_threshold)

    @property
    def n_features(self) -> int:
        """Total number of features (n_features_per_channel * n_channels)."""
        return len(self.FEATURE_NAMES) * self.n_channels

    @property
    def feature_names(self) -> list[str]:
        """Full list of feature names, one per vector element."""
        return [f"{name}_ch{i}" for name in self.FEATURE_NAMES
                for i in range(self.n_channels)]

    def extract(self, data: np.ndarray) -> np.ndarray:
        """Extract all time-domain features from *data*.

        Args:
            data: ``(window_size, n_channels)`` EMG window.

        Returns:
            Flat feature vector ``(n_features_total,)``.
        """
        if data.size == 0:
            return np.empty(0, dtype=np.float32)

        features = []
        for ch in range(self.n_channels):
            x = data[:, ch].astype(np.float64)
            features.append(self._mav(x))
            features.append(self._rms(x))
            features.append(self._wl(x))
            features.append(self._zc(x))
            features.append(self._ssc(x))
            features.append(self._var(x))
            features.append(self._iemg(x))

        return np.array(features, dtype=np.float32)

    def extract_matrix(self, data: np.ndarray) -> np.ndarray:
        """Extract features and return as ``(n_feature_types, n_channels)`` matrix.

        Rows correspond to feature types (MAV, RMS, ...), columns to channels.
        """
        if data.size == 0:
            return np.empty((len(self.FEATURE_NAMES), 0), dtype=np.float32)

        result = np.empty((len(self.FEATURE_NAMES), self.n_channels), dtype=np.float32)
        for ch in range(self.n_channels):
            x = data[:, ch].astype(np.float64)
            result[0, ch] = self._mav(x)
            result[1, ch] = self._rms(x)
            result[2, ch] = self._wl(x)
            result[3, ch] = self._zc(x)
            result[4, ch] = self._ssc(x)
            result[5, ch] = self._var(x)
            result[6, ch] = self._iemg(x)
        return result

    # ---- per-feature implementations ----

    @staticmethod
    def _mav(x: np.ndarray) -> float:
        return float(np.mean(np.abs(x)))

    @staticmethod
    def _rms(x: np.ndarray) -> float:
        return float(np.sqrt(np.mean(x ** 2)))

    @staticmethod
    def _wl(x: np.ndarray) -> float:
        return float(np.sum(np.abs(np.diff(x))))

    def _zc(self, x: np.ndarray) -> int:
        """Zero crossing count with hysteresis threshold."""
        thresh = self.ssc_threshold  # reuse for SSC below, but same idea
        # Use a threshold relative to signal range to reject noise
        rng = float(np.max(x) - np.min(x))
        if rng < self.zc_threshold:
            return 0
        thresh = max(self.zc_threshold, 0.01 * rng)
        count = 0
        for i in range(len(x) - 1):
            if (x[i] > thresh and x[i + 1] < -thresh) or \
               (x[i] < -thresh and x[i + 1] > thresh):
                count += 1
        return count

    def _ssc(self, x: np.ndarray) -> int:
        """Slope sign change count."""
        rng = float(np.max(x) - np.min(x))
        if rng < self.ssc_threshold:
            return 0
        thresh = max(self.ssc_threshold, 0.01 * rng)
        count = 0
        for i in range(1, len(x) - 1):
            diff1 = x[i] - x[i - 1]
            diff2 = x[i] - x[i + 1]
            if diff1 * diff2 > 0 and \
               (abs(diff1) > thresh or abs(diff2) > thresh):
                count += 1
        return count

    @staticmethod
    def _var(x: np.ndarray) -> float:
        return float(np.var(x))

    @staticmethod
    def _iemg(x: np.ndarray) -> float:
        return float(np.sum(np.abs(x)))
