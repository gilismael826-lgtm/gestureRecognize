"""Test the full data pipeline from parser through EMGApplication buffers."""

import sys
sys.path.insert(0, 'src')

import numpy as np

from acquisition.parser import EMGFrameParser
from app import EMGApplication


def build_packet(timestamp: int = 0, acc: tuple = (0, 0, 0),
                 gyro: tuple = (0, 0, 0), angle: tuple = (0, 0, 0),
                 emg_val: int = 0, battery: int = 100) -> bytes:
    buf = bytearray()
    buf.extend(b'\xAA\xAA')
    buf.append(95)
    buf.extend(timestamp.to_bytes(4, 'big'))
    buf.extend([acc[0], acc[1], acc[2]])
    buf.extend([gyro[0], gyro[1], gyro[2]])
    buf.extend([angle[0], angle[1], angle[2]])
    for _ in range(10):
        buf.extend([emg_val] * 8)
    buf.append(battery)
    buf.append(0x55)
    return bytes(buf)


def test_pipeline_basic():
    """Feed one packet and verify EMG/IMU buffers are updated."""
    app = EMGApplication(emg_window=1000, imu_window=100, refresh_interval=20)
    parser = EMGFrameParser()

    pkt = build_packet(timestamp=1, acc=(1, 2, 3), gyro=(4, 5, 6),
                       angle=(7, 8, 9), emg_val=10, battery=85)
    packets = parser.feed_data(pkt)
    for p in packets:
        app._pending.append(p)

    app._flush()

    assert app.emg_buffer[-10:, 0].sum() == 10 * 10  # 10 frames × value 10
    assert app.imu_buffer[-1, 0] == 1   # AccX
    assert app.imu_buffer[-1, 3] == 4   # GyroX
    assert app.imu_buffer[-1, 6] == 7   # Pitch
    print("[OK] test_pipeline_basic passed")


def test_pipeline_multiple_packets():
    """Feed 5 packets and verify buffer roll."""
    emg_window = 100
    app = EMGApplication(emg_window=emg_window, imu_window=10,
                         refresh_interval=20)
    parser = EMGFrameParser()

    for seq in range(5):
        pkt = build_packet(timestamp=seq, emg_val=seq + 1)
        for p in parser.feed_data(pkt):
            app._pending.append(p)

    app._flush()

    # 5 packets × 10 EMG frames = 50 frames appended, last 10 have value 5
    assert np.all(app.emg_buffer[-10:] == 5), "Last 10 EMG frames should be 5"
    print("[OK] test_pipeline_multiple_packets passed")


def test_pipeline_buffer_overflow():
    """Feed more frames than buffer size and verify roll."""
    emg_window = 100
    app = EMGApplication(emg_window=emg_window, imu_window=10,
                         refresh_interval=20)
    parser = EMGFrameParser()

    # Feed 20 packets = 200 EMG frames, buffer only holds 100
    for seq in range(20):
        pkt = build_packet(timestamp=seq, emg_val=seq)
        for p in parser.feed_data(pkt):
            app._pending.append(p)

    app._flush()

    # Oldest frames gone, newest from packet 19 (value=19)
    assert np.all(app.emg_buffer[-10:] == 19), "Last 10 frames should be from packet 19"
    print("[OK] test_pipeline_buffer_overflow passed")


def test_pipeline_signal_emission():
    """Verify that _flush emits the correct signals."""
    emg_data = []
    imu_data = []
    battery_data = []

    app = EMGApplication(emg_window=1000, imu_window=100, refresh_interval=20)
    app.emg_updated.connect(lambda d: emg_data.append(d.copy()))
    app.imu_updated.connect(lambda d: imu_data.append(d.copy()))
    app.battery_updated.connect(lambda b: battery_data.append(b))

    parser = EMGFrameParser()
    pkt = build_packet(emg_val=7, battery=42)
    for p in parser.feed_data(pkt):
        app._pending.append(p)

    app._flush()

    assert len(emg_data) == 1, f"Expected 1 EMG signal, got {len(emg_data)}"
    assert len(imu_data) == 1, f"Expected 1 IMU signal, got {len(imu_data)}"
    assert len(battery_data) == 1, f"Expected 1 battery signal, got {len(battery_data)}"
    assert battery_data[0] == 42
    print("[OK] test_pipeline_signal_emission passed")


def test_resize_emg_buffer_grow():
    """Expanding EMG buffer should zero-pad front, keep old data in tail."""
    app = EMGApplication(emg_window=1000, imu_window=100)
    # Fill buffer with value 5
    app.emg_buffer[:] = 5.0

    app.resize_emg_buffer(2500)  # 2s → 5s

    assert app.emg_buffer.shape == (2500, 8)
    assert np.all(app.emg_buffer[:1500] == 0.0), "Front should be zero-padded"
    assert np.all(app.emg_buffer[1500:] == 5.0), "Tail should keep old data"
    print("[OK] test_resize_emg_buffer_grow passed")


def test_resize_emg_buffer_shrink():
    """Shrinking EMG buffer should keep only the most recent samples."""
    app = EMGApplication(emg_window=1000, imu_window=100)
    # Mark each row with its index
    for i in range(1000):
        app.emg_buffer[i, 0] = float(i)

    app.resize_emg_buffer(250)  # 2s → 0.5s

    assert app.emg_buffer.shape == (250, 8)
    # Should keep indices 750..999
    assert app.emg_buffer[0, 0] == 750.0
    assert app.emg_buffer[-1, 0] == 999.0
    print("[OK] test_resize_emg_buffer_shrink passed")


def test_resize_imu_buffer_grow():
    app = EMGApplication(emg_window=1000, imu_window=100)
    app.imu_buffer[:] = 3.0

    app.resize_imu_buffer(200)  # 2s → 4s

    assert app.imu_buffer.shape == (200, 9)
    assert np.all(app.imu_buffer[:100] == 0.0)
    assert np.all(app.imu_buffer[100:] == 3.0)
    print("[OK] test_resize_imu_buffer_grow passed")


def test_resize_same_size():
    """Resizing to current size should be a no-op."""
    app = EMGApplication(emg_window=1000, imu_window=100)
    original = app.emg_buffer.copy()
    app.resize_emg_buffer(1000)
    assert app.emg_buffer is not original  # new array anyway
    assert np.array_equal(app.emg_buffer, original)
    print("[OK] test_resize_same_size passed")


if __name__ == '__main__':
    test_pipeline_basic()
    test_pipeline_multiple_packets()
    test_pipeline_buffer_overflow()
    test_pipeline_signal_emission()
    test_resize_emg_buffer_grow()
    test_resize_emg_buffer_shrink()
    test_resize_imu_buffer_grow()
    test_resize_same_size()
    print("\nAll pipeline tests passed.")
