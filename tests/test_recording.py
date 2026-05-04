"""Test recording module: GestureManager, SessionProtocol, GestureRecorder, SessionController."""

import json
import os
import sys
import tempfile

sys.path.insert(0, 'src')

import numpy as np
from PyQt6.QtCore import QCoreApplication

from recording.gesture_manager import GestureManager
from recording.session_protocol import SessionProtocol
from recording.recorder import GestureRecorder


# ---- GestureManager ----

def test_gm_default_gestures():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "gestures.json")
        mgr = GestureManager(path)
        assert mgr.count == 7
        assert mgr.get_by_name("rest") is not None
        assert mgr.get_by_name("fist") is not None
        # Verify file was created
        assert os.path.exists(path)
    print("[OK] test_gm_default_gestures passed")


def test_gm_add_remove():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "gestures.json")
        mgr = GestureManager(path)
        g = mgr.add("test_g", "测试")
        assert g["id"] == 3022286039
        assert mgr.count == 8
        assert mgr.get_by_name("test_g") is not None

        # Duplicate name fails
        try:
            mgr.add("test_g", "dup")
            assert False, "Should have raised"
        except ValueError:
            pass

        mgr.remove(3022286039)
        assert mgr.count == 7
        assert mgr.get_by_name("test_g") is None
    print("[OK] test_gm_add_remove passed")


def test_gm_update():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "gestures.json")
        mgr = GestureManager(path)
        g = mgr.update(4245955024, "relax", "放松改")
        assert g["name"] == "relax"
        assert g["label"] == "放松改"
        assert mgr.get_by_id(708694575)["name"] == "relax"

        # Nonexistent id fails
        try:
            mgr.update(99, "x", "x")
            assert False
        except KeyError:
            pass
    print("[OK] test_gm_update passed")


def test_gm_persistence():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "gestures.json")
        mgr1 = GestureManager(path)
        mgr1.add("extra", "额外")
        del mgr1

        mgr2 = GestureManager(path)
        assert mgr2.count == 8
        assert mgr2.get_by_name("extra") is not None
    print("[OK] test_gm_persistence passed")


# ---- SessionProtocol ----

def test_sp_queue_structure():
    gestures = [
        {"id": 0, "name": "rest", "label": "放松"},
        {"id": 1, "name": "fist", "label": "握拳"},
    ]
    proto = SessionProtocol(
        gestures=gestures,
        duration_per_trial=3.0,
        rest_interval=2.0,
        trials_per_gesture=2,
        initial_rest=2.0,
    )
    q = proto.build_queue()
    # 2 gestures × 2 trials = 4 active steps + 3 rest steps + 1 initial rest = 8
    assert len(q) == 8, f"Expected 8, got {len(q)}"

    # Step 0: initial rest
    assert q[0].gesture_id == -1
    assert q[0].phase == "rest"
    assert q[0].duration_s == 2.0

    # Step 1: first active
    assert q[1].phase == "active"
    assert q[1].trial_index == 0

    # Last step: last active (no trailing rest)
    assert q[-1].phase == "active"
    assert q[-1].trial_index == 1
    assert q[-1].gesture_name == "fist"
    print("[OK] test_sp_queue_structure passed")


def test_sp_total_duration():
    proto = SessionProtocol(
        gestures=[{"id": 0, "name": "r", "label": "R"}],
        duration_per_trial=3.0,
        rest_interval=2.0,
        trials_per_gesture=3,
        initial_rest=1.0,
    )
    # 1 + 3*3 + 2*2 = 1 + 9 + 4 = 14
    assert abs(proto.total_duration - 14.0) < 0.01
    assert proto.total_active_trials == 3
    print("[OK] test_sp_total_duration passed")


def test_sp_no_rest():
    proto = SessionProtocol(
        gestures=[{"id": 0, "name": "r", "label": "R"}],
        rest_interval=0.0,
        initial_rest=0.0,
        trials_per_gesture=1,
    )
    q = proto.build_queue()
    assert len(q) == 1  # only one active, no rest
    assert q[0].phase == "active"
    print("[OK] test_sp_no_rest passed")


# ---- GestureRecorder ----

def test_gr_basic_record():
    with tempfile.TemporaryDirectory() as tmp:
        rec = GestureRecorder(tmp, "test_session")
        # Feed 10 packets (100 EMG frames, 10 IMU frames)
        for _ in range(10):
            rec.feed_emg(np.random.randn(10, 8).astype(np.float32))
            rec.feed_imu(np.random.randn(9).astype(np.float32))

        assert rec.emg_total_samples == 100
        rec.add_segment(0, 50, 1, "fist", "active")
        rec.add_segment(50, 100, 1, "fist", "rest")

        path = rec.finish()
        assert path is not None
        assert os.path.isdir(path)

        # Verify files exist
        emg_path = os.path.join(path, "emg.json")
        imu_path = os.path.join(path, "imu.json")
        session_path = os.path.join(path, "session.json")
        assert os.path.exists(emg_path)
        assert os.path.exists(imu_path)
        assert os.path.exists(session_path)

        # Verify shapes
        with open(emg_path, "r", encoding="utf-8") as f:
            emg_raw = json.load(f)
        with open(imu_path, "r", encoding="utf-8") as f:
            imu_raw = json.load(f)
        assert len(emg_raw) == 100
        assert len(emg_raw[0]["ch"]) == 8
        assert "t" in emg_raw[0]
        assert len(imu_raw) == 10
        assert len(imu_raw[0]["acc"]) == 3
        assert len(imu_raw[0]["gyro"]) == 3
        assert len(imu_raw[0]["angle"]) == 3
        assert "t" in imu_raw[0]

        # Verify session.json
        with open(session_path, "r", encoding="utf-8") as f:
            session = json.load(f)
        assert session["session_id"] == "test_session"
        assert session["emg_rate"] == 500
        assert session["imu_rate"] == 50
        assert session["emg_total_samples"] == 100
        assert session["imu_total_packets"] == 10
        assert "start_unix" in session
        assert session["duration_s"] > 0
        assert len(session["segments"]) == 2
        assert session["segments"][0]["start_sample"] == 0
        assert session["segments"][0]["end_sample"] == 50
        assert session["segments"][0]["gesture_name"] == "fist"
        assert "start_time" in session["segments"][0]
        assert "end_time" in session["segments"][0]
    print("[OK] test_gr_basic_record passed")


