import json
import os
import time
from typing import Optional

import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal


class GestureRecorder(QObject):
    """Accumulate raw EMG and IMU data during a recording session.

    Receives per-packet data via ``feed_emg()`` / ``feed_imu()``, buffers
    in memory, and saves all data to disk when ``finish()`` is called.

    Annotations are built incrementally via ``add_segment()`` calls
    (driven by the SessionController state machine).
    """

    session_saved = pyqtSignal(str)

    def __init__(self, save_dir: str, session_id: str) -> None:
        super().__init__()
        self._save_dir = os.path.join(save_dir, session_id)
        self._session_id = session_id
        self._emg_chunks: list[np.ndarray] = []
        self._imu_chunks: list[np.ndarray] = []
        self._emg_ts: list[float] = []       # per-packet perf_counter (relative)
        self._imu_ts: list[float] = []       # per-packet perf_counter (relative)
        self._segments: list[dict] = []
        self._emg_rate = 500
        self._imu_rate = 50
        self._emg_total = 0
        self._imu_total = 0
        self._created_utc = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        self._start_unix = time.time()
        self._t0 = time.perf_counter()
        self._gesture_names: list[str] = []
        self._finished = False

    def set_gesture_names(self, names: list[str]) -> None:
        self._gesture_names = list(names)

    def feed_emg(self, data: np.ndarray) -> None:
        self._emg_chunks.append(np.asarray(data, dtype=np.float32))
        self._emg_ts.append(time.perf_counter() - self._t0)
        self._emg_total += data.shape[0]

    def feed_imu(self, data: np.ndarray) -> None:
        self._imu_chunks.append(np.asarray(data, dtype=np.float32))
        self._imu_ts.append(time.perf_counter() - self._t0)
        self._imu_total += 1

    def add_segment(self, start_sample: int, end_sample: int,
                    gesture_id: int, gesture_name: str, phase: str) -> None:
        seg = {
            "start_sample": start_sample,
            "end_sample": end_sample,
            "gesture_id": gesture_id,
            "gesture_name": gesture_name,
            "phase": phase,
        }
        # Attach timestamps if we have enough packet data
        if self._emg_ts:
            pkt_start = start_sample // 10
            pkt_end = min((end_sample - 1) // 10, len(self._emg_ts) - 1)
            seg["start_time"] = round(self._emg_ts[pkt_start], 6)
            seg["end_time"] = round(self._emg_ts[pkt_end], 6)
        self._segments.append(seg)

    @property
    def emg_total_samples(self) -> int:
        return self._emg_total

    @property
    def is_finished(self) -> bool:
        return self._finished

    def finish(self) -> Optional[str]:
        if self._finished or not self._emg_chunks:
            return None
        self._finished = True
        try:
            os.makedirs(self._save_dir, exist_ok=True)

            emg = np.concatenate(self._emg_chunks, axis=0)
            imu = np.stack(self._imu_chunks, axis=0)

            # Build per-frame EMG timestamps (10 frames/packet, 2 ms apart)
            emg_frame_ts: list[float] = []
            for k, pkt_t in enumerate(self._emg_ts):
                base = round(pkt_t, 6)
                for i in range(10):
                    emg_frame_ts.append(round(base + i * 0.002, 6))

            # Write emg.json: [{t, ch}, ...]
            emg_list = emg.tolist()
            with open(os.path.join(self._save_dir, "emg.json"), "w", encoding="utf-8") as f:
                f.write("[")
                for idx in range(len(emg_list)):
                    if idx > 0:
                        f.write(",")
                    json.dump({"t": emg_frame_ts[idx], "ch": emg_list[idx]}, f, ensure_ascii=False)
                f.write("]")

            # Write imu.json: [{t, acc, gyro, angle}, ...]
            imu_list = imu.tolist()
            with open(os.path.join(self._save_dir, "imu.json"), "w", encoding="utf-8") as f:
                f.write("[")
                for idx in range(len(imu_list)):
                    if idx > 0:
                        f.write(",")
                    row = imu_list[idx]
                    pkt_t = round(self._imu_ts[idx], 6) if idx < len(self._imu_ts) else 0.0
                    json.dump({
                        "t": pkt_t,
                        "acc": row[0:3],
                        "gyro": row[3:6],
                        "angle": row[6:9],
                    }, f, ensure_ascii=False)
                f.write("]")

            session = {
                "session_id": self._session_id,
                "created": self._created_utc,
                "start_unix": round(self._start_unix, 6),
                "emg_rate": self._emg_rate,
                "imu_rate": self._imu_rate,
                "emg_frames_per_packet": 10,
                "emg_total_samples": self._emg_total,
                "imu_total_packets": self._imu_total,
                "gestures_used": self._gesture_names,
                "duration_s": round(self._emg_ts[-1], 3) if self._emg_ts else 0.0,
                "segments": self._segments,
            }
            with open(os.path.join(self._save_dir, "session.json"),
                      "w", encoding="utf-8") as f:
                json.dump(session, f, ensure_ascii=False, indent=2)

            self.session_saved.emit(self._save_dir)
            return self._save_dir
        except OSError:
            return None

    def discard(self) -> None:
        self._emg_chunks.clear()
        self._imu_chunks.clear()
        self._emg_ts.clear()
        self._imu_ts.clear()
        self._segments.clear()
        self._emg_total = 0
        self._imu_total = 0