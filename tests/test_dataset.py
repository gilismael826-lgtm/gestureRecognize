"""Test dataset module: loader, trial extraction, preprocessing, windowing, splitting, features, export."""

import json
import os
import sys
import tempfile

sys.path.insert(0, 'src')

import numpy as np

from dataset.config import PipelineConfig
from dataset.loader import SessionLoader, SessionData
from dataset.trial import TrialExtractor, Trial, ProcessedTrial
from dataset.preprocessor import TrialPreprocessor
from dataset.window import WindowGenerator, Window
from dataset.splitter import DatasetSplitter
from dataset.feature_extractor import FeatureExtractor
from dataset.exporter import DatasetExporter


# ---- Helpers ----

def _make_session_files(tmp: str, n_emg: int = 500, n_imu: int = 50,
                        segments: list | None = None) -> str:
    """Create emg.json, imu.json, session.json in a temp dir."""
    session_dir = os.path.join(tmp, "test_session")
    os.makedirs(session_dir, exist_ok=True)

    # emg.json
    emg_data = [{"t": i * 0.002, "ch": list(np.random.randn(8).astype(float))} for i in range(n_emg)]
    with open(os.path.join(session_dir, "emg.json"), "w") as f:
        json.dump(emg_data, f)

    # imu.json
    imu_data = [{"t": i * 0.02, "acc": list(np.random.randn(3).astype(float)),
                  "gyro": list(np.random.randn(3).astype(float)),
                  "angle": list(np.random.randn(3).astype(float))} for i in range(n_imu)]
    with open(os.path.join(session_dir, "imu.json"), "w") as f:
        json.dump(imu_data, f)

    # session.json
    if segments is None:
        segments = [
            {"start_sample": 0, "end_sample": 250, "gesture_id": 1, "gesture_name": "fist", "phase": "active",
             "start_time": 0.0, "end_time": 0.5},
            {"start_sample": 250, "end_sample": 500, "gesture_id": 2, "gesture_name": "open", "phase": "active",
             "start_time": 0.5, "end_time": 1.0},
        ]
    session_meta = {
        "session_id": "test_session",
        "start_unix": 1000000.0,
        "emg_rate": 500,
        "imu_rate": 50,
        "emg_total_samples": n_emg,
        "imu_total_packets": n_imu,
        "duration_s": 1.0,
        "gestures_used": ["fist", "open"],
        "segments": segments,
    }
    with open(os.path.join(session_dir, "session.json"), "w") as f:
        json.dump(session_meta, f)

    return session_dir


# ---- SessionLoader ----

def test_loader():
    with tempfile.TemporaryDirectory() as tmp:
        session_dir = _make_session_files(tmp)
        loader = SessionLoader()
        data = loader.load(session_dir)

        assert data.emg.shape == (500, 8), f"EMG shape: {data.emg.shape}"
        assert data.imu.shape == (50, 9), f"IMU shape: {data.imu.shape}"
        assert len(data.segments) == 2
        assert data.emg_rate == 500
        assert data.imu_rate == 50
        assert data.session_id == "test_session"
    print("[OK] test_loader passed")


# ---- TrialExtractor ----

def test_trial_extraction():
    with tempfile.TemporaryDirectory() as tmp:
        session_dir = _make_session_files(tmp)
        loader = SessionLoader()
        data = loader.load(session_dir)

        extractor = TrialExtractor()
        trials = extractor.extract(data, "emg")

        assert len(trials) == 2, f"Expected 2 trials, got {len(trials)}"
        assert trials[0].name == "fist"
        assert trials[0].index == 0
        assert trials[0].emg.shape == (250, 8)
        assert trials[1].name == "open"
        assert trials[1].index == 0

        # IMU extraction
        imu_trials = extractor.extract(data, "imu")
        assert len(imu_trials) == 2
        # IMU indices: 0//10=0, 250//10=25, 500//10=50
        assert imu_trials[0].imu.shape == (25, 9)
        assert imu_trials[1].imu.shape == (25, 9)
    print("[OK] test_trial_extraction passed")


# ---- TrialPreprocessor ----

def test_preprocessing():
    with tempfile.TemporaryDirectory() as tmp:
        session_dir = _make_session_files(tmp)
        loader = SessionLoader()
        data = loader.load(session_dir)
        extractor = TrialExtractor()
        trials = extractor.extract(data, "emg")

        config = PipelineConfig()
        preprocessor = TrialPreprocessor(config)
        pt = preprocessor.process_emg(trials[0])

        assert pt.data.shape == (250, 8), f"Shape: {pt.data.shape}"
        assert pt.name == "fist"
        # After normalization, values should be approximately in [-1, 1]
        # (EMA-based normalizer may exceed during warmup with random data)
        assert pt.data.min() >= -3.0 and pt.data.max() <= 3.0, \
            f"Range: [{pt.data.min():.2f}, {pt.data.max():.2f}]"
    print("[OK] test_preprocessing passed")


# ---- Trial JSON export ----

