# dataset — 数据处理与数据集生成模块

## 概述

将 `data/raw/` 中的原始录制数据转换为 `data/processed/` 下适合多种模型训练的标准数据集。

处理流程：原始 JSON → 切试次(active) → 滤波+归一化 → RMS 激活检测裁剪首尾 → 滑窗 → 划分 train/val/test → 导出。

EMG 和 IMU 分开处理，输出到各自的数据集目录。

## 模块结构

| 模块 | 说明 |
|------|------|
| `config.py` | PipelineConfig 数据类 |
| `loader.py` | SessionLoader: 读取 emg.json/imu.json/session.json |
| `trial.py` | TrialExtractor: 按 segments 切出 active 试次 |
| `preprocessor.py` | TrialPreprocessor: 滤波+归一化 |
| `window.py` | WindowGenerator: RMS 激活检测裁剪+滑窗 |
| `splitter.py` | DatasetSplitter: 分层 train/val/test 划分 |
| `feature_extractor.py` | FeatureExtractor: 批量特征提取 |
| `exporter.py` | DatasetExporter: 多格式导出 |
| `pipeline.py` | DataPipeline: 流水线编排 |
| `gui.py` | ProcessingDialog: GUI 配置对话框 |

## 核心类

### PipelineConfig

```python
from dataset.config import PipelineConfig

config = PipelineConfig(
    data_type="emg",
    window_ms=200,
    step_ms=50,
    rms_threshold=0.3,
    train_ratio=0.7,
    val_ratio=0.15,
    test_ratio=0.15,
    export_trials=True,
    trial_format="json",
    export_windows=True,
    window_format="npy",
    export_features=True,
    feature_format="npy",
)
```

### SessionLoader

```python
from dataset.loader import SessionLoader

loader = SessionLoader()
data = loader.load("data/raw/20260504_153000_fist")
# data.emg → (N, 8) float32
# data.imu → (M, 9) float32
# data.segments → list[dict]
```

### TrialExtractor

```python
from dataset.trial import TrialExtractor

extractor = TrialExtractor()
trials = extractor.extract(data, "emg")
# trials[0].name → "fist"
# trials[0].emg → (n_samples, 8)
```

### TrialPreprocessor

```python
from dataset.preprocessor import TrialPreprocessor

preprocessor = TrialPreprocessor(config)
pt = preprocessor.process_emg(trials[0])
# pt.data → (n_samples, 8) float32, normalized to [-1, 1]
```

### WindowGenerator

```python
from dataset.window import WindowGenerator

generator = WindowGenerator(config)
windows = generator.generate(pt, sample_rate=500)
# windows[0].data → (8, window_len)
# windows[0].label → "fist"
```

### DatasetSplitter

```python
from dataset.splitter import DatasetSplitter

splitter = DatasetSplitter()
train, val, test = splitter.split(windows, config)
```

### FeatureExtractor

```python
from dataset.feature_extractor import FeatureExtractor

feat_ext = FeatureExtractor(n_channels=8, fs=500.0)
X, names = feat_ext.extract_batch(train)
# X → (N, n_features) float32
# names → ["MAV_ch0", "MAV_ch1", ...]
```

### DataPipeline

```python
from dataset.pipeline import DataPipeline

pipeline = DataPipeline()
pipeline.progress.connect(on_progress)
pipeline.finished.connect(on_finished)
pipeline.run(session_dirs, config, "data/processed")
```

## 输出结构

每次运行在 trials/windows/features/metadata 下生成时间戳子目录（`YYYYMMDD_HHMMSS`），多次处理互不覆盖。

```
data/processed/
  emg_200ms_50ms/
    trials/
      20260504_203015/
        trial_000_fist.json
        trial_001_open.json
      20260504_210530/
        trial_000_fist.json
    windows/
      20260504_203015/
        X_train.npy / y_train.npy
        X_val.npy / y_val.npy
        X_test.npy / y_test.npy
        gesture_map.json
      20260504_210530/
        ...
    features/
      20260504_203015/
        X_train.npy / y_train.npy
        feature_names.json
    metadata/
      20260504_203015/
        metadata.json
  imu_200ms_50ms/
    ...
```

## 试次 JSON 格式

```json
{
  "gesture_name": "fist",
  "trial_index": 0,
  "n_samples": 1500,
  "n_channels": 8,
  "data": [[...], ...]
}
```

`data` 为预处理后（滤波+归一化）的信号。

## 导出格式

| 格式 | 说明 |
|------|------|
| `.npy` | numpy 二进制，sklearn/pytorch 直接加载 |
| `.csv` | 文本，可用 Excel/pandas 查看 |
| `.npz` | 压缩 numpy，多数组打包 |
| `.hdf5` | 大规模数据集，支持分块读取 |

## GUI

通过菜单栏 `Dataset → Process Data...` 打开 ProcessingDialog，可配置：
- 数据源选择
- 窗口参数
- 输出选择（试次/窗口/特征各自独立勾选+格式选择）
- 划分比例
- 输出目录

## 测试

```bash
python tests/test_dataset.py
```

11 个测试覆盖：加载、试次提取、预处理、试次导出、滑窗、划分、特征提取、多格式导出。
