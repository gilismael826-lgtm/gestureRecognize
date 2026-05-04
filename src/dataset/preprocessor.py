"""Preprocess trials: filter + normalize."""

import numpy as np

from .config import PipelineConfig
from .trial import Trial, ProcessedTrial
from preprocessing.filter import EMGFilter


class TrialPreprocessor:
    """Apply filtering and normalization to each trial independently.

    Uses trial-level min-max normalization (not streaming EMA) to avoid
    cold-start artifacts when processing trials independently.
    """

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config

    def process_emg(self, trial: Trial) -> ProcessedTrial:
        """EMG: bandpass + notch filter → normalize to [-1, 1].

        Each trial is processed independently.
        """
        data = trial.emg  # (n_samples, 8)
        if len(data) == 0:
            return ProcessedTrial(name=trial.name, index=trial.index, data=data)

        # Filter
        filt = EMGFilter(
            fs=500.0,
            bp_low=self._config.emg_filter_low,
            bp_high=self._config.emg_filter_high,
            notch_low=self._config.notch_freq - 1.0,
            notch_high=self._config.notch_freq + 1.0,
        )
        filtered = filt.process(data)

        # Normalize per-channel to [-1, 1] using trial-level min/max
        normalized = self._normalize(filtered)

        return ProcessedTrial(name=trial.name, index=trial.index, data=normalized)

    def process_imu(self, trial: Trial) -> ProcessedTrial:
        """IMU: normalize only (no filtering).

        Each trial is processed independently.
        """
        data = trial.imu  # (n_samples, 9)
        if len(data) == 0:
            return ProcessedTrial(name=trial.name, index=trial.index, data=data)

        normalized = self._normalize(data)
        return ProcessedTrial(name=trial.name, index=trial.index, data=normalized)

    @staticmethod
    def _normalize(data: np.ndarray) -> np.ndarray:
        """Per-channel min-max normalization to [-1, 1]."""
        ch_min = data.min(axis=0)
        ch_max = data.max(axis=0)
        denom = np.maximum(ch_max - ch_min, 1e-6)
        return (2.0 * (data - ch_min) / denom - 1.0).astype(np.float32)
