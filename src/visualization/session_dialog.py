"""Full-screen guided recording dialog.

Shows a large gesture prompt during the session, with a progress bar,
trial counter, and cancel button.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton,
    QHBoxLayout, QWidget, QMessageBox,
)


class SessionDialog(QDialog):
    """Modal dialog displayed during an active recording session.

    Renders the current gesture name at large size, a per-step
    progress bar, session-level queue progress, and trial counts.
    """

    cancel_requested = pyqtSignal()

    def __init__(self, controller, parent=None) -> None:
        super().__init__(parent)
        self._controller = controller
        self.setWindowTitle("Recording Session")
        self.resize(800, 500)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.CustomizeWindowHint
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Countdown / state label
        self._state_label = QLabel("")
        self._state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._state_label.setFont(QFont("Arial", 16))
        layout.addWidget(self._state_label)

        # Gesture name (big)
        self._gesture_label = QLabel("")
        self._gesture_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._gesture_label.setFont(QFont("Arial", 72, QFont.Weight.Bold))
        self._gesture_label.setMinimumHeight(140)
        layout.addWidget(self._gesture_label)

        # Step progress bar
        self._step_bar = QProgressBar()
        self._step_bar.setMinimum(0)
        self._step_bar.setMaximum(1000)
        self._step_bar.setFixedHeight(24)
        layout.addWidget(self._step_bar)

        # Step info row
        info_row = QHBoxLayout()
        self._trial_label = QLabel("")
        self._trial_label.setFont(QFont("Arial", 14))
        info_row.addWidget(self._trial_label)

        self._queue_label = QLabel("")
        self._queue_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._queue_label.setFont(QFont("Arial", 12))
        info_row.addWidget(self._queue_label)
        layout.addLayout(info_row)

        # Session progress
        self._session_bar = QProgressBar()
        self._session_bar.setMinimum(0)
        self._session_bar.setMaximum(1000)
        self._session_bar.setFixedHeight(14)
        layout.addWidget(self._session_bar)

        layout.addStretch()

        # Cancel button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._cancel_btn = QPushButton("Stop Session")
        self._cancel_btn.setFixedSize(160, 40)
        self._cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self._cancel_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Wire controller signals
        controller.state_changed.connect(self._on_state)
        controller.countdown_tick.connect(self._on_countdown)
        controller.step_changed.connect(self._on_step)
        controller.progress_updated.connect(self._on_progress)
        controller.queue_progress.connect(self._on_queue_progress)
        controller.trial_progress.connect(self._on_trial_progress)
        controller.session_finished.connect(self._on_finished)
        controller.session_error.connect(self._on_error)

    def _on_state(self, state: str) -> None:
        if state == "countdown":
            self._state_label.setText("Get ready...")
            self._gesture_label.setText("")
        elif state == "done":
            self._state_label.setText("Session complete")
            self._step_bar.setValue(1000)
            self._cancel_btn.setText("Close")
            self._cancel_btn.clicked.disconnect()
            self._cancel_btn.clicked.connect(self.accept)

    def _on_countdown(self, remain: int) -> None:
        if remain > 0:
            self._gesture_label.setText(str(remain))
        else:
            self._gesture_label.setText("Go!")

    def _on_step(self, info: dict) -> None:
        name = info.get("gesture_name", "")
        phase = info.get("phase", "")
        if phase == "prompt":
            self._state_label.setText("Prepare...")
            self._gesture_label.setText(name)
        elif phase == "active":
            self._state_label.setText("Hold gesture")
            self._gesture_label.setText(name)
        elif phase == "rest":
            self._state_label.setText("Rest")
            self._gesture_label.setText("Relax")

    def _on_progress(self, elapsed: float, total: float) -> None:
        if total > 0:
            self._step_bar.setValue(int(elapsed / total * 1000))
        else:
            self._step_bar.setValue(0)

    def _on_queue_progress(self, index: int, total: int) -> None:
        if total > 0:
            self._session_bar.setValue(int(index / total * 1000))
        self._queue_label.setText(f"Step {index} / {total}")

    def _on_trial_progress(self, name: str, trial: int, total: int) -> None:
        if name:
            self._trial_label.setText(f"{name}  Trial {trial} / {total}")
        else:
            self._trial_label.setText("")

    def _on_finished(self, save_dir: str) -> None:
        self._state_label.setText("Session saved successfully")
        QMessageBox.information(self, "Done", f"Saved to:\n{save_dir}")
        self.accept()

    def _on_error(self, msg: str) -> None:
        QMessageBox.warning(self, "Session Error", msg)
        self.accept()

    def _on_cancel(self) -> None:
        ans = QMessageBox.question(
            self, "Stop Session",
            "Stop the session?\nAll recorded data will be discarded.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._controller.stop()
            self.accept()
