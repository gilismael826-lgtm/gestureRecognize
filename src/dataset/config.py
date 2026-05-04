"""Pipeline configuration dataclass."""

from dataclasses import dataclass, field


@dataclass
class PipelineConfig:
    """Configuration for the data processing pipeline."""

    data_type: str = "emg"              # "emg" or "imu"
    window_ms: int = 200                # window length (ms)
    step_ms: int = 50                   # step size (ms)
    emg_filter_low: float = 20.0        # bandpass low cutoff (Hz)
    emg_filter_high: float = 200.0      # bandpass high cutoff (Hz)
    notch_freq: float = 50.0            # notch frequency (Hz)
    normalize_alpha: float = 0.01       # MinMaxNormalizer EMA coefficient
    rms_threshold: float = 0.3          # RMS activation threshold [0, 1]
    train_ratio: float = 0.7
    val_ratio: float = 0.15
    test_ratio: float = 0.15
    export_trials: bool = True
    trial_format: str = "json"
    export_windows: bool = True
    window_format: str = "npy"          # "npy" / "csv" / "npz" / "hdf5"
    export_features: bool = True
    feature_format: str = "npy"         # "npy" / "csv" / "npz" / "hdf5"