def test_gr_discard():
    rec = GestureRecorder("never_used", "discard_test")
    rec.feed_emg(np.random.randn(10, 8).astype(np.float32))
    rec.feed_imu(np.random.randn(9).astype(np.float32))
    assert rec.emg_total_samples == 10
    rec.discard()
    assert rec.emg_total_samples == 0
    print("[OK] test_gr_discard passed")


def test_gr_empty_finish():
    rec = GestureRecorder("never_used", "empty")
    assert rec.finish() is None
    print("[OK] test_gr_empty_finish passed")


def test_gr_double_finish():
    with tempfile.TemporaryDirectory() as tmp:
        rec = GestureRecorder(tmp, "test_double")
        rec.feed_emg(np.random.randn(10, 8).astype(np.float32))
        rec.feed_imu(np.random.randn(9).astype(np.float32))
        p1 = rec.finish()
        p2 = rec.finish()
        assert p1 is not None
        assert p2 is None  # second call returns None
    print("[OK] test_gr_double_finish passed")


def test_gr_sample_counting():
    rec = GestureRecorder("never_used", "count")
    rec.feed_emg(np.ones((10, 8), dtype=np.float32))
    assert rec.emg_total_samples == 10
    rec.feed_emg(np.ones((10, 8), dtype=np.float32))
    rec.feed_emg(np.ones((10, 8), dtype=np.float32))
    assert rec.emg_total_samples == 30
    print("[OK] test_gr_sample_counting passed")


# ---- SessionController integration (simulated data) ----

def test_sc_state_machine():
    """Simulate a full session without real hardware or timers."""
    import time as _time

    # Create QApplication if needed
    _app = QCoreApplication.instance()
    if _app is None:
        _app = QCoreApplication([""])

    from recording.session_controller import SessionController
    from recording.session_protocol import SessionProtocol

    gestures = [
        {"id": 1, "name": "fist", "label": "握拳"},
    ]
    proto = SessionProtocol(
        gestures=gestures,
        duration_per_trial=1.0,
        rest_interval=0.5,
        trials_per_gesture=2,
        initial_rest=0.5,
    )

    with tempfile.TemporaryDirectory() as tmp:
        sc = SessionController()
        sc.set_save_dir(tmp)
        sc.set_prompt_duration(0.3)

        # Track signals
        states_seen: list[str] = []
        sc.state_changed.connect(lambda s: states_seen.append(s))

        # Start
        sc.start(proto)
        assert sc.state == sc.COUNTDOWN
        assert len(states_seen) >= 1
        assert states_seen[0] == sc.COUNTDOWN

        # Simulate data feed + timer ticks to drive FSM
        # We'll call _on_tick manually and feed data
        # Drive through countdown (3 ticks × 1s)
        for _ in range(30):  # 30 × 100ms = 3s
            sc.feed_emg(np.random.randn(10, 8).astype(np.float32))
            sc.feed_imu(np.random.randn(9).astype(np.float32))
            sc._on_tick()

        # Should be past countdown now
        assert sc.state != sc.COUNTDOWN, f"Still in countdown, state={sc.state}"

        # Drive through the entire queue
        for _ in range(200):  # generous tick budget
            if sc.state == sc.DONE:
                break
            sc.feed_emg(np.random.randn(10, 8).astype(np.float32))
            sc.feed_imu(np.random.randn(9).astype(np.float32))
            sc._on_tick()

        assert sc.state == sc.DONE, f"State is {sc.state}, not DONE"
        assert "done" in states_seen

        # Verify saved data
        rec = sc.recorder
        assert rec is not None
        assert rec.is_finished
        # Should have collected some data
        assert rec.emg_total_samples > 0

    print("[OK] test_sc_state_machine passed")


def test_sc_stop_mid_session():
    """Stopping mid-session discards data."""
    _app = QCoreApplication.instance()
    if _app is None:
        _app = QCoreApplication([""])

    from recording.session_controller import SessionController

    gestures = [{"id": 1, "name": "fist", "label": "握拳"}]
    proto = SessionProtocol(
        gestures=gestures, duration_per_trial=3.0,
        rest_interval=2.0, trials_per_gesture=2,
    )

    sc = SessionController()
    sc.start(proto)
    sc.feed_emg(np.random.randn(10, 8).astype(np.float32))
    sc.stop()

    assert sc.state == sc.IDLE
    assert sc.recorder is None
    print("[OK] test_sc_stop_mid_session passed")


if __name__ == '__main__':
    test_gm_default_gestures()
    test_gm_add_remove()
    test_gm_update()
    test_gm_persistence()
    test_sp_queue_structure()
    test_sp_total_duration()
    test_sp_no_rest()
    test_gr_basic_record()
    test_gr_discard()
    test_gr_empty_finish()
    test_gr_double_finish()
    test_gr_sample_counting()
    test_sc_state_machine()
    test_sc_stop_mid_session()
    print("\nAll recording tests passed.")
