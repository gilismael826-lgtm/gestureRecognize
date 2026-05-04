# 可视化模块 (visualization)

## 状态

✅ **已实现** - 2026-05-03（重构版）

基于 PyQt6 + pyqtgraph，50Hz QTimer 驱动刷新，`setData()` 更新曲线无对象重建开销。

## GUI 布局

```
┌──────────────────────────────────────────────────────────────────────┐
│ Row 1: [Scan] [COM▼] [115200▼] [Connect] [Disc.] ●Connected Batt:85% │ Pause Auto │ Filter Z-score Norm. │ Monitor │ Record Gestures │ [▼]
│ Row 2 (可折叠): EMG X: ━━●━━ 2.0  EMG Y: ━━●━━ 256  IMU X: ━━●━━ 2.0  IMU Y: ━━●━━ 256 │
├───────────────────────────┬──────────────────────────────────────────┤
│    EMG (8 channels)       │       IMU (9 channels)                   │
│  CH1 ────────────────    │  AccX  ────────────────                 │
│  CH2 ────────────────    │  AccY  ────────────────                 │
│  ...                     │  ...                                     │
│  CH8 ────────────────    │  Yaw   ────────────────                 │
└───────────────────────────┴──────────────────────────────────────────┘
```

- Row 1：单行紧凑工具栏，无 GroupBox 框体。`│` 分隔符划分功能区（串口 / 显示 / 处理 / 录制）
- Row 2：点击 `▼`/`▶` 按钮折叠/展开范围滑块面板。Filter | Z-score | Norm. 三按钮平级排列
- Record 按钮仅在串口连接后可用

## 信号流

```
ControlPanel → MainWindow → EMGPlotWidget / IMUPlotWidget / DataMonitorPanel
    ↓              ↑
    ├──→ EMGApplication.connect / disconnect
    ├──→ EMGApplication.set_filter_enabled / set_zscore_enabled / set_normalize_enabled
    └──→ Record 按钮（需连接后可用）
                            ↓
                   emg_updated / imu_updated / battery_updated / emg_packet / imu_packet
                            ↓
                       MainWindow / SessionController
```

## 模块接口

### MainWindow (`main_window.py`)

QMainWindow，中央控件 = ControlPanel + 左右分屏 Splitter。

**供 EMGApplication 调用的方法**：
- `update_emg_data(data: np.ndarray)`: 推送 EMG 缓冲 (1000, 8) 到波形
- `update_imu_data(data: np.ndarray)`: 推送 IMU 缓冲 (100, 9) 到波形
- `set_connection_status(connected: bool)`: 更新连接状态 UI
- `set_battery(level: int)`: 更新电量显示
- `set_ports(ports: List[str])`: 更新串口下拉列表

**内部信号转发**：
- `ControlPanel.pause_clicked` → EMG/IMU 波形暂停
- `ControlPanel.auto_scale_clicked` → EMG/IMU 波形自动缩放
- `ControlPanel.emg_x/y_changed` → `EMGPlotWidget.set_x/y_range`
- `ControlPanel.imu_x/y_changed` → `IMUPlotWidget.set_x/y_range`
- `ControlPanel.filter_toggled / zscore_toggled / normalize_toggled` → `EMGApplication.set_*_enabled()` + `_auto_adjust_emg_y()`

**Y轴自动调整**：`_auto_adjust_emg_y()` 根据当前激活的处理阶段设置 EMG Y 轴范围：
- Normalize ON → Y = ±1.0
- Z-score ON → Y = ±5.0
- 其他 → Y = ±256.0
- Normalize 和 Z-score 互斥，不可同时启用

同步更新 `_last_emg_y` 和控件滑块的显示值。

### EMGPlotWidget (`emg_plot.py`)

8通道 EMG 波形，垂直堆叠在 `GraphicsLayoutWidget` 中。

