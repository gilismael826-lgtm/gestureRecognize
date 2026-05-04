"""Export trials, windows, features to various formats."""

import json
import os

import numpy as np

from .config import PipelineConfig
from .trial import ProcessedTrial
from .window import Window


class DatasetExporter:
    """Export dataset components to disk in multiple formats."""

    def export_trials(self, output_dir: str, run_id: str,
                       trials: list[ProcessedTrial], fmt: str) -> None:
        """Export preprocessed trials to trials/<run_id>/ directory."""
        trials_dir = os.path.join(output_dir, "trials", run_id)
        os.makedirs(trials_dir, exist_ok=True)

        if fmt == "json":
            for trial in trials:
                filename = f"trial_{trial.index:03d}_{trial.name}.json"
                path = os.path.join(trials_dir, filename)
                record = {
                    "gesture_name": trial.name,
                    "trial_index": trial.index,
                    "n_samples": len(trial.data),
                    "n_channels": trial.data.shape[1] if len(trial.data) > 0 else 0,
                    "data": trial.data.tolist(),
                }
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(record, f, ensure_ascii=False)

    def export_windows(self, output_dir: str, run_id: str,
                       train: list[Window], val: list[Window], test: list[Window],
                       fmt: str) -> None:
        """Export windowed data to windows/<run_id>/ directory."""
        windows_dir = os.path.join(output_dir, "windows", run_id)
        os.makedirs(windows_dir, exist_ok=True)

        X_train, y_train, gesture_map = self._windows_to_arrays(train)
        X_val, y_val, _ = self._windows_to_arrays(val, gesture_map)
        X_test, y_test, _ = self._windows_to_arrays(test, gesture_map)

        self._save_arrays(windows_dir, fmt,
                          X_train=X_train, y_train=y_train,
                          X_val=X_val, y_val=y_val,
                          X_test=X_test, y_test=y_test)

        # Save gesture map
        with open(os.path.join(windows_dir, "gesture_map.json"), "w", encoding="utf-8") as f:
            json.dump(gesture_map, f, ensure_ascii=False)

    def export_features(self, output_dir: str, run_id: str,
                        X_train: np.ndarray, y_train: np.ndarray,
                        X_val: np.ndarray, y_val: np.ndarray,
                        X_test: np.ndarray, y_test: np.ndarray,
                        feature_names: list[str], fmt: str) -> None:
        """Export feature vectors to features/<run_id>/ directory."""
        features_dir = os.path.join(output_dir, "features", run_id)
        os.makedirs(features_dir, exist_ok=True)

        self._save_arrays(features_dir, fmt,
                          X_train=X_train, y_train=y_train,
                          X_val=X_val, y_val=y_val,
                          X_test=X_test, y_test=y_test)

        with open(os.path.join(features_dir, "feature_names.json"), "w", encoding="utf-8") as f:
            json.dump(feature_names, f, ensure_ascii=False)

    def export_metadata(self, output_dir: str, run_id: str, config: PipelineConfig,
                        gesture_map: dict, n_train: int, n_val: int, n_test: int,
                        sessions: list[str]) -> None:
        """Export metadata.json to the run directory."""
        meta_dir = os.path.join(output_dir, "metadata", run_id)
        os.makedirs(meta_dir, exist_ok=True)
        sample_rate = 500 if config.data_type == "emg" else 50
        window_len = config.window_ms * sample_rate // 1000
        step_len = config.step_ms * sample_rate // 1000
        n_channels = 8 if config.data_type == "emg" else 9

        meta = {
            "data_type": config.data_type,
            "window_ms": config.window_ms,
            "step_ms": config.step_ms,
            "sample_rate": sample_rate,
            "window_len": window_len,
            "step_len": step_len,
            "n_channels": n_channels,
            "rms_threshold": config.rms_threshold,
            "train_ratio": config.train_ratio,
            "val_ratio": config.val_ratio,
            "test_ratio": config.test_ratio,
            "n_train": n_train,
            "n_val": n_val,
            "n_test": n_test,
            "gestures": gesture_map,
            "sessions_used": sessions,
            "export_trials": config.export_trials,
            "trial_format": config.trial_format,
            "export_windows": config.export_windows,
            "window_format": config.window_format,
            "export_features": config.export_features,
            "feature_format": config.feature_format,
        }

        path = os.path.join(meta_dir, "metadata.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    @staticmethod
    def _windows_to_arrays(windows: list[Window], gesture_map: dict | None = None
                           ) -> tuple[np.ndarray, np.ndarray, dict]:
        """Convert windows to X, y arrays."""
        if not windows:
            empty_x = np.empty((0, 0), dtype=np.float32)
            empty_y = np.empty(0, dtype=np.int64)
            return empty_x, empty_y, gesture_map or {}

        if gesture_map is None:
            gesture_map = {}
            for w in windows:
                if w.label not in gesture_map:
                    gesture_map[w.label] = len(gesture_map)

        X = np.array([w.data for w in windows], dtype=np.float32)
        y = np.array([gesture_map[w.label] for w in windows], dtype=np.int64)
        return X, y, gesture_map

    @staticmethod
    def _save_arrays(directory: str, fmt: str, **arrays: np.ndarray) -> None:
        """Save arrays in the specified format."""
        if fmt == "npy":
            for name, arr in arrays.items():
                np.save(os.path.join(directory, f"{name}.npy"), arr)
        elif fmt == "csv":
            for name, arr in arrays.items():
                if arr.ndim == 1:
                    np.savetxt(os.path.join(directory, f"{name}.csv"), arr, fmt="%g")
                else:
                    # Flatten to 2D for CSV
                    flat = arr.reshape(len(arr), -1)
                    np.savetxt(os.path.join(directory, f"{name}.csv"), flat, delimiter=",", fmt="%g")
        elif fmt == "npz":
            np.savez_compressed(os.path.join(directory, "data.npz"), **arrays)
        elif fmt == "hdf5":
            try:
                import h5py
                with h5py.File(os.path.join(directory, "data.h5"), "w") as f:
                    for name, arr in arrays.items():
                        f.create_dataset(name, data=arr, compression="gzip")
            except ImportError:
                raise ImportError("h5py is required for HDF5 export. Install with: pip install h5py")
