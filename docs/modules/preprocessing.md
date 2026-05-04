# 预处理模块 (preprocessing)

## 状态

✅ **已实现** - 2026-05-03（Phase 2）

实时信号预处理：带通滤波 → 陷波滤波后，Z-score 标准化和 min-max 归一化互斥选择其一。

## 模块概述

对 EMG 原始数据进行在线预处理，消除工频干扰和电极漂移，输出适合特征提取和模型输入的标准化信号。IMU 数据不在本阶段处理（Phase 3 特征工程时处理）。

### 处理流水线

```
原始 EMG (每包 10 帧) → [Filter]  bandpass 20-200Hz → notch 50Hz
                           ↓
                    ┌──────┴──────┐（互斥）
                    ↓              ↓
              [Z-score]      [Normalize]
              (x-μ)/σ        min-max → [-1,1]
                    ↓              ↓
                    GUI / 后续处理
```

Filter 必须前置开启，Z-score 和 Normalize 互斥——开启一个自动关闭另一个。

## 类与接口

### EMGFilter (`filter.py`)

```python
class EMGFilter:
    def __init__(self, fs: float = 500.0,
                 bandpass: tuple[float, float] = (20.0, 200.0),
                 notch: float = 50.0) -> None
    def process(self, data: np.ndarray) -> np.ndarray
    def reset(self) -> None
```

**滤波器设计**：

| 滤波器 | 类型 | 阶数 | 频率 | 结构 |
|--------|------|------|------|------|
| 带通 | Butterworth | 4 | 20-200 Hz | SOS |
| 陷波 | Butterworth | 2 | 50 Hz (49-51) | SOS |

**`process(data)`**：输入 `(n_samples, 8)` float32，输出同形状。支持分段调用，SOS `zi` 状态自动保持连续。

**`reset()`**：清除滤波器内部状态（断连时调用）。

### SlidingStandardizer (`standardization.py`)

Z-score 标准化：`(x - μ) / σ`。

```python
class SlidingStandardizer:
    def __init__(self, n_channels: int = 8,
                 alpha: float = 0.001,
                 eps: float = 1e-6) -> None
    def process(self, data: np.ndarray) -> np.ndarray
    def reset(self) -> None
```

**参数**：`alpha=0.001` → 时间常数 ~1000 采样点（2s at 500Hz）。

**`process(data)`**：输入 `(n_samples, 8)`，输出同形状。μ 和 σ 逐样本 EMA 更新，自适应慢漂移。

**`reset()`**：重置统计量（μ=0, σ=1）。

**属性**：`current_mean` / `current_std`（调试用）。

### MinMaxNormalizer (`normalization.py`)

Min-max 归一化：缩放到 [-1, 1]，静息 ≈ 0，激活时正负摆动。

```python
class MinMaxNormalizer:
    def __init__(self, n_channels: int = 8,
                 alpha: float = 0.01,
                 eps: float = 1e-6) -> None
    def process(self, data: np.ndarray) -> np.ndarray
    def reset(self) -> None
```

**参数**：`alpha=0.01` → 时间常数 ~100 采样点（0.2s at 500Hz）。min 只降不升、max 只升不降（方向性 EMA），防止信号静默期动态范围收缩。

**`process(data)`**：输入 `(n_samples, 8)`，输出同形状 [-1, 1]。首次调用用第一个采样点初始化 min/max。

**`reset()`**：重置 min/max 并置 warmup 标志。

**属性**：`current_min` / `current_max`（调试用）。

### Z-score vs Min-max

两者互斥，都基于滤波后数据，不可同时启用。

| | Z-score (标准化) | Min-max (归一化) |
|---|---|---|
| 输出范围 | ~[-3, +3]，均值≈0 | [-1, 1]，中心≈0 |
| 收敛时间 | ~2s | ~0.2s |
| 适用场景 | 模型输入、跨通道比较 | 固定范围显示、阈值判断、双极性特征 |
| 缺点 | 静息期可能放大噪声 | 初期范围未稳定时可能溢出 [-1,1] |

## 使用示例

```python
from preprocessing.filter import EMGFilter
from preprocessing.standardization import SlidingStandardizer
from preprocessing.normalization import MinMaxNormalizer

filt = EMGFilter()
stdizer = SlidingStandardizer()
norm = MinMaxNormalizer()

for packet in incoming_packets:
    emg = np.array(packet.emg, dtype=np.float32)  # (10, 8)

    if filter_enabled:
        emg = filt.process(emg)
    if normalize_enabled:
        emg = norm.process(emg)
    elif zscore_enabled:
        emg = stdizer.process(emg)

    buffer[-10:] = emg
```

## 集成点

`app.py` 的 `_flush()` 中按数据包逐包调用预处理：

```
popleft() → np.array(pkt.emg) → [filter] → [normalize] 或 [zscore]（互斥）→ buffer write
```

`app.py` 提供开关接口：
- `set_filter_enabled(enabled: bool)`
- `set_zscore_enabled(enabled: bool)`
- `set_normalize_enabled(enabled: bool)`

断连时自动 `reset()` 三个处理器。

## 测试说明

| 测试 | 覆盖 | 结果 |
|------|------|------|
| test_filter_50hz_suppressed | 50Hz 工频抑制率 < 0.1 | ✅ |
| test_filter_100hz_passes | 100Hz 信号通过率 > 0.5 | ✅ |
| test_filter_state_continuity | 分段滤波与一次性滤波一致 | ✅ |
| test_filter_reset | Reset 后输出一致 | ✅ |
| test_zscore_convergence | 静息噪声收敛至 0 均值 | ✅ |
| test_zscore_adaptation | 跟踪慢漂移基线 | ✅ |
| test_zscore_reset | Reset 后输出一致 | ✅ |
| test_minmax_bounds | 输出收敛至 [-1, 1] 附近 | ✅ |
| test_minmax_range_expands | 范围随新极值扩展 | ✅ |
| test_minmax_reset | Reset 后输出一致 | ✅ |
| test_empty_input | 空数组边界处理 | ✅ |

运行: `python tests/test_preprocessing.py`
