"""Sliding Z-score standardizer with exponential moving statistics.

Per-channel statistics track the signal distribution over a ~2 s window
(controlled by *alpha*), making the standardizer robust to slow drift from
muscle fatigue or electrode impedance changes.
"""

import numpy as np


class SlidingStandardizer:
    """Per-channel sliding Z-score with exponential moving mean/variance.

    ``alpha = 0.001`` gives a time constant of ~1000 samples (2 s at 500 Hz).
    """

    def __init__(self,
                 n_channels: int = 8,
                 alpha: float = 0.001,
                 eps: float = 1e-6) -> None:
        self.alpha = float(alpha)
        self.eps = float(eps)
        self.n_channels = n_channels
        self.reset()

    def process(self, data: np.ndarray) -> np.ndarray:
        """Apply sliding Z-score to *data* (n_samples, n_channels).

        Each sample is standardized as ``(x - μ) / σ`` where μ and σ are
        updated sample-by-sample using exponential moving averages.
        """
        if data.size == 0:
            return data.astype(np.float32)

        result = np.empty_like(data, dtype=np.float32)
        mean = self._mean.copy()
        var = self._var.copy()
        alpha = self.alpha

        for i in range(len(data)):
            x = data[i].astype(np.float64)
            mean = (1.0 - alpha) * mean + alpha * x
            delta = x - mean
            var = (1.0 - alpha) * var + alpha * delta * delta
            std = np.sqrt(var)
            std = np.maximum(std, self.eps)
            result[i] = ((x - mean) / std).astype(np.float32)

        self._mean = mean
        self._var = var
        return result

    def reset(self) -> None:
        """Reset accumulated statistics (call on disconnect)."""
        self._mean: np.ndarray = np.zeros(self.n_channels, dtype=np.float64)
        self._var: np.ndarray = np.ones(self.n_channels, dtype=np.float64)

    @property
    def current_mean(self) -> np.ndarray:
        """Current per-channel mean (read-only, for debugging)."""
        return self._mean.copy()

    @property
    def current_std(self) -> np.ndarray:
        """Current per-channel std (read-only, for debugging)."""
        return np.sqrt(self._var)
