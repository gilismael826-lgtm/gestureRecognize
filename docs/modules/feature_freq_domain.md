# feature_freq_domain — 频域特征提取

## 概述

使用 Welch 方法估计功率谱密度（PSD），从窗口化 sEMG 数据中提取频域统计特征。

## 类与接口

### `FreqDomainExtractor`

```python
from feature.freq_domain import FreqDomainExtractor

ext = FreqDomainExtractor(fs=500, n_channels=8, nperseg=64)
features = ext.extract(data)          # → (n_features_total,)
matrix   = ext.extract_matrix(data)   # → (n_feature_types, n_channels)
```

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `fs` | `float` | 500.0 | 采样率 (Hz) |
| `n_channels` | `int` | 8 | EMG 通道数 |
| `nperseg` | `int` | 64 | Welch PSD 的每段长度（自动限制 ≤256） |
| `low_band` | `tuple[float,float]` | (20, 100) | 低频带 (Hz) |
| `high_band` | `tuple[float,float]` | (100, 200) | 高频带 (Hz) |

### 属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `n_features` | `int` | 总特征数 = 4 × n_channels |
| `feature_names` | `list[str]` | 每个向量元素的名称列表 |

## 特征说明（每通道）

| 特征 | 说明 |
|------|------|
| MNF (Mean Frequency) | 功率谱质心，反映肌纤维传导速度 |
| MDF (Median Frequency) | 功率谱中位数频率，疲劳监测指标 |
| PKF (Peak Frequency) | 功率谱峰值频率 |
| SPR (Spectral Power Ratio) | 低频/高频能量比，反映肌肉激活模式 |

## 使用示例

```python
import numpy as np
from feature.freq_domain import FreqDomainExtractor

ext = FreqDomainExtractor(fs=500, n_channels=8)

# 200-sample window for better frequency resolution
window = np.random.randn(200, 8).astype(np.float32)
features = ext.extract(window)  # shape: (32,)
```

## 实现细节

- PSD 通过 `scipy.signal.welch` 计算，使用 `detrend='constant'` 去直流
- `nperseg` 自动限制为 `min(nperseg, max(n_samples//2, 16))` 以适应短窗口
- MDF 使用累积和 + `np.searchsorted` 高效计算
- 功率过低（<1e-12）时返回 0，避免除零

## 测试

```bash
python tests/test_feature.py
```

测试覆盖：输出形状、空输入、正弦波频率验证、SPR 非负、特征名称。
