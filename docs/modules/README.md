# 模块说明文档目录

本目录用于记录各个功能模块的详细说明，包括设计思路、接口定义、使用示例等。

## 模块列表

| 模块 | 路径 | 状态 | 说明文档 |
|------|------|------|----------|
| 数据采集 | `src/acquisition/` | ✅ 已完成 | [acquisition.md](acquisition.md) |
| 预处理 | `src/preprocessing/` | ✅ 已完成 | [preprocessing.md](preprocessing.md) |
| 特征提取 | `src/feature/` | ✅ 已完成 | [feature_time_domain.md](feature_time_domain.md) · [feature_freq_domain.md](feature_freq_domain.md) · [feature_time_freq.md](feature_time_freq.md) |
| 录制与标注 | `src/recording/` | ✅ 已完成 | [recording.md](recording.md) |
| 模型定义 | `src/models/` | ⏳ 未开始 | - |
| 训练 | `src/training/` | ⏳ 未开始 | - |
| 推理 | `src/inference/` | ⏳ 未开始 | - |
| 可视化 | `src/visualization/` | ✅ 已完成 | [visualization.md](visualization.md) |
| 工具 | `src/utils/` | ⏳ 未开始 | - |

## 文档模板

每个模块文档应包含：

### 1. 模块概述
- 功能描述
- 职责范围
- 依赖关系

### 2. 类与接口
- 类图
- 公共API列表
- 参数与返回值说明

### 3. 使用示例
- 典型使用场景
- 代码示例

### 4. 实现细节
- 关键算法
- 性能考虑
- 线程安全

### 5. 测试说明
- 测试覆盖范围
- 如何运行测试
