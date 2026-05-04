"""Control panel with serial port controls and waveform range sliders."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel,
                             QPushButton, QSlider, QSpinBox, QVBoxLayout,
                             QWidget)


_SEP = " │ "


class ControlPanel(QWidget):
    """Top control bar with device connection and waveform controls."""

    scan_clicked = pyqtSignal()
    connect_clicked = pyqtSignal(str, int)    # port, baudrate
    disconnect_clicked = pyqtSignal()
    pause_clicked = pyqtSignal(bool)
    auto_scale_toggled = pyqtSignal(bool)
    filter_toggled = pyqtSignal(bool)
    zscore_toggled = pyqtSignal(bool)
    normalize_toggled = pyqtSignal(bool)
    monitor_toggled = pyqtSignal(bool)

    record_clicked = pyqtSignal()
    manage_gestures_clicked = pyqtSignal()

    emg_x_changed = pyqtSignal(float)
    emg_y_changed = pyqtSignal(float)
    imu_x_changed = pyqtSignal(float)
    imu_y_changed = pyqtSignal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 3, 4, 3)
        layout.setSpacing(3)

        # ========================================
        # Row 1 — Compact toolbar
        # ========================================
        toolbar = QHBoxLayout()
        toolbar.setSpacing(4)

        # ---- serial ----
        self._scan_btn = QPushButton("Scan")
        self._scan_btn.clicked.connect(self.scan_clicked.emit)
        toolbar.addWidget(self._scan_btn)

        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(80)
        self._port_combo.setEditable(True)
        toolbar.addWidget(self._port_combo)

        self._baud_combo = QComboBox()
        self._baud_combo.addItems(["115200", "57600", "38400", "9600"])
        self._baud_combo.setCurrentText("115200")
        toolbar.addWidget(self._baud_combo)

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.clicked.connect(self._on_connect)
        toolbar.addWidget(self._connect_btn)

        self._disconnect_btn = QPushButton("Disc.")
        self._disconnect_btn.setEnabled(False)
        self._disconnect_btn.clicked.connect(self.disconnect_clicked.emit)
        toolbar.addWidget(self._disconnect_btn)

        self._status_label = QLabel("● Disconnected")
        self._status_label.setStyleSheet("color: red; font-weight: bold;")
        toolbar.addWidget(self._status_label)

        self._battery_label = QLabel("Batt: --")
        toolbar.addWidget(self._battery_label)

        self._add_sep(toolbar)

        # ---- display ----
        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setCheckable(True)
        self._pause_btn.toggled.connect(self.pause_clicked.emit)
        toolbar.addWidget(self._pause_btn)

        self._autoscale_btn = QPushButton("Auto")
        self._autoscale_btn.setCheckable(True)
        self._autoscale_btn.toggled.connect(self.auto_scale_toggled.emit)
        toolbar.addWidget(self._autoscale_btn)

        self._add_sep(toolbar)

        # ---- processing: Filter | Z-score | Norm. (mutually exclusive) ----
        self._filter_btn = QPushButton("Filter")
        self._filter_btn.setCheckable(True)
        self._filter_btn.toggled.connect(self._on_filter_toggled)
        toolbar.addWidget(self._filter_btn)

        self._zscore_btn = QPushButton("Z-score")
        self._zscore_btn.setCheckable(True)
        self._zscore_btn.toggled.connect(self._on_zscore_toggled)
        toolbar.addWidget(self._zscore_btn)

        self._normalize_btn = QPushButton("Norm.")
        self._normalize_btn.setCheckable(True)
        self._normalize_btn.toggled.connect(self._on_normalize_toggled)
        toolbar.addWidget(self._normalize_btn)

        self._add_sep(toolbar)

        self._monitor_btn = QPushButton("Monitor")
        self._monitor_btn.setCheckable(True)
        self._monitor_btn.toggled.connect(self.monitor_toggled.emit)
        toolbar.addWidget(self._monitor_btn)

        self._add_sep(toolbar)

        # ---- recording ----
        self._record_btn = QPushButton("Record")
        self._record_btn.setEnabled(False)
        self._record_btn.clicked.connect(self.record_clicked.emit)
        toolbar.addWidget(self._record_btn)

        self._manage_g_btn = QPushButton("Gestures")
        self._manage_g_btn.clicked.connect(self.manage_gestures_clicked.emit)
        toolbar.addWidget(self._manage_g_btn)

        toolbar.addStretch()

        # Display toggle
        self._display_toggle = QPushButton("▼")
        self._display_toggle.setCheckable(True)
        self._display_toggle.setChecked(True)
        self._display_toggle.toggled.connect(self._on_display_toggled)
        toolbar.addWidget(self._display_toggle)

        layout.addLayout(toolbar)

        # ========================================
        # Row 2 — Collapsible range sliders (2×2 grid)
        # ========================================
        self._range_container = QWidget()
        range_layout = QVBoxLayout(self._range_container)
        range_layout.setContentsMargins(0, 0, 0, 0)
        range_layout.setSpacing(1)

        grid1 = QHBoxLayout()
        grid2 = QHBoxLayout()

        row_emg_x, _ = self._make_range_row("EMG X", 0.5, 10.0, 2.0, 0.1,
                                            self.emg_x_changed)
        grid1.addLayout(row_emg_x)

        row_emg_y, self._emg_y_spin = self._make_range_row(
            "EMG Y", 1, 1000, 256, 1, self.emg_y_changed)
        grid1.addLayout(row_emg_y)

        row_imu_x, _ = self._make_range_row("IMU X", 0.5, 10.0, 2.0, 0.1,
                                            self.imu_x_changed)
        grid2.addLayout(row_imu_x)

        row_imu_y, _ = self._make_range_row("IMU Y", 1, 1000, 256, 1,
                                            self.imu_y_changed)
        grid2.addLayout(row_imu_y)

        range_layout.addLayout(grid1)
        range_layout.addLayout(grid2)
        layout.addWidget(self._range_container)

    # ---- public methods called by MainWindow ----

    def set_ports(self, ports: list[str]) -> None:
        current = self._port_combo.currentText()
        self._port_combo.clear()
        self._port_combo.addItems(ports)
        if current in ports:
            self._port_combo.setCurrentText(current)
        elif ports:
            self._port_combo.setCurrentIndex(0)

    def set_connection_status(self, connected: bool) -> None:
        self._connect_btn.setEnabled(not connected)
        self._disconnect_btn.setEnabled(connected)
        self._port_combo.setEnabled(not connected)
        self._baud_combo.setEnabled(not connected)
        self._record_btn.setEnabled(connected)
        if connected:
            self._status_label.setText("● Connected")
            self._status_label.setStyleSheet("color: green; font-weight: bold;")
        else:
            self._status_label.setText("● Disconnected")
            self._status_label.setStyleSheet("color: red; font-weight: bold;")

    def set_battery(self, level: int) -> None:
        self._battery_label.setText(f"Batt: {level}%")

    def set_emg_y_value(self, value: float) -> None:
        """Programmatically set EMG Y spinbox without emitting changed signal."""
        self._emg_y_spin.blockSignals(True)
        self._emg_y_spin.setValue(int(value))
        self._emg_y_spin.blockSignals(False)

    # ---- internals ----

    def _on_display_toggled(self, checked: bool) -> None:
        self._range_container.setVisible(checked)
        self._display_toggle.setText("▼" if checked else "▶")

    def _on_filter_toggled(self, checked: bool) -> None:
        if not checked:
            self._zscore_btn.setChecked(False)
            self._normalize_btn.setChecked(False)
        self.filter_toggled.emit(checked)

    def _on_zscore_toggled(self, checked: bool) -> None:
        if checked:
            if not self._filter_btn.isChecked():
                self._filter_btn.setChecked(True)
            self._normalize_btn.setChecked(False)
        self.zscore_toggled.emit(checked)

    def _on_normalize_toggled(self, checked: bool) -> None:
        if checked:
            if not self._filter_btn.isChecked():
                self._filter_btn.setChecked(True)
            self._zscore_btn.setChecked(False)
        self.normalize_toggled.emit(checked)

    def _on_connect(self) -> None:
        port = self._port_combo.currentText().strip()
        try:
            baud = int(self._baud_combo.currentText())
        except ValueError:
            baud = 115200
        if port:
            self.connect_clicked.emit(port, baud)

    @staticmethod
    def _add_sep(layout: QHBoxLayout) -> None:
        sep = QLabel("│")
        sep.setStyleSheet("color: #bbb;")
        layout.addWidget(sep)

    @staticmethod
    def _make_range_row(label: str, rmin: float, rmax: float,
                        default: float, step: float,
                        signal: pyqtSignal) -> tuple[QHBoxLayout, QSpinBox]:
        row = QHBoxLayout()
        row.setSpacing(4)

        lbl = QLabel(label)
        row.addWidget(lbl)

        slider = QSlider()
        slider.setOrientation(Qt.Orientation.Horizontal)
        slider.setMinimumWidth(60)
        slider.setRange(int(rmin / step), int(rmax / step))
        slider.setValue(int(default / step))

        spin = QSpinBox()
        spin.setRange(int(rmin), int(rmax))
        spin.setValue(int(default))

        def _from_slider(val: int) -> None:
            fval = float(val) * step
            spin.blockSignals(True)
            spin.setValue(int(fval))
            spin.blockSignals(False)
            signal.emit(fval)

        def _from_spin(val: int) -> None:
            slider.blockSignals(True)
            slider.setValue(int(float(val) / step))
            slider.blockSignals(False)
            signal.emit(float(val))

        slider.valueChanged.connect(_from_slider)
        spin.valueChanged.connect(_from_spin)

        row.addWidget(slider, stretch=1)
        row.addWidget(spin)
        return row, spin
