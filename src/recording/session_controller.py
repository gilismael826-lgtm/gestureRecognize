import time

import numpy as np
from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from recording.recorder import GestureRecorder
from recording.session_protocol import SessionProtocol, TrialStep


class SessionController(QObject):
    """State machine driving a guided recording session.

    States:
      idle → countdown(3s) → for each trial step:
        prompt(1s, only before active) → recording/resting → ...
      → done
    """

    IDLE = "idle"
    COUNTDOWN = "countdown"
    PROMPT = "prompt"
    RECORDING = "recording"
    RESTING = "resting"
    DONE = "done"

    state_changed = pyqtSignal(str)
    countdown_tick = pyqtSignal(int)                    # 3, 2, 1
    step_changed = pyqtSignal(dict)                     # current step info
    progress_updated = pyqtSignal(float, float)         # elapsed, total
    queue_progress = pyqtSignal(int, int)               # index, total
    trial_progress = pyqtSignal(str, int, int)          # name, trial, total
    session_finished = pyqtSignal(str)                  # save_dir
    session_error = pyqtSignal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.setInterval(100)

        self._protocol: SessionProtocol | None = None
        self._recorder: GestureRecorder | None = None
        self._queue: list[TrialStep] = []
        self._queue_index = 0
        self._state = self.IDLE
        self._elapsed = 0.0
        self._step_start_sample = 0
        self._countdown_remaining = 3
        self._prompt_duration = 1.0
        self._save_dir = "data/raw"
        self._trial_counts: dict[str, int] = {}
        self._pending_active_step: TrialStep | None = None

    # ---- public ----

    @property
    def state(self) -> str:
        return self._state

    @property
    def recorder(self) -> GestureRecorder | None:
        return self._recorder

    def set_save_dir(self, path: str) -> None:
        self._save_dir = path

    def set_prompt_duration(self, seconds: float) -> None:
        self._prompt_duration = max(0.3, seconds)

    def start(self, protocol: SessionProtocol) -> None:
        if self._state != self.IDLE:
            return
        self._protocol = protocol
        self._queue = protocol.build_queue()
        if not self._queue:
            self.session_error.emit("Protocol queue is empty")
            return

        self._trial_counts = {}
        gesture_names = "_".join(g["name"] for g in protocol.gestures)
        session_id = f"{time.strftime('%Y%m%d_%H%M%S', time.localtime())}_{gesture_names}"
        self._recorder = GestureRecorder(self._save_dir, session_id)
        self._recorder.set_gesture_names(
            [g["name"] for g in protocol.gestures]
        )
        self._queue_index = 0
        self._step_start_sample = 0
        self._countdown_remaining = 3
        self._elapsed = 0.0
        self._pending_active_step = None

        self._set_state(self.COUNTDOWN)
        self.countdown_tick.emit(self._countdown_remaining)
        self.trial_progress.emit("", 0, 0)
        self._timer.start()

    def feed_emg(self, data: np.ndarray) -> None:
        """Forward EMG packet to the active recorder."""
        if self._recorder is not None and not self._recorder.is_finished:
            self._recorder.feed_emg(data)

    def feed_imu(self, data: np.ndarray) -> None:
        """Forward IMU packet to the active recorder."""
        if self._recorder is not None and not self._recorder.is_finished:
            self._recorder.feed_imu(data)

    def stop(self) -> None:
        self._timer.stop()
        if self._recorder is not None:
            self._recorder.discard()
            self._recorder = None
        self._queue.clear()
        self._queue_index = 0
        self._pending_active_step = None
        self._set_state(self.IDLE)

    # ---- internals ----

    def _set_state(self, state: str) -> None:
        self._state = state
        self.state_changed.emit(state)

    def _target_duration(self) -> float:
        """Return the duration target for the current state."""
        if self._state == self.COUNTDOWN:
            return 1.0
        if self._state == self.PROMPT:
            return self._prompt_duration
        if self._queue_index < len(self._queue):
            return self._queue[self._queue_index].duration_s
        return 0.0

    def _on_tick(self) -> None:
        if self._state in (self.IDLE, self.DONE):
            return

        self._elapsed += 0.1
        target = self._target_duration()
        self.progress_updated.emit(self._elapsed, target)

        if self._elapsed < target:
            # Emit countdown ticks on integer boundaries
            if self._state == self.COUNTDOWN:
                remaining = 3 - int(self._elapsed)
                if remaining < self._countdown_remaining:
                    self._countdown_remaining = remaining
                    self.countdown_tick.emit(max(remaining, 0))
            return

        # Duration reached → transition
        self._elapsed = 0.0

        if self._state == self.COUNTDOWN:
            self._countdown_remaining = 0
            self.countdown_tick.emit(0)
            self._advance_queue()

        elif self._state == self.PROMPT:
            # Prompt done → start the pending active step
            if self._pending_active_step is not None:
                self._begin_step(self._pending_active_step)
                self._pending_active_step = None

        elif self._state in (self.RECORDING, self.RESTING):
            self._finish_segment()
            self._advance_queue()

    def _advance_queue(self) -> None:
        """Move to the next item in the trial queue."""
        if self._queue_index >= len(self._queue):
            self._finish_session()
            return

        step = self._queue[self._queue_index]
        self.queue_progress.emit(self._queue_index + 1, len(self._queue))

        if step.phase == "active":
            # Interpose a prompt before recording
            self._pending_active_step = step
            self._queue_index += 1
            self._set_state(self.PROMPT)
            self.step_changed.emit({
                "gesture_name": step.gesture_name,
                "gesture_label": "",
                "phase": "prompt",
                "trial_index": step.trial_index,
                "trials_total": self._protocol.trials_per_gesture
                if self._protocol else 0,
            })
        else:
            self._queue_index += 1
            self._begin_step(step)

    def _begin_step(self, step: TrialStep) -> None:
        """Enter recording or resting for *step*."""
        if self._recorder is not None:
            self._step_start_sample = self._recorder.emg_total_samples

        if step.phase == "active":
            self._set_state(self.RECORDING)
            key = step.gesture_name
            self._trial_counts[key] = self._trial_counts.get(key, 0) + 1
        else:
            self._set_state(self.RESTING)

        self.step_changed.emit({
            "gesture_name": step.gesture_name,
            "gesture_label": "",
            "phase": step.phase,
            "trial_index": step.trial_index,
            "trials_total": self._protocol.trials_per_gesture
            if self._protocol else 0,
        })
        self.trial_progress.emit(
            step.gesture_name,
            self._trial_counts.get(step.gesture_name, 0),
            self._protocol.trials_per_gesture if self._protocol else 0,
        )
        self.progress_updated.emit(0.0, step.duration_s)

    def _finish_segment(self) -> None:
        """Record the annotation segment."""
        if self._recorder is None or self._queue_index == 0:
            return
        # The step that just finished is the previous one
        step_idx = self._queue_index - 1
        if step_idx < 0 or step_idx >= len(self._queue):
            return
        step = self._queue[step_idx]
        end_sample = self._recorder.emg_total_samples
        self._recorder.add_segment(
            start_sample=self._step_start_sample,
            end_sample=end_sample,
            gesture_id=step.gesture_id,
            gesture_name=step.gesture_name,
            phase=step.phase,
        )

    def _finish_session(self) -> None:
        self._timer.stop()
        self._set_state(self.DONE)
        if self._recorder is not None:
            path = self._recorder.finish()
            if path is not None:
                self.session_finished.emit(path)
            else:
                self.session_error.emit("Failed to save session data")
