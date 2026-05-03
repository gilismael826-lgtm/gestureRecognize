"""8-channel EMG waveform display using pyqtgraph."""

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QVBoxLayout, QWidget


CHANNEL_COLORS = [
    (0, 200, 100),    # green
    (100, 200, 255),  # light blue
    (255, 180, 50),   # orange
    (255, 100, 100),  # red
    (180, 130, 255),  # purple
    (255, 255, 100),  # yellow
    (100, 255, 200),  # mint
    (255, 150, 200),  # pink
]

DEFAULT_Y_RANGE = 256


class EMGPlotWidget(QWidget):
    """8-channel EMG rolling waveform display.

    Uses a vertical stack of pyqtgraph PlotItems inside a GraphicsLayoutWidget.
    Data flows in via update_data() — typically called from QTimer at 50 Hz.
    """

    def __init__(self, window_samples: int = 1000,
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

        for i in range(8):
            plot = self._glw.addPlot(row=i, col=0)
            plot.setLabel('left', f'CH{i + 1}', color=(200, 200, 200))
            plot.setYRange(-DEFAULT_Y_RANGE, DEFAULT_Y_RANGE)
            plot.showGrid(x=True, y=True, alpha=0.3)
            plot.getAxis('left').setWidth(40)
            if i < 7:
                plot.getAxis('bottom').setStyle(showValues=False)
            else:
                plot.setLabel('bottom', 'Time', units='s')

            curve = plot.plot(pen=pg.mkPen(color=CHANNEL_COLORS[i], width=1))
            self._plots.append(plot)
            self._curves.append(curve)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._glw)

    def update_data(self, data: np.ndarray) -> None:
        """Push new buffer data to all 8 curves."""
        if self._paused or data.shape[0] != self._window_samples:
            return
        for i, curve in enumerate(self._curves):
            curve.setData(self._time_axis, data[:, i])

    def set_window(self, seconds: float, samples: int) -> None:
        """Resize the display window: update time axis and sample count."""
        self._window_samples = samples
        self._time_axis = np.linspace(0, seconds, samples, dtype=np.float32)
        for plot in self._plots:
            plot.setXRange(0, seconds)

    def set_x_range(self, seconds: float) -> None:
        """Set time window in seconds (keeps current sample count)."""
        self._time_axis = np.linspace(0, seconds, self._window_samples,
                                      dtype=np.float32)
        for plot in self._plots:
            plot.setXRange(0, seconds)

    def set_y_range(self, amplitude: float) -> None:
        """Set Y-axis range to [-amplitude, amplitude] for all channels."""
        for plot in self._plots:
            plot.setYRange(-amplitude, amplitude)

    def set_paused(self, paused: bool) -> None:
        """Pause or resume waveform updates."""
        self._paused = paused

    def auto_scale(self) -> None:
        """Enable auto-ranging on all Y axes."""
        for plot in self._plots:
            plot.enableAutoRange(axis='y')
