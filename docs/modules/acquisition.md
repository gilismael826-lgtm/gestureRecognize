# 数据采集模块 (acquisition)

## 状态

✅ **已实现** - 2026-05-03（重构版）

Phase 1 重新开发，架构优化：独立读线程 + 环形缓冲 + QTimer 50Hz GUI 刷新，彻底解耦数据采集与界面。

## 架构设计

```
肌电臂环 → 蓝牙 SPP → Windows 虚拟 COM 口 → pyserial → 字节流解析

SerialManager(后台线程) → bytes → EMGFrameParser → EMGDataPacket
                                                       ↓
                                                deque (GIL安全)
                                                       ↓
                                          QTimer 50Hz → _flush()
                                                       ↓
                                emg_buffer (1000,8)    imu_buffer (100,9)
```

关键改进点：
1. 数据采集与 GUI 完全解耦，后台线程只负责读字节 + 解析
2. 使用 `collections.deque` 在线程间传递数据包（GIL 保证 append/popleft 原子性）
3. QTimer 在主线程定时排空 deque，更新环形缓冲，发射 Qt 信号

## 已验证的硬件协议

### 帧格式

| 字段 | 长度 | 说明 |
|------|------|------|
| 帧头 | 2字节 | `AA AA` |
| 长度帧 | 1字节 | `5F` (95，包含长度帧本身) |
| 时间戳 | 4字节 | 大端uint32 |
| 加速度 | 3字节 | AccX, AccY, AccZ |
| 陀螺仪 | 3字节 | GyroX, GyroY, GyroZ |
| 角度 | 3字节 | Pitch, Roll, Yaw |
| EMG数据 | 80字节 | 10帧 × 8通道 |
| 电池电量 | 1字节 | 0-100 |
| 帧尾 | 1字节 | `55` |
| **总计** | **98字节** | |

### 数据流

```
肌电臂环 → 蓝牙 SPP → Windows 虚拟 COM 口 → pyserial → 字节流解析
```

- 传输方式：蓝牙 SPP（Serial Port Profile），Windows 下映射为虚拟串口
- EMG采样率：500Hz（每包10帧 × 50包/秒）
- IMU采样率：50Hz（每包1帧 × 50包/秒）

## 模块接口

### EMGDataPacket (`parser.py`)

数据包 dataclass，包含一帧完整的 EMG 和 IMU 数据。

**属性**：
- `timestamp` (int): 时间戳（毫秒，uint32 big-endian）
- `acc` (Tuple[int, int, int]): 加速度 AccX, AccY, AccZ
- `gyro` (Tuple[int, int, int]): 陀螺仪 GyroX, GyroY, GyroZ
- `angle` (Tuple[int, int, int]): 姿态角 Pitch, Roll, Yaw
- `emg` (List[List[int]]): 10帧 × 8通道 EMG 数据
- `battery` (int): 电池电量 0-100
- `imu_array` (property) → List[int]: 9轴 IMU 展平为 [Acc×3, Gyro×3, Angle×3]

### EMGFrameParser (`parser.py`)

HEX 协议解析器，有状态流式解析。

**方法**：
- `feed_data(data: bytes) -> List[EMGDataPacket]`: 喂入原始字节，返回完整数据包列表
- `reset()`: 重置缓冲区

**解析逻辑**：
1. 查找帧头 `AA AA`，跳过前置垃圾字节
2. 等待缓冲区 ≥ 98 字节
3. 校验帧尾 `55`，不匹配则丢弃此帧头继续搜索
4. 解析负载（大端时间戳 + IMU + EMG + 电池）
5. 消费 98 字节，继续下一轮

### SerialManager (`serial_port.py`)

串口连接管理器，封装 pyserial。

**方法**：
- `scan_ports() -> List[str]`: 扫描可用串口列表（类方法）
- `connect(port: str, baudrate: int = 115200) -> bool`: 打开串口并启动后台读线程
- `disconnect()`: 停止线程，关闭串口
- `set_data_callback(callback: Callable[[bytes], None])`: 设置字节回调
- `is_connected` (property): 连接状态

**后台读线程**：
- daemon 线程，`_read_loop` 循环读取 `port.read()`
- 有数据即通过 callback 投递到上游
- 串口异常时自动休眠重试

### EMGApplication (`app.py`)

应用主类（QObject），串联采集与 GUI。

**信号**：
- `emg_updated(np.ndarray)`: EMG 缓冲 (1000, 8)，50Hz
- `imu_updated(np.ndarray)`: IMU 缓冲 (100, 9)，50Hz
- `connection_changed(bool)`: 连接状态变化
- `battery_updated(int)`: 电量更新

**方法**：
- `scan_ports() -> List[str]`: 同步扫描串口
- `scan_ports_async(callback)`: 异步扫描，完成后回调
- `connect(port, baudrate) -> bool`: 连接并启动 QTimer
- `disconnect()`: 断开并停止 QTimer

**内部管线**：
- `_on_raw_data(bytes)`: 后台线程调用 → parser.feed_data() → 追加到 deque
- `_flush()`: QTimer 调用 → 排空 deque → np.roll 更新缓冲 → emit 信号

## 测试覆盖

| 测试文件 | 覆盖范围 | 状态 |
|---------|---------|------|
| `tests/test_parser.py` | 单帧解析、多帧、逐字节喂入、垃圾跳过、坏尾帧、reset、imu_array | ✅ 7/7 |
| `tests/test_pipeline.py` | 缓冲写入、多帧滚动、溢出覆盖、信号发射 | ✅ 4/4 |
