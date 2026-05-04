"""Load raw session data from JSON files."""

import json
import os
from dataclasses import dataclass, field

import numpy as np


@dataclass
class SessionData:
    """Parsed session data from a single recording session."""

    emg: np.ndarray = field(default_factory=lambda: np.empty((0, 8), dtype=np.float32))
    imu: np.ndarray = field(default_factory=lambda: np.empty((0, 9), dtype=np.float32))
    segments: list = field(default_factory=list)
    emg_rate: int = 500
    imu_rate: int = 50
    session_id: str = ""


class SessionLoader:
    """Load emg.json, imu.json, session.json from a session directory."""

    def load(self, session_dir: str) -> SessionData:
        """Load all data from a session directory.

        Args:
            session_dir: Path to session directory containing emg.json, imu.json, session.json.

        Returns:
            SessionData with parsed arrays and metadata.
        """
        emg_path = os.path.join(session_dir, "emg.json")
        imu_path = os.path.join(session_dir, "imu.json")
        session_path = os.path.join(session_dir, "session.json")

        with open(session_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        emg = self._load_emg(emg_path)
        imu = self._load_imu(imu_path)

        return SessionData(
            emg=emg,
            imu=imu,
            segments=meta.get("segments", []),
            emg_rate=meta.get("emg_rate", 500),
            imu_rate=meta.get("imu_rate", 50),
            session_id=meta.get("session_id", ""),
        )

    @staticmethod
    def _load_emg(path: str) -> np.ndarray:
        """Parse emg.json into (N, 8) float32 array."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not data:
            return np.empty((0, 8), dtype=np.float32)
        return np.array([frame["ch"] for frame in data], dtype=np.float32)

    @staticmethod
    def _load_imu(path: str) -> np.ndarray:
        """Parse imu.json into (M, 9) float32 array [acc, gyro, angle]."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not data:
            return np.empty((0, 9), dtype=np.float32)
        rows = []
        for pkt in data:
            rows.append(pkt["acc"] + pkt["gyro"] + pkt["angle"])
        return np.array(rows, dtype=np.float32)
