# CLAUDE.md

## Project overview

Real-time hand gesture recognition system using an 8-channel sEMG armband with 6-axis IMU. Data is streamed via Bluetooth SPP (Serial Port Profile, mapped as a virtual COM port) at 50 packets/s, each containing 10 EMG frames (500 Hz effective) and 1 IMU frame (50 Hz). Communication uses pyserial over the virtual COM port — no native BLE stack is involved. Deep learning will use a 1D-CNN + LSTM architecture; the GUI is built with PyQt6 + pyqtgraph.

## Commands

```bash
# Run the GUI application
python src/main.py

# Run parser unit tests (no hardware needed)
python tests/test_parser.py

# Run pipeline integration tests (no hardware needed)
python tests/test_pipeline.py

# Run preprocessing tests (no hardware needed)
python tests/test_preprocessing.py
```

No formatter, linter, or test runner is configured yet — do not run `pytest`, `ruff`, `black`, or similar unless the user has set them up first.

## Architecture

```
src/
  app.py              # EMGApplication: wires SerialManager → GUI (QTimer at 50 Hz)
  main.py             # Entry point
  acquisition/
    __init__.py
    serial_port.py    # SerialManager: pyserial over Bluetooth SPP virtual COM port, background read thread
    parser.py         # EMGFrameParser + EMGDataPacket dataclass — HEX protocol parsing
  preprocessing/
    __init__.py
    filter.py         # EMGFilter: Butterworth bandpass 20-200Hz + notch 50Hz (SOS), segmented filtering
    standardization.py # SlidingStandardizer: per-channel sliding Z-score (α=0.001)
    normalization.py   # MinMaxNormalizer: per-channel min-max scaling to [0,1] (α=0.01)
  visualization/
    __init__.py
    main_window.py    # MainWindow: QMainWindow with EMG left / IMU right splitter, status bar
    emg_plot.py       # EMGPlotWidget: 8-channel rolling buffer display (pyqtgraph)
    imu_plot.py       # IMUPlotWidget: 9-channel rolling buffer (Acc×3, Gyro×3, Angle×3)
    control_panel.py  # ControlPanel: serial port scan/connect, range sliders, pause/autoscale, Filter/Normalize/Monitor
    data_monitor.py   # DataMonitorPanel: standalone window with EMG+IMU per-channel Mean/RMS/Peak tables
config/
  acquisition.yaml    # Hardware parameters (sample rates, buffer sizes, protocol)
tests/
  3 test scripts      # test_parser.py (7 cases) + test_pipeline.py (8 cases) + test_preprocessing.py (8 cases)
docs/
  dev_logs/           # Phase-by-phase development journals
  modules/            # Per-module API docs
```

### Data flow

```
Armband → Bluetooth SPP → Windows virtual COM port → SerialManager._read_loop (background thread)
  → EMGFrameParser.feed_data(bytes) → List[EMGDataPacket]
  → EMGApplication._on_raw_data → deque.append (GIL-safe, cross-thread)
  → QTimer 50 Hz → EMGApplication._flush → deque.popleft → [filter?] → [zscore?] → [normalize?] → np.roll buffers
  → emg_updated / imu_updated signals → MainWindow → EMGPlotWidget / IMUPlotWidget / DataMonitorPanel
```

### HEX packet structure (98 bytes total)

Header `0xAA 0xAA` | Len(1) | Timestamp(4, big-endian) | Acc(3) | Gyro(3) | Angle(3) | EMG×10 frames×8 ch | Battery(1) | Tail `0x55`

### Key patterns

- **Threading**: SerialManager runs a daemon read thread; GUI callbacks fire from the main thread via QTimer. `app.py` uses `threading.Thread` for port scanning to avoid blocking the UI.
- **Circular buffers**: EMGPlotWidget and IMUPlotWidget use `np.roll` on fixed-size numpy arrays for lock-free rolling display.
- **Signal/slot chain**: ControlPanel emits → MainWindow forwards → plot widgets consume. `EMGApplication` owns the wiring.
- **Single transport**: Only `SerialManager` (pyserial over Bluetooth SPP virtual COM port) is needed. The armband uses Bluetooth SPP, which appears as a standard COM port — no native BLE stack required.
- **Cross-thread handoff**: Serial thread appends `EMGDataPacket` to a `collections.deque`; main-thread QTimer drain empties it via `popleft`. This is GIL-safe — no locks, no queues, minimal contention.
- **Signal-driven GUI**: `EMGApplication` emits numpy buffer snapshots via Qt signals; `MainWindow` routes them to plot widgets. Control signals flow the opposite direction: `ControlPanel` → `MainWindow` → `EMGApplication`.

## Code style

- Python 3.10+, PEP 8, snake_case files/functions, PascalCase classes
- Type annotations on function signatures
- Google-style docstrings on public APIs
- No hardcoded paths or secrets
- Commit messages in Chinese, format: `[module] description`
- Git branch: `main` for stable, `feature/xxx` for features

## Project rules

Full rules are in `.trae/rules/project_rules.md` — always read it before starting development work. Key constraints:

- **Task confirmation (第十二条)**: Before any filesystem or code change, present the plan (what, why, steps, expected result, affected files) and wait for explicit user confirmation ("确认", "开始", "执行"). Exceptions: read-only queries, sub-steps of an already-confirmed plan.
- **Documentation sync (第十一条)**: When code changes, update corresponding docs in `docs/modules/` and `docs/dev_logs/` in the same commit.
- **Phased development (第八条)**: 6 phases — Phase 1 (acquisition + visualization) ✅, Phase 2 (signal preprocessing) ✅, Phase 3 (feature engineering), Phase 4 (recording + labeling), Phase 5 (model training), Phase 6 (real-time inference + GUI integration).
