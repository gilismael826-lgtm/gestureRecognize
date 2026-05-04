from dataclasses import dataclass, field


@dataclass
class TrialStep:
    """One step in a recording session."""
    gesture_id: int
    gesture_name: str
    phase: str          # "active" or "rest"
    duration_s: float
    trial_index: int    # 0-based counter within this gesture


@dataclass
class SessionProtocol:
    """Recording protocol: which gestures, how long, how many trials."""

    gestures: list[dict]                            # from GestureManager
    duration_per_trial: float = 3.0                  # seconds
    rest_interval: float = 2.0                       # seconds between trials
    trials_per_gesture: int = 10
    initial_rest: float = 2.0                        # seconds before first gesture

    @property
    def total_duration(self) -> float:
        """Estimated total duration in seconds."""
        n_gestures = len(self.gestures)
        if n_gestures == 0:
            return 0.0
        return (
            self.initial_rest
            + n_gestures * self.trials_per_gesture * self.duration_per_trial
            + n_gestures * self.trials_per_gesture * self.rest_interval
            - self.rest_interval  # no rest after last trial
        )

    @property
    def total_active_trials(self) -> int:
        return len(self.gestures) * self.trials_per_gesture

    def build_queue(self) -> list[TrialStep]:
        """Generate the full trial queue for a session."""
        queue: list[TrialStep] = []

        # Initial rest
        if self.initial_rest > 0:
            queue.append(TrialStep(
                gesture_id=-1, gesture_name="rest", phase="rest",
                duration_s=self.initial_rest, trial_index=-1,
            ))

        for g in self.gestures:
            for t in range(self.trials_per_gesture):
                # Active phase
                queue.append(TrialStep(
                    gesture_id=g["id"], gesture_name=g["name"],
                    phase="active", duration_s=self.duration_per_trial,
                    trial_index=t,
                ))
                # Rest phase (skip after last trial of last gesture)
                is_last = (
                    g is self.gestures[-1]
                    and t == self.trials_per_gesture - 1
                )
                if not is_last and self.rest_interval > 0:
                    queue.append(TrialStep(
                        gesture_id=g["id"], gesture_name=g["name"],
                        phase="rest", duration_s=self.rest_interval,
                        trial_index=t,
                    ))

        return queue
