"""Sliding min-max normalizer that scales each channel into [-1, 1].

Uses exponential moving min/max to adapt to slow signal-level drift without
requiring MVC calibration. Bi-polar output matches the physical nature of sEMG
signals — rest ≈ 0, activation swings both positive and negative.
"""

import numpy as np


class MinMaxNormalizer:
    """Per-channel min-max scaling to [-1, 1] with sliding min/max tracking.

    ``alpha = 0.01`` gives a time constant of ~100 samples (0.2 s at 500 Hz).
    Min only decreases when new data is lower; max only increases when new
    data is higher — directionality prevents range collapse.
    """

    def __init__(self,
                 n_channels: int = 8,
                 alpha: float = 0.01,
                 eps: float = 1e-6) -> None:
        self.alpha = float(alpha)
        self.eps = float(eps)
        self.n_channels = n_channels
        self._warmup: bool = True
        self.reset()

    def process(self, data: np.ndarray) -> np.ndarray:
        """Scale *data* (n_samples, n_channels) into [-1, 1] per channel."""
        if data.size == 0:
            return data.astype(np.float32)

        result = np.empty_like(data, dtype=np.float32)
        x_min = self._min.copy()
        x_max = self._max.copy()
        alpha = self.alpha

        for i in range(len(data)):
            x = data[i].astype(np.float64)

            if self._warmup:
                # First sample: seed min/max with current value
                x_min = x.copy()
                x_max = x.copy()
                self._warmup = False
            else:
                # Directional EMA: min only goes down, max only goes up
                x_min = np.where(x < x_min,
                                 (1.0 - alpha) * x_min + alpha * x,
                                 x_min)
                x_max = np.where(x > x_max,
                                 (1.0 - alpha) * x_max + alpha * x,
                                 x_max)

            denom = np.maximum(x_max - x_min, self.eps)
            result[i] = (2.0 * (x - x_min) / denom - 1.0).astype(np.float32)

        self._min = x_min
        self._max = x_max
        return result

    def reset(self) -> None:
        """Reset accumulated min/max (call on disconnect)."""
        self._min: np.ndarray = np.zeros(self.n_channels, dtype=np.float64)
        self._max: np.ndarray = np.ones(self.n_channels, dtype=np.float64)
        self._warmup = True

    @property
    def current_min(self) -> np.ndarray:
        """Current per-channel minimum estimate (read-only)."""
        return self._min.copy()

    @property
    def current_max(self) -> np.ndarray:
        """Current per-channel maximum estimate (read-only)."""
        return self._max.copy()
