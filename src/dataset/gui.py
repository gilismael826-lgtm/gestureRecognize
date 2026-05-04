"""Processing dialog for dataset generation configuration."""

import os

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QSpinBox, QProgressBar, QVBoxLayout, QMessageBox,
)

from .config import PipelineConfig


class ProcessingDialog(QDialog):
    """Dialog for configuring and launching data processing pipeline."""

    processing_started = pyqtSignal(list, PipelineConfig, str)  # dirs, config, output_dir

    def __init__(self, raw_dir: str = "data/raw", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("数据处理")
        self.setMinimumWidth(500)

        self._raw_dir = raw_dir

        layout = QVBoxLayout(self)

        # --- Data source ---
        src_group = QGroupBox("数据源")
        src_layout = QVBoxLayout(src_group)
        self._session_list = QListWidget()
        self._session_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self._refresh_sessions()
        src_layout.addWidget(self._session_list)
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_sessions)
        src_layout.addWidget(refresh_btn)
        layout.addWidget(src_group)

        # --- Parameters ---
        param_group = QGroupBox("参数配置")
        param_layout = QFormLayout(param_group)

        self._data_type = QComboBox()
        self._data_type.addItems(["emg", "imu"])
        param_layout.addRow("数据类型:", self._data_type)

        self._window_ms = QSpinBox()
        self._window_ms.setRange(50, 2000)
        self._window_ms.setValue(200)
        self._window_ms.setSuffix(" ms")
        param_layout.addRow("窗口长度:", self._window_ms)

        self._step_ms = QSpinBox()
        self._step_ms.setRange(10, 1000)
        self._step_ms.setValue(50)
        self._step_ms.setSuffix(" ms")
        param_layout.addRow("步长:", self._step_ms)

        self._rms_threshold = QDoubleSpinBox()
        self._rms_threshold.setRange(0.01, 1.0)
        self._rms_threshold.setValue(0.3)
        self._rms_threshold.setSingleStep(0.05)
        param_layout.addRow("RMS阈值:", self._rms_threshold)

        layout.addWidget(param_group)

        # --- Output selection ---
        out_group = QGroupBox("输出选择")
        out_layout = QFormLayout(out_group)

        trial_row = QHBoxLayout()
        self._export_trials = QCheckBox("试次")
        self._export_trials.setChecked(True)
        trial_row.addWidget(self._export_trials)
        trial_row.addWidget(QLabel("格式:"))
        self._trial_format = QComboBox()
        self._trial_format.addItems(["json"])
        trial_row.addWidget(self._trial_format)
        out_layout.addRow(trial_row)

        window_row = QHBoxLayout()
        self._export_windows = QCheckBox("窗口")
        self._export_windows.setChecked(True)
        window_row.addWidget(self._export_windows)
        window_row.addWidget(QLabel("格式:"))
        self._window_format = QComboBox()
        self._window_format.addItems(["npy", "csv", "npz", "hdf5"])
        window_row.addWidget(self._window_format)
        out_layout.addRow(window_row)

        feature_row = QHBoxLayout()
        self._export_features = QCheckBox("特征")
        self._export_features.setChecked(True)
        feature_row.addWidget(self._export_features)
        feature_row.addWidget(QLabel("格式:"))
        self._feature_format = QComboBox()
        self._feature_format.addItems(["npy", "csv", "npz", "hdf5"])
        feature_row.addWidget(self._feature_format)
        out_layout.addRow(feature_row)

        layout.addWidget(out_group)

        # --- Split ratios ---
        split_group = QGroupBox("划分比例")
        split_layout = QFormLayout(split_group)

        self._train_ratio = QSpinBox()
        self._train_ratio.setRange(10, 90)
        self._train_ratio.setValue(70)
        self._train_ratio.setSuffix(" %")
        split_layout.addRow("训练:", self._train_ratio)

        self._val_ratio = QSpinBox()
        self._val_ratio.setRange(0, 50)
        self._val_ratio.setValue(15)
        self._val_ratio.setSuffix(" %")
        split_layout.addRow("验证:", self._val_ratio)

        self._test_ratio = QSpinBox()
        self._test_ratio.setRange(0, 50)
        self._test_ratio.setValue(15)
        self._test_ratio.setSuffix(" %")
        split_layout.addRow("测试:", self._test_ratio)

        layout.addWidget(split_group)

        # --- Output directory ---
        dir_group = QGroupBox("输出目录")
        dir_layout = QHBoxLayout(dir_group)
        self._output_dir = QLineEdit("data/processed")
        dir_layout.addWidget(self._output_dir)
        browse_btn = QPushButton("浏览")
        browse_btn.clicked.connect(self._browse_output)
        dir_layout.addWidget(browse_btn)
        layout.addWidget(dir_group)

        # --- Progress bar ---
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        layout.addWidget(self._progress)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        self._start_btn = QPushButton("开始处理")
        self._start_btn.clicked.connect(self._on_start)
        btn_layout.addWidget(self._start_btn)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

    def _refresh_sessions(self) -> None:
        self._session_list.clear()
        if not os.path.isdir(self._raw_dir):
            return
        for name in sorted(os.listdir(self._raw_dir)):
            path = os.path.join(self._raw_dir, name)
            if os.path.isdir(path) and os.path.exists(os.path.join(path, "session.json")):
                self._session_list.addItem(name)

    def _browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择输出目录", self._output_dir.text())
        if path:
            self._output_dir.setText(path)

    def _on_start(self) -> None:
        selected = self._session_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "提示", "请至少选择一个会话")
            return

        dirs = [os.path.join(self._raw_dir, item.text()) for item in selected]

        total = self._train_ratio.value() + self._val_ratio.value() + self._test_ratio.value()
        if abs(total - 100) > 1:
            QMessageBox.warning(self, "提示", f"划分比例总和应为 100%，当前为 {total}%")
            return

        config = PipelineConfig(
            data_type=self._data_type.currentText(),
            window_ms=self._window_ms.value(),
            step_ms=self._step_ms.value(),
            rms_threshold=self._rms_threshold.value(),
            train_ratio=self._train_ratio.value() / 100.0,
            val_ratio=self._val_ratio.value() / 100.0,
            test_ratio=self._test_ratio.value() / 100.0,
            export_trials=self._export_trials.isChecked(),
            trial_format=self._trial_format.currentText(),
            export_windows=self._export_windows.isChecked(),
            window_format=self._window_format.currentText(),
            export_features=self._export_features.isChecked(),
            feature_format=self._feature_format.currentText(),
        )

        output_dir = self._output_dir.text()
        self._start_btn.setEnabled(False)
        self.processing_started.emit(dirs, config, output_dir)

    def update_progress(self, message: str, percent: float) -> None:
        """Update progress bar from pipeline signals."""
        self._progress.setValue(int(percent * 100))

    def on_finished(self, output_dir: str) -> None:
        """Called when pipeline completes."""
        self._start_btn.setEnabled(True)
        QMessageBox.information(self, "完成", f"数据集已生成到:\n{output_dir}")
        self.accept()

    def on_error(self, message: str) -> None:
        """Called when pipeline errors."""
        self._start_btn.setEnabled(True)
        QMessageBox.critical(self, "错误", message)
