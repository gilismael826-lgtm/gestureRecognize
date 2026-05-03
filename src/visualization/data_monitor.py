"""Standalone data monitoring panel showing per-channel statistics in real time."""

from typing import Optional

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel,
                             QPushButton, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget)

_COLUMNS = ("Mean", "RMS", "Peak")


def _init_table(table: QTableWidget, row_labels: list[str]) -> None:
    """Populate a QTableWidget with static header and channel-name cells."""
    table.setColumnCount(1 + len(_COLUMNS))
    table.setRowCount(len(row_labels))
    table.setHorizontalHeaderLabels(["Ch"] + list(_COLUMNS))
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(
        QHeaderView.ResizeMode.Stretch)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

    for row, label in enumerate(row_labels):
        _set_cell(table, row, 0, label)
        for col in range(1, 4):
            _set_cell(table, row, col, "—")


def _set_cell(table: QTableWidget, row: int, col: int, text: str) -> None:
    item = QTableWidgetItem(text)
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled)
    table.setItem(row, col, item)


def _refresh_table(table: QTableWidget, data: np.ndarray) -> None:
    """Compute Mean/RMS/Peak from *data* and write to *table* cells."""
    if data.size == 0:
        return
    means = np.mean(data, axis=0)
    rms = np.sqrt(np.mean(data.astype(np.float64) ** 2, axis=0))
    peaks = np.max(np.abs(data), axis=0)
    for ch in range(data.shape[1]):
        table.item(ch, 1).setText(f"{means[ch]:.1f}")
        table.item(ch, 2).setText(f"{rms[ch]:.1f}")
        table.item(ch, 3).setText(f"{peaks[ch]:.1f}")


class DataMonitorPanel(QWidget):
    """Independent window with live EMG (8 ch) and IMU (9 ch) statistics."""

    _EMG_LABELS = [f"CH{i}" for i in range(1, 9)]
    _IMU_LABELS = ["Acc X", "Acc Y", "Acc Z",
                   "Gyro X", "Gyro Y", "Gyro Z",
                   "Pitch", "Roll", "Yaw"]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Data Monitor")
        self.resize(440, 580)
        self._paused = False

        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setCheckable(True)
        self._pause_btn.toggled.connect(self.set_paused)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Data Monitor"))
        top_row.addStretch()
        top_row.addWidget(self._pause_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)
        layout.addLayout(top_row)

        layout.addWidget(QLabel("EMG (8 channels)"))
        self._emg_table = QTableWidget()
        _init_table(self._emg_table, self._EMG_LABELS)
        layout.addWidget(self._emg_table)

        layout.addWidget(QLabel("IMU (9 channels)"))
        self._imu_table = QTableWidget()
        _init_table(self._imu_table, self._IMU_LABELS)
        layout.addWidget(self._imu_table)

    def set_paused(self, paused: bool) -> None:
        """Freeze/unfreeze statistics refresh."""
        self._paused = paused

    def update_data(self, data: np.ndarray) -> None:
        """Update EMG statistics from EMG buffer (window_samples, 8)."""
        if self._paused:
            return
        _refresh_table(self._emg_table, data)

    def update_imu_data(self, data: np.ndarray) -> None:
        """Update IMU statistics from IMU buffer (window_samples, 9)."""
        if self._paused:
            return
        _refresh_table(self._imu_table, data)
