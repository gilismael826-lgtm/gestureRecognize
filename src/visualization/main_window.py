"""Main window: integrates control panel, EMG plot, and IMU plot."""

from typing import TYPE_CHECKING, Optional

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QMainWindow, QSplitter, QStatusBar,
                             QVBoxLayout, QWidget)

from visualization.control_panel import ControlPanel
from visualization.data_monitor import DataMonitorPanel
from visualization.emg_plot import EMGPlotWidget
from visualization.imu_plot import IMUPlotWidget

if TYPE_CHECKING:
    from app import EMGApplication


class MainWindow(QMainWindow):
    """Top-level window with ControlPanel + EMG/IMU splitter layout."""

    def __init__(self,
                 emg_window: int = 1000,
                 imu_window: int = 100,
                 window_seconds: float = 2.0) -> None:
        super().__init__()
        self.setWindowTitle("sEMG Gesture Recognition")
        self.resize(1400, 900)

        self._app: Optional[EMGApplication] = None
        self._emg_rate = 500
        self._imu_rate = 50

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(4, 4, 4, 4)
        root_layout.setSpacing(4)

        # Control panel
        self.control_panel = ControlPanel()
        root_layout.addWidget(self.control_panel)

        # EMG (left) / IMU (right) splitter
        self._emg_widget = EMGPlotWidget(
            window_samples=emg_window, window_seconds=window_seconds)
        self._imu_widget = IMUPlotWidget(
            window_samples=imu_window, window_seconds=window_seconds)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._emg_widget)
        splitter.addWidget(self._imu_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        root_layout.addWidget(splitter, stretch=1)

        # Status bar
        self._status_bar = QStatusBar()
        self._status_bar.showMessage("Ready")
        self.setStatusBar(self._status_bar)

        self._last_emg_y = 256
        self._last_imu_y = 256

        self._monitor: Optional[DataMonitorPanel] = None

        # Wire control panel signals (Y-axis and buttons)
        self.control_panel.pause_clicked.connect(self._on_pause)
        self.control_panel.auto_scale_toggled.connect(self._on_auto_scale_toggled)
        self.control_panel.emg_y_changed.connect(self._on_emg_y_changed)
        self.control_panel.imu_y_changed.connect(self._on_imu_y_changed)
        self.control_panel.filter_toggled.connect(self._on_filter_toggled)
        self.control_panel.zscore_toggled.connect(self._on_zscore_toggled)
        self.control_panel.normalize_toggled.connect(self._on_normalize_toggled)
        self.control_panel.monitor_toggled.connect(self._on_monitor_toggled)
        # X-axis wired in set_emg_app (needs app reference)

    def set_emg_app(self, app: "EMGApplication",
                    emg_rate: int = 500,
                    imu_rate: int = 50) -> None:
        """Wire X-axis signals now that the app reference is available."""
        self._app = app
        self._emg_rate = emg_rate
        self._imu_rate = imu_rate
        self.control_panel.emg_x_changed.connect(self._on_emg_x_changed)
        self.control_panel.imu_x_changed.connect(self._on_imu_x_changed)

        # Data monitor (hidden until user toggles)
        self._monitor = DataMonitorPanel()
        app.emg_updated.connect(self._monitor.update_data)
        app.imu_updated.connect(self._monitor.update_imu_data)

    # ---- public API called by EMGApplication ----

    def update_emg_data(self, data: np.ndarray) -> None:
        self._emg_widget.update_data(data)

    def update_imu_data(self, data: np.ndarray) -> None:
        self._imu_widget.update_data(data)

    def set_connection_status(self, connected: bool) -> None:
        self.control_panel.set_connection_status(connected)
        if connected:
            self._status_bar.showMessage("Connected")
        else:
            self._status_bar.showMessage("Disconnected")

    def set_battery(self, level: int) -> None:
        self.control_panel.set_battery(level)

    def set_ports(self, ports: list[str]) -> None:
        self.control_panel.set_ports(ports)

    # ---- internals ----

    def _on_pause(self, paused: bool) -> None:
        self._emg_widget.set_paused(paused)
        self._imu_widget.set_paused(paused)
        self._status_bar.showMessage("Paused" if paused else "Running")

    def _on_emg_y_changed(self, amplitude: float) -> None:
        self._last_emg_y = amplitude
        self._emg_widget.set_y_range(amplitude)

    def _on_imu_y_changed(self, amplitude: float) -> None:
        self._last_imu_y = amplitude
        self._imu_widget.set_y_range(amplitude)

    def _on_filter_toggled(self, enabled: bool) -> None:
        if self._app is not None:
            self._app.set_filter_enabled(enabled)
        self._auto_adjust_emg_y()

    def _on_zscore_toggled(self, enabled: bool) -> None:
        if self._app is not None:
            self._app.set_zscore_enabled(enabled)
        self._auto_adjust_emg_y()

    def _on_normalize_toggled(self, enabled: bool) -> None:
        if self._app is not None:
            self._app.set_normalize_enabled(enabled)
        self._auto_adjust_emg_y()

    def _auto_adjust_emg_y(self) -> None:
        """Set EMG Y-axis range based on the highest active processing stage."""
        cp = self.control_panel
        if cp._normalize_btn.isChecked():
            y = 1.0
        elif cp._zscore_btn.isChecked():
            y = 5.0
        else:
            y = 256.0
        self._last_emg_y = y
        self._emg_widget.set_y_range(y)
        cp.set_emg_y_value(y)

    def _on_monitor_toggled(self, enabled: bool) -> None:
        if self._monitor is not None:
            self._monitor.setVisible(enabled)

    def _on_auto_scale_toggled(self, enabled: bool) -> None:
        if enabled:
            self._emg_widget.auto_scale()
            self._imu_widget.auto_scale()
        else:
            self._emg_widget.set_y_range(self._last_emg_y)
            self._imu_widget.set_y_range(self._last_imu_y)

    def _on_emg_x_changed(self, seconds: float) -> None:
        samples = int(seconds * self._emg_rate)
        if self._app is not None:
            self._app.resize_emg_buffer(samples)
        self._emg_widget.set_window(seconds, samples)

    def _on_imu_x_changed(self, seconds: float) -> None:
        samples = int(seconds * self._imu_rate)
        if self._app is not None:
            self._app.resize_imu_buffer(samples)
        self._imu_widget.set_window(seconds, samples)
