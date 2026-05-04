# recording — 数据录制与标注模块

## 概述

通过 ControlPanel 的 `[Record]` / `[Gestures]` 按钮或菜单栏 `Recording` 入口，弹出独立对话框完成手势管理和录制配置。录制会话是独立的引导式大窗口，配置协议 → 引导执行手势 → 连续录制 → 自动生成样本索引标注。

一次会话保存为 3 个文件：

```
data/raw/20260504_153000_fist/
  emg.json        # [{"t": 0.0, "ch": [v1..v8]}, ...]  — 每帧自带时间戳
  imu.json        # [{"t": 0.0, "acc": [...], "gyro": [...], "angle": [...]}, ...]
  session.json    # 标注 + 起始时间 + 会话元数据
```

只存原始信号，预处理在训练阶段决定，数据可复用。

## 模块结构

| 模块 | 说明 |
|------|------|
| `gesture_manager.py` | 手势 CRUD + `config/gestures.json` 持久化 |
| `session_protocol.py` | 录制协议定义 + 试次队列生成 |
| `session_controller.py` | 录制状态机 (QObject)，驱动引导式录制 |
| `recorder.py` | 数据缓冲 + 时间戳记录 + 存盘 JSON + `session.json` |

### GUI 组件

| 组件 | 类型 | 说明 |
|------|------|------|
| `visualization.recording_panel.py` | QDialog | 录制协议配置对话框（手势勾选、时长、次数），点击 Record 弹出 |
| `visualization.session_dialog.py` | QDialog | 引导式录制大窗口（手势提示、进度条），Start Session 后弹出 |
| `visualization.gesture_dialog.py` | QDialog | 手势增删改对话框，点击 Gestures 弹出 |

入口：
- ControlPanel Waveform 行的 `[Record]` 和 `[Gestures]` 按钮
- 菜单栏 `Recording → Start Session...` / `Manage Gestures...`
- 两者触发同一个对话框

## 核心类

### GestureManager

```python
from recording.gesture_manager import GestureManager

mgr = GestureManager("config/gestures.json")  # 首次自动创建 7 个默认手势
mgr.gestures          # → list[dict]  只读副本
mgr.add("fist", "握拳")
mgr.update(729094268, "fist", "握拳改")
mgr.remove(729094268)
mgr.get_by_name("fist")
mgr.gestures_changed  # pyqtSignal, 手势变更时发射
```

### SessionProtocol

```python
from recording.session_protocol import SessionProtocol

proto = SessionProtocol(
    gestures=mgr.gestures,
    duration_per_trial=3.0,      # 每试次时长 (s)
    rest_interval=2.0,           # 试次间休息 (s)
    trials_per_gesture=10,       # 每手势试次数
    initial_rest=2.0,            # 首个手势前休息 (s)
)
queue = proto.build_queue()      # → list[TrialStep]
proto.total_duration             # → 预估总时长 (s)
proto.total_active_trials        # → 活跃试次总数
```

### SessionController

```python
from recording.session_controller import SessionController

ctrl = SessionController()
ctrl.set_save_dir("data/raw")
ctrl.set_prompt_duration(1.0)    # 每个 active 前的提示时长

ctrl.start(protocol)             # 开始会话，进入 countdown
ctrl.feed_emg(data)              # 逐包 EMG (10, 8) — 来自 app.emg_packet
ctrl.feed_imu(data)              # 逐包 IMU (9,)   — 来自 app.imu_packet
ctrl.stop()                      # 取消（数据丢弃）
ctrl.finish()                    # 正常结束（自动调用）

# 信号
ctrl.state_changed       # pyqtSignal(str)
ctrl.countdown_tick      # pyqtSignal(int)  3,2,1
ctrl.step_changed        # pyqtSignal(dict)
ctrl.progress_updated    # pyqtSignal(float, float)
ctrl.session_finished    # pyqtSignal(str)  save_dir
ctrl.session_error       # pyqtSignal(str)
```

### GestureRecorder

```python
from recording.recorder import GestureRecorder

rec = GestureRecorder("data/raw", "20260504_153000_fist")
rec.set_gesture_names(["rest", "fist", "open"])
rec.feed_emg(data)               # 累積 EMG
rec.feed_imu(data)               # 累積 IMU
rec.add_segment(start, end, gid, name, phase)  # 增量标注
rec.emg_total_samples            # → int
rec.finish()                     # 存盘，返回路径
rec.discard()                    # 丢弃
```

## 状态机

```
IDLE → COUNTDOWN (3s) → 循环 {
    PROMPT (1s, 显示手势名) → RECORDING → RESTING → ...
} → DONE → save
```

每个 phase 切换时记录 `emg_total_samples` 作为 segment 边界。

## emg.json 格式

```json
[
  {"t": 0.0,   "ch": [120, 95, 88, 210, 75, 60, 150, 100]},
  {"t": 0.002, "ch": [118, 97, 90, 208, 73, 62, 148, 102]},
  ...
]
```

每帧一个对象：`t` 为相对会话开始的秒数（EMG 500Hz，帧间隔 2ms），`ch` 为 8 通道原始值。

## imu.json 格式

```json
[
  {"t": 0.0,  "acc": [0, 0, 16384], "gyro": [0, 0, 0], "angle": [0, 0, 0]},
  {"t": 0.02, "acc": [10, -5, 16390], "gyro": [1, 0, -1], "angle": [0, 1, 0]},
  ...
]
```

每包一个对象：`t` 为相对秒数（IMU 50Hz，包间隔 20ms），`acc`/`gyro`/`angle` 各 3 轴原始值。

## session.json 格式

```json
{
  "session_id": "20260504_153000",
  "created": "2026-05-04T15:30:00",
  "start_unix": 1714834200.123,
  "duration_s": 18.5,
  "emg_rate": 500,
  "imu_rate": 50,
  "emg_total_samples": 9000,
  "imu_total_packets": 900,
  "gestures_used": ["rest", "fist"],
  "segments": [
    {
      "start_sample": 0, "end_sample": 1500,
      "start_time": 0.0, "end_time": 3.0,
      "gesture_id": 4245955024, "gesture_name": "rest", "phase": "rest"
    },
    {
      "start_sample": 1500, "end_sample": 3000,
      "start_time": 3.0, "end_time": 6.0,
      "gesture_id": 729094268, "gesture_name": "fist", "phase": "active"
    }
  ]
}
```

- `start_unix`：会话开始的绝对时间（`time.time()`），用于参考
- `duration_s`：会话总时长
- `segments[].start_time / end_time`：段起止相对秒数
- 每帧精确时间戳见 `emg.json` / `imu.json` 中的 `t` 字段
- 手势 ID 由名称的 CRC32 哈希生成（`gesture_id = zlib.crc32(name) & 0xFFFFFFFF`），跨平台一致

训练时按 `phase == "active"` 过滤，用 `start_sample` / `end_sample` 从 `emg.json` 切片。

## 测试

```bash
python tests/test_recording.py
```

14 个测试覆盖：手势 CRUD、队列生成、数据存储/丢弃、状态机驱动。
