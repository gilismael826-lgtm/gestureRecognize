"""Data processing pipeline orchestrator."""

import os
from datetime import datetime

import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal

from .config import PipelineConfig
from .loader import SessionLoader
from .trial import TrialExtractor, ProcessedTrial
from .preprocessor import TrialPreprocessor
from .window import WindowGenerator
from .splitter import DatasetSplitter
from .feature_extractor import FeatureExtractor
from .exporter import DatasetExporter


class DataPipeline(QObject):
    """Orchestrate the full data processing pipeline."""

    progress = pyqtSignal(str, float)   # message, percent (0-1)
    finished = pyqtSignal(str)          # output_dir
    error = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._loader = SessionLoader()
        self._extractor = TrialExtractor()
        self._exporter = DatasetExporter()

    def run(self, session_dirs: list[str], config: PipelineConfig, output_dir: str) -> None:
        """Execute the full pipeline.

        Args:
            session_dirs: List of raw session directories.
            config: Pipeline configuration.
            output_dir: Base output directory (e.g., data/processed).
        """
        try:
            self._run(session_dirs, config, output_dir)
        except Exception as e:
            self.error.emit(str(e))

    def _run(self, session_dirs: list[str], config: PipelineConfig, output_dir: str) -> None:
        # Build output dir name: emg_200ms_50ms or imu_200ms_50ms
        ds_name = f"{config.data_type}_{config.window_ms}ms_{config.step_ms}ms"
        ds_dir = os.path.join(output_dir, ds_name)
        os.makedirs(ds_dir, exist_ok=True)

        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        sample_rate = 500 if config.data_type == "emg" else 50

        # Step 1: Load all sessions
        self.progress.emit("加载会话数据...", 0.0)
        all_trials = []
        sessions_used = []
        for sd in session_dirs:
            data = self._loader.load(sd)
            sessions_used.append(data.session_id)
            trials = self._extractor.extract(data, config.data_type)
            all_trials.extend(trials)

        if not all_trials:
            self.error.emit("没有找到有效的 active 试次")
            return

        # Step 2: Preprocess
        self.progress.emit("预处理试次...", 0.15)
        preprocessor = TrialPreprocessor(config)
        processed: list[ProcessedTrial] = []
        for trial in all_trials:
            if config.data_type == "emg":
                pt = preprocessor.process_emg(trial)
            else:
                pt = preprocessor.process_imu(trial)
            processed.append(pt)

        # Step 3: Export trials
        if config.export_trials:
            self.progress.emit("导出试次...", 0.3)
            self._exporter.export_trials(ds_dir, run_id, processed, config.trial_format)

        # Step 4: Sliding windows
        self.progress.emit("生成滑动窗口...", 0.4)
        generator = WindowGenerator(config)
        all_windows = []
        for pt in processed:
            windows = generator.generate(pt, sample_rate)
            all_windows.extend(windows)

        if not all_windows:
            self.error.emit("没有生成有效窗口（RMS 阈值可能过高）")
            return

        # Step 5: Split
        self.progress.emit("划分数据集...", 0.55)
        splitter = DatasetSplitter()
        train, val, test = splitter.split(all_windows, config)

        # Build gesture map
        gesture_map: dict[str, int] = {}
        for w in all_windows:
            if w.label not in gesture_map:
                gesture_map[w.label] = len(gesture_map)

        # Step 6: Export windows
        if config.export_windows:
            self.progress.emit("导出窗口...", 0.65)
            self._exporter.export_windows(ds_dir, run_id, train, val, test, config.window_format)

        # Step 7: Features (EMG only)
        if config.export_features and config.data_type == "emg":
            self.progress.emit("提取特征...", 0.75)
            feat_ext = FeatureExtractor(n_channels=8, fs=500.0)
            X_train, feature_names = feat_ext.extract_batch(train)
            X_val, _ = feat_ext.extract_batch(val)
            X_test, _ = feat_ext.extract_batch(test)

            y_train = np.array([gesture_map[w.label] for w in train], dtype=np.int64)
            y_val = np.array([gesture_map[w.label] for w in val], dtype=np.int64)
            y_test = np.array([gesture_map[w.label] for w in test], dtype=np.int64)

            self.progress.emit("导出特征...", 0.85)
            self._exporter.export_features(
                ds_dir, run_id, X_train, y_train, X_val, y_val, X_test, y_test,
                feature_names, config.feature_format,
            )

        # Step 8: Metadata
        self.progress.emit("保存元数据...", 0.95)
        self._exporter.export_metadata(
            ds_dir, run_id, config, gesture_map,
            n_train=len(train), n_val=len(val), n_test=len(test),
            sessions=sessions_used,
        )

        self.progress.emit("完成", 1.0)
        self.finished.emit(ds_dir)