**方法**：
- `update_data(data: np.ndarray)`: `setData()` 更新 8 条曲线
- `set_x_range(seconds: float)`: 重设 X 轴时间窗
- `set_y_range(amplitude: float)`: 统一 Y 轴范围 [-amp, amp]
- `set_paused(paused: bool)`: 暂停/恢复刷新
- `auto_scale()`: 启用 Y 轴自动缩放

每通道独立颜色，X 轴仅在 CH8 显示标签，其余隐藏以减少视觉干扰。

### IMUPlotWidget (`imu_plot.py`)

9通道 IMU 波形，格式同 EMGPlotWidget。

通道分组配色：
- Acc×3：浅蓝
- Gyro×3：橙色
- Angle×3：紫色

### ControlPanel (`control_panel.py`)

控制面板，包含串口控制和波形参数调节。

**发射信号**：
| 信号 | 参数 | 说明 |
|------|------|------|
| `scan_clicked` | 无 | 触发异步扫描 |
| `connect_clicked` | port, baudrate | 请求连接 |
| `disconnect_clicked` | 无 | 请求断开 |
| `pause_clicked` | bool | 暂停/继续 |
| `auto_scale_toggled` | bool | 自动缩放开关 |
| `filter_toggled` | bool | 带通+陷波滤波开关 |
| `zscore_toggled` | bool | Z-score 标准化开关 |
| `normalize_toggled` | bool | Min-max 归一化开关 |
| `monitor_toggled` | bool | 数据监测窗口开关 |
| `emg_x_changed` | float | EMG X 轴秒数 |
| `emg_y_changed` | float | EMG Y 轴幅度 |
| `imu_x_changed` | float | IMU X 轴秒数 |
| `imu_y_changed` | float | IMU Y 轴幅度 |

**被调用的方法**：
- `set_ports(ports: List[str])`: 填充串口列表
- `set_connection_status(connected: bool)`: 更新按钮启用/禁用状态（Connect/Disc./Port/Baud/Record 联动）
- `set_battery(level: int)`: 更新电量标签
- `set_emg_y_value(value: float)`: 程序化设置 EMG Y 滑块值，不触发信号（通过 blockSignals）

**互斥逻辑**：Filter 前置，Z-score 和 Normalize 互斥，平级排列：
- 关闭 Filter → 自动关闭 Z-score、Normalize
- 开启 Z-score → 自动开启 Filter、关闭 Normalize
- 开启 Normalize → 自动开启 Filter、关闭 Z-score
- Filter | Z-score | Norm. 三按钮平级，不再显示 "→" 级联箭头

范围控件使用 QSlider + QSpinBox 联动，避免信号循环（blockSignals）。

### DataMonitorPanel (`data_monitor.py`)

独立窗口，实时显示 EMG (8ch) 和 IMU (9ch) 的 Mean / RMS / Peak 统计值。

**方法**：
- `update_data(data: np.ndarray)`: 从 EMG buffer (N, 8) 刷新 EMG 统计表
- `update_imu_data(data: np.ndarray)`: 从 IMU buffer (N, 9) 刷新 IMU 统计表

**UI 结构**：
- EMG 表：8 行 × 4 列（Ch, Mean, RMS, Peak）
- IMU 表：9 行（Acc×3 + Gyro×3 + Angle×3）× 4 列

**控制**：通过 ControlPanel 的 `[Monitor]` 按钮切换显示/隐藏，默认隐藏。窗口可独立拖拽、最小化。

## 实现细节

- 8+9 条曲线在初始化时一次性创建，运行时只调 `setData()` 更新顶点缓冲
- X 轴为 `np.linspace(0, seconds, samples)` 预计算数组
- 鼠标滚轮缩放、右键拖拽由 pyqtgraph 内置处理
- 暂停时 `setData()` 被跳过，但 QTimer 仍运行、deque 仍排空、缓冲仍写入——保证恢复时数据最新

## 测试说明

GUI 组件需要在桌面环境连接硬件后完整验证。非 UI 管线已通过 `tests/test_pipeline.py` 覆盖。
