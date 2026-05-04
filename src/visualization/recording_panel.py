"""Recording dialog: gesture checklist + protocol settings.

Opened from MainWindow's Recording menu before starting a session.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QGroupBox, QCheckBox,
    QSpinBox, QDoubleSpinBox, QPushButton, QLabel, QFormLayout,
    QScrollArea, QWidget, QDialogButtonBox,
)

from recording.session_protocol import SessionProtocol
from visualization.gesture_dialog import GestureDialog


class RecordingDialog(QDialog):
    """Modal dialog to configure and launch a recording session."""

    session_started = pyqtSignal(object)  # SessionProtocol

    def __init__(self, gesture_manager, parent=None) -> None:
        super().__init__(parent)
        self._mgr = gesture_manager
        self._checks: dict[int, QCheckBox] = {}

        self.setWindowTitle("Start Recording Session")
        self.resize(420, 460)
        self.setModal(True)

        layout = QVBoxLayout(self)

        # Gesture selection
        gesture_group = QGroupBox("Gestures")
        gesture_layout = QVBoxLayout(gesture_group)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(160)
        check_widget = QWidget()
        self._check_layout = QVBoxLayout(check_widget)
        self._check_layout.setContentsMargins(0, 0, 0, 0)
        self._check_layout.addStretch()
        scroll.setWidget(check_widget)
        gesture_layout.addWidget(scroll)
        layout.addWidget(gesture_group)

        # Protocol settings
        settings_group = QGroupBox("Protocol")
        form = QFormLayout(settings_group)

        self._duration_spin = QDoubleSpinBox()
        self._duration_spin.setRange(0.5, 10.0)
        self._duration_spin.setValue(3.0)
        self._duration_spin.setSingleStep(0.5)
        self._duration_spin.setSuffix(" s")
        form.addRow("Duration per trial:", self._duration_spin)

        self._rest_spin = QDoubleSpinBox()
        self._rest_spin.setRange(0.0, 10.0)
        self._rest_spin.setValue(2.0)
        self._rest_spin.setSingleStep(0.5)
        self._rest_spin.setSuffix(" s")
        form.addRow("Rest interval:", self._rest_spin)

        self._trials_spin = QSpinBox()
        self._trials_spin.setRange(1, 50)
        self._trials_spin.setValue(10)
        form.addRow("Trials per gesture:", self._trials_spin)
        layout.addWidget(settings_group)

        # Estimated time
        self._estimate_label = QLabel("Estimated: --")
        self._estimate_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._estimate_label)

        self._duration_spin.valueChanged.connect(self._update_estimate)
        self._rest_spin.valueChanged.connect(self._update_estimate)
        self._trials_spin.valueChanged.connect(self._update_estimate)

        # Buttons
        buttons = QDialogButtonBox()
        self._start_btn = QPushButton("Start Session")
        self._start_btn.clicked.connect(self._on_start)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        buttons.addButton(self._start_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        layout.addWidget(buttons)

        self._mgr.gestures_changed.connect(self._rebuild_checks)
        self._rebuild_checks()

    def _rebuild_checks(self) -> None:
        for ch in self._checks.values():
            self._check_layout.removeWidget(ch)
            ch.deleteLater()
        self._checks.clear()
        for g in self._mgr.gestures:
            ch = QCheckBox(f"{g['label']} ({g['name']})")
            ch.setChecked(True)
            self._checks[g["id"]] = ch
            self._check_layout.insertWidget(self._check_layout.count() - 1, ch)
        self._update_estimate()

    def _selected_gestures(self) -> list[dict]:
        return [
            g for g in self._mgr.gestures
            if self._checks.get(g["id"]) and self._checks[g["id"]].isChecked()
        ]

    def _update_estimate(self) -> None:
        gestures = self._selected_gestures()
        if not gestures:
            self._estimate_label.setText("No gestures selected")
            return
        proto = SessionProtocol(
            gestures=gestures,
            duration_per_trial=self._duration_spin.value(),
            rest_interval=self._rest_spin.value(),
            trials_per_gesture=self._trials_spin.value(),
        )
        total = proto.total_duration
        mins = int(total // 60)
        secs = int(total % 60)
        self._estimate_label.setText(
            f"Estimated: {mins}m {secs}s  ({proto.total_active_trials} trials)"
        )

    def _on_start(self) -> None:
        gestures = self._selected_gestures()
        if not gestures:
            return
        protocol = SessionProtocol(
            gestures=gestures,
            duration_per_trial=self._duration_spin.value(),
            rest_interval=self._rest_spin.value(),
            trials_per_gesture=self._trials_spin.value(),
        )
        self.session_started.emit(protocol)
        self.accept()
