"""9-channel IMU waveform display (Acc×3, Gyro×3, Angle×3)."""

import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import QVBoxLayout, QWidget

IMU_LABELS = ['AccX', 'AccY', 'AccZ',
              'GyroX', 'GyroY', 'GyroZ',
              'Pitch', 'Roll', 'Yaw']

SECTION_COLORS = [
    (100, 200, 255),   # Acc - light blue
    (255, 180, 50),    # Gyro - orange
    (180, 130, 255),   # Angle - purple
]

DEFAULT_Y_RANGE = 256


class IMUPlotWidget(QWidget):
    """9-channel IMU rolling waveform display.

    Channels are grouped: Acc(1-3), Gyro(4-6), Angle(7-9).
    """

    def __init__(self, window_samples: int = 100,
                 window_seconds: float = 2.0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._window_samples = window_samples
        self._paused = False

        self._time_axis = np.linspace(0, window_seconds, window_samples,
                                      dtype=np.float32)

        self._glw = pg.GraphicsLayoutWidget()
        self._glw.setBackground('k')

        self._plots: list[pg.PlotItem] = []
        self._curves: list[pg.PlotDataItem] = []

        for i in range(9):
            plot = self._glw.addPlot(row=i, col=0)
            plot.setLabel('left', IMU_LABELS[i], color=(200, 200, 200))
            plot.setYRange(-DEFAULT_Y_RANGE, DEFAULT_Y_RANGE)
            plot.showGrid(x=True, y=True, alpha=0.3)
            plot.getAxis('left').setWidth(45)
            if i < 8:
                plot.getAxis('bottom').setStyle(showValues=False)
            else:
                plot.setLabel('bottom', 'Time', units='s')

            # Color by section
            section = i // 3
            color = SECTION_COLORS[section]
            curve = plot.plot(pen=pg.mkPen(color=color, width=1))
            self._plots.append(plot)
            self._curves.append(curve)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._glw)

    def update_data(self, data: np.ndarray) -> None:
        """Push new buffer data to all 9 curves."""
        if self._paused or data.shape[0] != self._window_samples:
            return
        for i, curve in enumerate(self._curves):
            curve.setData(self._time_axis, data[:, i])

    def set_window(self, seconds: float, samples: int) -> None:
        self._window_samples = samples
        self._time_axis = np.linspace(0, seconds, samples, dtype=np.float32)
        for plot in self._plots:
            plot.setXRange(0, seconds)

    def set_x_range(self, seconds: float) -> None:
        self._time_axis = np.linspace(0, seconds, self._window_samples,
                                      dtype=np.float32)
        for plot in self._plots:
            plot.setXRange(0, seconds)

    def set_y_range(self, amplitude: float) -> None:
        for plot in self._plots:
            plot.setYRange(-amplitude, amplitude)

    def set_paused(self, paused: bool) -> None:
        self._paused = paused

    def auto_scale(self) -> None:
        for plot in self._plots:
            plot.enableAutoRange(axis='y')