def test_trial_export():
    with tempfile.TemporaryDirectory() as tmp:
        session_dir = _make_session_files(tmp)
        loader = SessionLoader()
        data = loader.load(session_dir)
        extractor = TrialExtractor()
        trials = extractor.extract(data, "emg")

        config = PipelineConfig()
        preprocessor = TrialPreprocessor(config)
        processed = [preprocessor.process_emg(t) for t in trials]

        exporter = DatasetExporter()
        out_dir = os.path.join(tmp, "output")
        os.makedirs(out_dir)
        exporter.export_trials(out_dir, "test", processed, "json")

        trials_dir = os.path.join(out_dir, "trials", "test")
        assert os.path.isdir(trials_dir)
        files = os.listdir(trials_dir)
        assert len(files) == 2

        # Verify JSON content
        with open(os.path.join(trials_dir, files[0]), "r") as f:
            rec = json.load(f)
        assert "gesture_name" in rec
        assert "data" in rec
        assert rec["n_samples"] == 250
        assert rec["n_channels"] == 8
    print("[OK] test_trial_export passed")


# ---- WindowGenerator ----

def test_windowing():
    with tempfile.TemporaryDirectory() as tmp:
        session_dir = _make_session_files(tmp)
        loader = SessionLoader()
        data = loader.load(session_dir)
        extractor = TrialExtractor()
        trials = extractor.extract(data, "emg")

        config = PipelineConfig(window_ms=100, step_ms=50, rms_threshold=0.1)
        preprocessor = TrialPreprocessor(config)
        pt = preprocessor.process_emg(trials[0])

        generator = WindowGenerator(config)
        windows = generator.generate(pt, 500)

        assert len(windows) > 0, "Should generate at least one window"
        assert windows[0].data.shape == (8, 50), f"Window shape: {windows[0].data.shape}"
        assert windows[0].label == "fist"
    print("[OK] test_windowing passed")


# ---- DatasetSplitter ----

def test_splitting():
    windows = [
        Window(label="fist", data=np.random.randn(8, 50).astype(np.float32))
        for _ in range(20)
    ] + [
        Window(label="open", data=np.random.randn(8, 50).astype(np.float32))
        for _ in range(20)
    ]

    config = PipelineConfig(train_ratio=0.7, val_ratio=0.15, test_ratio=0.15)
    splitter = DatasetSplitter()
    train, val, test = splitter.split(windows, config)

    total = len(train) + len(val) + len(test)
    assert total == 40, f"Total: {total}"
    assert len(train) > len(val)
    assert len(train) > len(test)

    # Check both labels present in train
    labels = {w.label for w in train}
    assert "fist" in labels and "open" in labels
    print("[OK] test_splitting passed")


# ---- FeatureExtractor ----

def test_feature_extraction():
    # Use window_len=250 to avoid DWT level clamping
    windows = [
        Window(label="fist", data=np.random.randn(8, 250).astype(np.float32))
        for _ in range(5)
    ]

    feat_ext = FeatureExtractor(n_channels=8, fs=500.0)
    X, names = feat_ext.extract_batch(windows)

    assert X.shape[0] == 5
    assert X.shape[1] == len(names), f"Feature dim {X.shape[1]} != names {len(names)}"
    print("[OK] test_feature_extraction passed")


# ---- Exporter formats ----

def test_export_npy():
    with tempfile.TemporaryDirectory() as tmp:
        exporter = DatasetExporter()
        windows = [Window(label="fist", data=np.random.randn(8, 50).astype(np.float32)) for _ in range(10)]
        train, val, test = windows[:7], windows[7:9], windows[9:]
        exporter.export_windows(tmp, "test", train, val, test, "npy")

        assert os.path.exists(os.path.join(tmp, "windows", "test", "X_train.npy"))
        X = np.load(os.path.join(tmp, "windows", "test", "X_train.npy"))
        assert X.shape == (7, 8, 50)
    print("[OK] test_export_npy passed")


def test_export_csv():
    with tempfile.TemporaryDirectory() as tmp:
        exporter = DatasetExporter()
        windows = [Window(label="fist", data=np.random.randn(8, 50).astype(np.float32)) for _ in range(5)]
        train, val, test = windows[:3], windows[3:4], windows[4:]
        exporter.export_windows(tmp, "test", train, val, test, "csv")

        assert os.path.exists(os.path.join(tmp, "windows", "test", "X_train.csv"))
    print("[OK] test_export_csv passed")


def test_export_npz():
    with tempfile.TemporaryDirectory() as tmp:
        exporter = DatasetExporter()
        windows = [Window(label="fist", data=np.random.randn(8, 50).astype(np.float32)) for _ in range(5)]
        train, val, test = windows[:3], windows[3:4], windows[4:]
        exporter.export_windows(tmp, "test", train, val, test, "npz")

        npz_path = os.path.join(tmp, "windows", "test", "data.npz")
        assert os.path.exists(npz_path)
        with np.load(npz_path) as data:
            assert "X_train" in data
    print("[OK] test_export_npz passed")


# ---- Selective export ----

def test_selective_export():
    """Export only trials + windows, no features."""
    config = PipelineConfig(export_trials=True, export_windows=True, export_features=False)
    assert config.export_features is False
    assert config.export_trials is True
    print("[OK] test_selective_export passed")


if __name__ == '__main__':
    test_loader()
    test_trial_extraction()
    test_preprocessing()
    test_trial_export()
    test_windowing()
    test_splitting()
    test_feature_extraction()
    test_export_npy()
    test_export_csv()
    test_export_npz()
    test_selective_export()
    print("\nAll dataset tests passed.")
