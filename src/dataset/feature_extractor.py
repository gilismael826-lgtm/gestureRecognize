"""Batch feature extraction from windows."""

import numpy as np

from .window import Window
from feature.time_domain import TimeDomainExtractor
from feature.freq_domain import FreqDomainExtractor
from feature.time_freq import TimeFreqExtractor


class FeatureExtractor:
    """Extract feature vectors from windows using the feature module."""

    def __init__(self, n_channels: int = 8, fs: float = 500.0) -> None:
        self._n_channels = n_channels
        self._fs = fs
        self._td = TimeDomainExtractor(n_channels=n_channels)
        self._fd = FreqDomainExtractor(fs=fs, n_channels=n_channels)
        self._tf = TimeFreqExtractor(n_channels=n_channels)

    @property
    def feature_names(self) -> list[str]:
        """Combined feature names from all extractors."""
        return self._td.feature_names + self._fd.feature_names + self._tf.feature_names

    @property
    def n_features(self) -> int:
        """Total feature dimension."""
        return self._td.n_features + self._fd.n_features + self._tf.n_features

    def extract_batch(self, windows: list[Window]) -> tuple[np.ndarray, list[str]]:
        """Extract features from a list of windows.

        Args:
            windows: List of Window objects, each with data (channels, window_len).

        Returns:
            (X, feature_names) where X is (N, n_features) float32.
        """
        names = self.feature_names
        if not windows:
            return np.empty((0, len(names)), dtype=np.float32), names

        features = []
        for w in windows:
            # Transpose back to (window_len, channels) for extractors
            data = w.data.T  # (window_len, channels)
            td = self._td.extract(data)
            fd = self._fd.extract(data)
            tf = self._tf.extract(data)
            features.append(np.concatenate([td, fd, tf]))

        return np.array(features, dtype=np.float32), names
