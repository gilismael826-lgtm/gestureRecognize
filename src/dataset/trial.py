"""Extract labeled trials from session segments."""

from dataclasses import dataclass

import numpy as np

from .loader import SessionData


@dataclass
class Trial:
    """A raw trial extracted from session data."""

    name: str           # gesture name
    index: int          # trial index within this gesture
    emg: np.ndarray     # (n_samples, 8)
    imu: np.ndarray     # (n_packets, 9)


@dataclass
class ProcessedTrial:
    """A preprocessed trial ready for saving and windowing."""

    name: str           # gesture name
    index: int          # trial index
    data: np.ndarray    # (n_samples, channels) preprocessed


class TrialExtractor:
    """Extract active trials from session segments."""

    def extract(self, data: SessionData, data_type: str) -> list[Trial]:
        """Extract trials where phase == 'active'.

        Args:
            data: Parsed session data.
            data_type: 'emg' or 'imu'.

        Returns:
            List of Trial objects.
        """
        active_segments = [s for s in data.segments if s.get("phase") == "active"]
        # Group by gesture name for indexing
        counters: dict[str, int] = {}
        trials: list[Trial] = []

        for seg in active_segments:
            name = seg["gesture_name"]
            idx = counters.get(name, 0)
            counters[name] = idx + 1

            start = seg["start_sample"]
            end = seg["end_sample"]

            emg_slice = data.emg[start:end] if len(data.emg) > 0 else np.empty((0, 8), dtype=np.float32)

            # IMU: convert EMG sample indices to IMU packet indices
            imu_start = start // 10
            imu_end = end // 10
            imu_slice = data.imu[imu_start:imu_end] if len(data.imu) > 0 else np.empty((0, 9), dtype=np.float32)

            trials.append(Trial(name=name, index=idx, emg=emg_slice, imu=imu_slice))

        return trials
