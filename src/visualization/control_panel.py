"""Control panel with serial port controls and waveform range sliders."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QGroupBox, QHBoxLayout, QLabel,
                             QPushButton, QSlider, QSpinBox, QVBoxLayout,
                             QWidget)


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

    emg_x_changed = pyqtSignal(float)
    emg_y_changed = pyqtSignal(float)
    imu_x_changed = pyqtSignal(float)
    imu_y_changed = pyqtSignal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # ---- serial controls ----
        serial_group = QGroupBox("Serial")
        serial_layout = QHBoxLayout()

        self._scan_btn = QPushButton("Scan")
        self._scan_btn.clicked.connect(self.scan_clicked.emit)

        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(100)
        self._port_combo.setEditable(True)

        self._baud_combo = QComboBox()
        self._baud_combo.addItems(["115200", "57600", "38400", "9600"])
        self._baud_combo.setCurrentText("115200")

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.clicked.connect(self._on_connect)

        self._disconnect_btn = QPushButton("Disconnect")
        self._disconnect_btn.setEnabled(False)
        self._disconnect_btn.clicked.connect(self.disconnect_clicked.emit)

        self._status_label = QLabel("Disconnected")
        self._status_label.setStyleSheet("color: red; font-weight: bold;")

        self._battery_label = QLabel("Battery: --")

        serial_layout.addWidget(self._scan_btn)
        serial_layout.addWidget(QLabel("Port:"))
        serial_layout.addWidget(self._port_combo)
        serial_layout.addWidget(QLabel("Baud:"))
        serial_layout.addWidget(self._baud_combo)
        serial_layout.addWidget(self._connect_btn)
        serial_layout.addWidget(self._disconnect_btn)
        serial_layout.addWidget(self._status_label)
        serial_layout.addWidget(self._battery_label)
        serial_layout.addStretch()
        serial_group.setLayout(serial_layout)

        # ---- waveform controls ----
        wave_group = QGroupBox("Waveform")
        wave_layout = QVBoxLayout()

        btn_row = QHBoxLayout()
        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setCheckable(True)
        self._pause_btn.toggled.connect(self.pause_clicked.emit)

        self._autoscale_btn = QPushButton("Auto Scale")
        self._autoscale_btn.setCheckable(True)
        self._autoscale_btn.toggled.connect(self.auto_scale_toggled.emit)

        self._filter_btn = QPushButton("Filter")
        self._filter_btn.setCheckable(True)
        self._filter_btn.toggled.connect(self._on_filter_toggled)

        self._zscore_btn = QPushButton("Z-score")
        self._zscore_btn.setCheckable(True)
        self._zscore_btn.toggled.connect(self._on_zscore_toggled)

        self._normalize_btn = QPushButton("Normalize")
        self._normalize_btn.setCheckable(True)
        self._normalize_btn.toggled.connect(self._on_normalize_toggled)

        self._monitor_btn = QPushButton("Monitor")
        self._monitor_btn.setCheckable(True)
        self._monitor_btn.toggled.connect(self.monitor_toggled.emit)

        btn_row.addWidget(self._pause_btn)
        btn_row.addWidget(self._autoscale_btn)
        btn_row.addWidget(self._filter_btn)
        btn_row.addWidget(self._zscore_btn)
        btn_row.addWidget(self._normalize_btn)
        btn_row.addWidget(self._monitor_btn)
        btn_row.addStretch()
        wave_layout.addLayout(btn_row)

        # EMG X/Y + IMU X/Y in a 2×2 compact grid
        range_grid = QVBoxLayout()
        row1 = QHBoxLayout()
        row1.addLayout(self._make_range_row("EMG X", 0.5, 10.0, 2.0, 0.1,
                                             self.emg_x_changed)[0])
        emg_y_row, self._emg_y_spin = self._make_range_row(
            "EMG Y", 1, 1000, 256, 1, self.emg_y_changed)
        row1.addLayout(emg_y_row)
        range_grid.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addLayout(self._make_range_row("IMU X", 0.5, 10.0, 2.0, 0.1,
                                             self.imu_x_changed)[0])
        row2.addLayout(self._make_range_row("IMU Y", 1, 1000, 256, 1,
                                             self.imu_y_changed)[0])
        range_grid.addLayout(row2)
        wave_layout.addLayout(range_grid)
        wave_group.setLayout(wave_layout)

        # ---- top-level layout ----
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        layout.addWidget(serial_group)
        layout.addWidget(wave_group)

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
        if connected:
            self._status_label.setText("Connected")
            self._status_label.setStyleSheet("color: green; font-weight: bold;")
        else:
            self._status_label.setText("Disconnected")
            self._status_label.setStyleSheet("color: red; font-weight: bold;")

    def set_battery(self, level: int) -> None:
        self._battery_label.setText(f"Battery: {level}%")

    def set_emg_y_value(self, value: float) -> None:
        """Programmatically set EMG Y spinbox without emitting changed signal."""
        self._emg_y_spin.blockSignals(True)
        self._emg_y_spin.setValue(int(value))
        self._emg_y_spin.blockSignals(False)

    # ---- internals ----

    def _on_filter_toggled(self, checked: bool) -> None:
        if not checked:
            # Shutting down filter → also shut down downstream
            self._zscore_btn.setChecked(False)
            self._normalize_btn.setChecked(False)
        self.filter_toggled.emit(checked)

    def _on_zscore_toggled(self, checked: bool) -> None:
        if checked:
            # Turning on Z-score → must turn on filter first
            if not self._filter_btn.isChecked():
                self._filter_btn.setChecked(True)
        else:
            # Turning off Z-score → shut down normalize
            self._normalize_btn.setChecked(False)
        self.zscore_toggled.emit(checked)

    def _on_normalize_toggled(self, checked: bool) -> None:
        if checked:
            # Turning on normalize → must turn on filter + zscore
            if not self._filter_btn.isChecked():
                self._filter_btn.setChecked(True)
            if not self._zscore_btn.isChecked():
                self._zscore_btn.setChecked(True)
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
    def _make_range_row(label: str, rmin: float, rmax: float,
                        default: float, step: float,
                        signal: pyqtSignal) -> tuple[QHBoxLayout, QSpinBox]:
        row = QHBoxLayout()

        spin = QSpinBox()
        spin.setRange(int(rmin), int(rmax))
        spin.setValue(int(default))
        spin.setSuffix(f" {label.split()[0][0].lower()}")

        slider = QSlider()
        slider.setOrientation(Qt.Orientation.Horizontal)
        slider.setRange(int(rmin / step), int(rmax / step))
        slider.setValue(int(default / step))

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

        row.addWidget(QLabel(label))
        row.addWidget(slider)
        row.addWidget(spin)
        return row, spin
