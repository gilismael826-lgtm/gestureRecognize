"""Time-frequency feature extraction for sEMG signals.

Uses Discrete Wavelet Transform (DWT) to decompose each channel into
frequency sub-bands and extract energy and entropy features.
"""

import numpy as np
import pywt


class TimeFreqExtractor:
    """Extract time-frequency features from windowed sEMG data via DWT.

    Input: ``(window_size, n_channels)`` array.
    Output: flat feature vector ``(n_features * n_channels,)``.

    Features (per sub-band, per channel):
      - Energy ratio (sub-band energy / total energy)
      - Entropy    (Shannon entropy of detail coefficients)

    The number of sub-bands equals *level* + 1 (detail coeffs + approximation).
    With default level=4, total features per channel = 5*2 = 10.

    >>> extractor = TimeFreqExtractor(n_channels=8, level=4)
    >>> data = np.random.randn(100, 8)
    >>> features = extractor.extract(data)
    >>> features.shape
    (80,)
    """

    def __init__(self,
                 n_channels: int = 8,
                 wavelet: str = 'db4',
                 level: int = 4) -> None:
        self.n_channels = n_channels
        self.wavelet = wavelet
        self.level = int(level)

    @property
    def n_sub_bands(self) -> int:
        """Number of sub-bands (detail coeffs + approximation)."""
        return self.level + 1

    @property
    def n_features_per_channel(self) -> int:
        """Number of features per channel (energy + entropy per sub-band)."""
        return self.n_sub_bands * 2

    @property
    def n_features(self) -> int:
        """Total number of features."""
        return self.n_features_per_channel * self.n_channels

    @property
    def feature_names(self) -> list[str]:
        """Full list of feature names."""
        names = []
        for ch in range(self.n_channels):
            for b in range(self.level):
                names.append(f"energy_D{b+1}_ch{ch}")
            names.append(f"energy_A{self.level}_ch{ch}")
            for b in range(self.level):
                names.append(f"entropy_D{b+1}_ch{ch}")
            names.append(f"entropy_A{self.level}_ch{ch}")
        return names

    def extract(self, data: np.ndarray) -> np.ndarray:
        """Extract all time-frequency features from *data*.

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
            feats = self._extract_channel(x)
            features.extend(feats)

        return np.array(features, dtype=np.float32)

    def _extract_channel(self, x: np.ndarray) -> list[float]:
        """Extract per-channel wavelet features. Returns list of floats."""
        # Determine max possible level for this signal length
        max_level = pywt.dwt_max_level(len(x), pywt.Wavelet(self.wavelet))
        level = min(self.level, max_level)
        if level < 1:
            # Not enough samples for DWT; return zeros
            n = self.n_features_per_channel
            return [0.0] * n

        coeffs = pywt.wavedec(x, self.wavelet, level=level)
        # coeffs = [cA_level, cD_level, cD_{level-1}, ..., cD_1]
        # Reorder to [cD_1, cD_2, ..., cD_level, cA_level] for consistency
        approx = coeffs[0]
        details = coeffs[1:][::-1]  # reverse so D1, D2, ..., D_level

        ordered_coeffs = details + [approx]

        # Total energy across all sub-bands
        energies = [np.sum(c ** 2) for c in ordered_coeffs]
        total_energy = sum(energies)

        features = []
        for energy in energies:
            ratio = energy / total_energy if total_energy > 1e-12 else 0.0
            features.append(float(ratio))

        for coeff in ordered_coeffs:
            entropy = self._shannon_entropy(coeff)
            features.append(float(entropy))

        return features

    @staticmethod
    def _shannon_entropy(coeff: np.ndarray) -> float:
        """Shannon entropy of coefficient distribution."""
        if len(coeff) == 0:
            return 0.0
        squared = coeff ** 2
        total = np.sum(squared)
        if total < 1e-12:
            return 0.0
        prob = squared / total
        # Only consider non-zero probabilities
        prob = prob[prob > 1e-12]
        return float(-np.sum(prob * np.log2(prob)))
