"""Sliding window generation with RMS-based activation trimming."""

from dataclasses import dataclass

import numpy as np

from .config import PipelineConfig
from .trial import ProcessedTrial


@dataclass
class Window:
    """A single windowed sample."""

    label: str          # gesture name
    data: np.ndarray    # (channels, window_len)


class WindowGenerator:
    """Generate sliding windows from preprocessed trials.

    Trims inactive regions using RMS activation detection before windowing.
    """

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config

    def generate(self, trial: ProcessedTrial, sample_rate: int) -> list[Window]:
        """Generate windows from a single preprocessed trial.

        Args:
            trial: Preprocessed trial with data (n_samples, channels).
            sample_rate: Sampling rate (500 for EMG, 50 for IMU).

        Returns:
            List of Window objects.
        """
        data = trial.data  # (n_samples, channels)
        if len(data) == 0:
            return []

        window_len = self._config.window_ms * sample_rate // 1000
        step_len = self._config.step_ms * sample_rate // 1000

        if window_len <= 0 or step_len <= 0:
            return []
        if len(data) < window_len:
            return []

        # RMS activation detection
        start_idx, end_idx = self._trim_by_rms(data, window_len, step_len)
        if start_idx >= end_idx:
            return []

        # Sliding window
        windows: list[Window] = []
        for i in range(start_idx, end_idx - window_len + 1, step_len):
            w = data[i:i + window_len]          # (window_len, channels)
            windows.append(Window(label=trial.name, data=w.T))  # (channels, window_len)

        return windows

    def _trim_by_rms(self, data: np.ndarray, window_len: int, step_len: int) -> tuple[int, int]:
        """Find active region using per-window RMS.

        Returns (start_idx, end_idx) of the active region.
        """
        n_samples = len(data)
        threshold = self._config.rms_threshold
        n_channels = data.shape[1]

        first_active = -1
        last_active = -1

        for i in range(0, n_samples - window_len + 1, step_len):
            w = data[i:i + window_len]  # (window_len, channels)
            # RMS per channel
            rms = np.sqrt(np.mean(w ** 2, axis=0))  # (channels,)
            # Any channel active
            if np.any(rms > threshold):
                if first_active < 0:
                    first_active = i
                last_active = i

        if first_active < 0:
            return 0, 0

        # end_idx is the end of the last active window
        end_idx = last_active + window_len
        return first_active, end_idx
