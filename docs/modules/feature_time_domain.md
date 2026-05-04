# feature_time_domain — 时域特征提取

## 概述

从窗口化的 sEMG 数据中提取时域统计特征。输入形状 `(window_size, n_channels)`，输出扁平特征向量。

## 类与接口

### `TimeDomainExtractor`

```python
from feature.time_domain import TimeDomainExtractor

ext = TimeDomainExtractor(n_channels=8, zc_threshold=1e-6, ssc_threshold=1e-6)
features = ext.extract(data)          # → (n_features_total,)
matrix   = ext.extract_matrix(data)   # → (n_feature_types, n_channels)
```

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `n_channels` | `int` | 8 | EMG 通道数 |
| `zc_threshold` | `float` | 1e-6 | 过零点检测的最小信号范围 |
| `ssc_threshold` | `float` | 1e-6 | 斜率符号变化的最小幅度 |

### 属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `n_features` | `int` | 总特征数 = 7 × n_channels |
| `feature_names` | `list[str]` | 每个向量元素的名称列表 |

## 特征说明（每通道）

| 特征 | 公式 | 说明 |
|------|------|------|
| MAV | `mean(\|x\|)` | 平均绝对值，反映信号幅度 |
| RMS | `sqrt(mean(x²))` | 均方根，反映信号功率 |
| WL | `sum(\|Δx\|)` | 波形长度，反映信号复杂度 |
| ZC | 过零计数 | 穿越阈值带的次数，反映频率信息 |
| SSC | 斜率符号变化 | 局部极值点数，反映频率成分 |
| VAR | `var(x)` | 方差，信号离差程度 |
| IEMG | `sum(\|x\|)` | 积分肌电，肌肉激活总量 |

## 使用示例

```python
import numpy as np
from feature.time_domain import TimeDomainExtractor

ext = TimeDomainExtractor(n_channels=8)

# 100-sample window (200ms at 500Hz)
window = np.random.randn(100, 8).astype(np.float32)
features = ext.extract(window)  # shape: (56,)

# 获取特征名称
print(ext.feature_names[:8])  # ['MAV_ch0', ..., 'MAV_ch7']
```

## 实现细节

- 过零点（ZC）和斜率符号变化（SSC）使用自适应阈值（信号范围的 1% 或构造函数参数中的较大值），以抑制噪声
- 所有计算使用 float64 精度，输出为 float32
- 空输入返回空向量（shape `(0,)`）

## 测试

```bash
python tests/test_feature.py
```

测试覆盖：输出形状、空输入、正弦波基准验证、特征名称、提取矩阵形状。
