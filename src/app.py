"""Application core: wires SerialManager, EMGFrameParser, and GUI together."""

import threading
from collections import deque
from typing import Optional

import numpy as np
from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from acquisition.parser import EMGDataPacket, EMGFrameParser
from acquisition.serial_port import SerialManager
from preprocessing.filter import EMGFilter
from preprocessing.normalization import MinMaxNormalizer
from preprocessing.standardization import SlidingStandardizer


class EMGApplication(QObject):
    """Central coordinator for data acquisition and GUI updates.

    Serial read thread → Parser → pending deque → QTimer drain → buffers → GUI.
    """

    # Emitted at 50 Hz with current buffer snapshots for GUI consumption
    emg_updated = pyqtSignal(np.ndarray)   # (window, 8) float32
    imu_updated = pyqtSignal(np.ndarray)   # (window, 9) float32
    connection_changed = pyqtSignal(bool)
    battery_updated = pyqtSignal(int)
    # Per-packet raw data for recording (emitted at ~50 Hz, 1 packet at a time)
    emg_packet = pyqtSignal(np.ndarray)    # (10, 8) float32 — raw EMG
    imu_packet = pyqtSignal(np.ndarray)    # (9,) float32 — raw IMU

    def __init__(self,
                 emg_window: int = 1000,
                 imu_window: int = 100,
                 refresh_interval: int = 20) -> None:
        super().__init__()
        self._serial_mgr = SerialManager()
        self._parser = EMGFrameParser()
        self._pending: deque[EMGDataPacket] = deque()

        # Buffers written by main thread (QTimer), read by GUI
        self.emg_buffer = np.zeros((emg_window, 8), dtype=np.float32)
        self.imu_buffer = np.zeros((imu_window, 9), dtype=np.float32)

        self._serial_mgr.set_data_callback(self._on_raw_data)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._flush)
        self._timer.setInterval(refresh_interval)

        self._filter = EMGFilter()
        self._standardizer = SlidingStandardizer()
        self._normalizer = MinMaxNormalizer()
        self._filter_enabled = False
        self._zscore_enabled = False
        self._normalize_enabled = False

        self._scan_thread: Optional[threading.Thread] = None
        self._debug_tick = 0

    # ---- serial management (called from GUI) ----

    def scan_ports(self) -> list[str]:
        """Return available serial ports. Runs synchronously (fast)."""
        return self._serial_mgr.scan_ports()

    def scan_ports_async(self, callback) -> None:
        """Scan ports in a background thread, calls callback(ports)."""
        def _work() -> None:
            ports = self._serial_mgr.scan_ports()
            callback(ports)
        self._scan_thread = threading.Thread(target=_work, daemon=True)
        self._scan_thread.start()

    def connect(self, port: str, baudrate: int = 115200) -> bool:
        ok = self._serial_mgr.connect(port, baudrate)
        if ok:
            self._timer.start()
            self.connection_changed.emit(True)
        return ok

    def disconnect(self) -> None:
        self._timer.stop()
        self._serial_mgr.disconnect()
        self._parser.reset()
        self._pending.clear()
        self._filter.reset()
        self._standardizer.reset()
        self._normalizer.reset()
        self.connection_changed.emit(False)

    @property
    def is_connected(self) -> bool:
        return self._serial_mgr.is_connected

    def set_filter_enabled(self, enabled: bool) -> None:
        self._filter_enabled = enabled

    def set_zscore_enabled(self, enabled: bool) -> None:
        self._zscore_enabled = enabled

    def set_normalize_enabled(self, enabled: bool) -> None:
        self._normalize_enabled = enabled

    def resize_emg_buffer(self, new_samples: int) -> None:
        """Resize EMG buffer, preserving recent data on shrink, zero-padding on grow."""
        if new_samples == self.emg_buffer.shape[0]:
            return
        if new_samples > self.emg_buffer.shape[0]:
            pad = new_samples - self.emg_buffer.shape[0]
            self.emg_buffer = np.pad(self.emg_buffer, ((pad, 0), (0, 0)))
        else:
            self.emg_buffer = self.emg_buffer[-new_samples:].copy()

    def resize_imu_buffer(self, new_samples: int) -> None:
        """Resize IMU buffer, preserving recent data on shrink, zero-padding on grow."""
        if new_samples == self.imu_buffer.shape[0]:
            return
        if new_samples > self.imu_buffer.shape[0]:
            pad = new_samples - self.imu_buffer.shape[0]
            self.imu_buffer = np.pad(self.imu_buffer, ((pad, 0), (0, 0)))
        else:
            self.imu_buffer = self.imu_buffer[-new_samples:].copy()

    # ---- internals ----

    def _on_raw_data(self, data: bytes) -> None:
        """Called from serial read thread. Only appends to deque (GIL-safe)."""
        packets = self._parser.feed_data(data)
        for pkt in packets:
            self._pending.append(pkt)

    def _flush(self) -> None:
        """Called by QTimer in main thread. Drains pending packets, updates buffers, emits signals."""
        if not self._pending:
            return

        emg = self.emg_buffer
        imu = self.imu_buffer
        n_emg_window = len(emg)
        n_imu_window = len(imu)
        frames_per_pkt = 10
        last_battery = 0

        self._debug_tick += 1
        first_pkt = self._pending[0] if self._pending else None

        while self._pending:
            pkt = self._pending.popleft()

            # EMG preprocessing (per-packet, preserves state)
            raw_emg = np.array(pkt.emg, dtype=np.float32)
            raw_imu = np.array(pkt.imu_array, dtype=np.float32)
            self.emg_packet.emit(raw_emg)
            self.imu_packet.emit(raw_imu)

            new_emg = raw_emg.copy()
            if self._filter_enabled:
                new_emg = self._filter.process(new_emg)
            if self._normalize_enabled:
                new_emg = self._normalizer.process(new_emg)
            elif self._zscore_enabled:
                new_emg = self._standardizer.process(new_emg)

            # EMG: roll and write 10 frames
            emg[:] = np.roll(emg, -frames_per_pkt, axis=0)
            emg[-frames_per_pkt:] = new_emg

            # IMU: roll and write 1 frame
            imu[:] = np.roll(imu, -1, axis=0)
            imu[-1] = pkt.imu_array

            last_battery = pkt.battery

        self.emg_updated.emit(emg)
        self.imu_updated.emit(imu)
        self.battery_updated.emit(last_battery)

        if self._debug_tick % 50 == 0 and first_pkt is not None:
            ch0_10 = [first_pkt.emg[i][0] for i in range(10)]
            avg = sum(ch0_10) / 10
            print(f"  [DEBUG] EMG CH1 raw (10 frames): {ch0_10}  avg={avg:.1f}"
                  f"  acc={first_pkt.acc}  battery={first_pkt.battery}")
