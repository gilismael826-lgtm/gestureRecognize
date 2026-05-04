# feature_time_freq — 时频域特征提取

## 概述

使用离散小波变换（DWT）将 sEMG 信号分解到不同频带，在每个子带提取能量比和香农熵。

## 类与接口

### `TimeFreqExtractor`

```python
from feature.time_freq import TimeFreqExtractor

ext = TimeFreqExtractor(n_channels=8, wavelet='db4', level=4)
features = ext.extract(data)  # → (n_features_total,)
```

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `n_channels` | `int` | 8 | EMG 通道数 |
| `wavelet` | `str` | `'db4'` | 小波基函数（Daubechies 4，常用于 EMG） |
| `level` | `int` | 4 | 分解层数（自动限制 ≤ dwt_max_level） |

### 属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `n_sub_bands` | `int` | 子带数 = level + 1 |
| `n_features_per_channel` | `int` | 每通道特征数 = n_sub_bands × 2 |
| `n_features` | `int` | 总特征数 |
| `feature_names` | `list[str]` | 每个向量元素的名称列表 |

## 特征说明（每子带）

| 特征 | 说明 |
|------|------|
| 能量比 (Energy Ratio) | 子带能量 / 总能量，反映各频带能量分布 |
| 香农熵 (Shannon Entropy) | 小波系数的熵，反映信号复杂度 |

子带命名：`D1, D2, ..., D_level`（细节系数，从高频到低频）+ `A{level}`（近似系数，最低频）。

## 使用示例

```python
import numpy as np
from feature.time_freq import TimeFreqExtractor

ext = TimeFreqExtractor(n_channels=8, wavelet='db4', level=4)

# 需要足够长的窗口以支持高分解层数
window = np.random.randn(256, 8).astype(np.float32)
features = ext.extract(window)  # shape (n_features,)
```

## 实现细节

- 使用 `pywt.wavedec` 进行 DWT 分解
- 分解层数自动限制为 `pywt.dwt_max_level(len(x), wavelet)`，短窗口不会崩溃
- 子带按频率从高到低排列：D1, D2, ..., D_level, A_level
- 能量比总和始终为 1.0（数值精度范围内）
- 香农熵通过 `-Σ(p * log2(p))` 计算，p 为归一化平方系数

## 测试

```bash
python tests/test_feature.py
```

测试覆盖：不同窗口长度的层数自适应、能量比之和验证、熵非负、空输入。
