"""Test EMGFrameParser with synthetic and edge-case byte streams."""

import sys
sys.path.insert(0, 'src')

from acquisition.parser import EMGFrameParser, EMGDataPacket


def build_packet(timestamp: int = 0, acc: tuple = (0, 0, 0),
                 gyro: tuple = (0, 0, 0), angle: tuple = (0, 0, 0),
                 emg_val: int = 0, battery: int = 100) -> bytes:
    """Build a 98-byte frame with controlled values."""
    buf = bytearray()
    buf.extend(b'\xAA\xAA')                          # header
    buf.append(95)                                    # length
    buf.extend(timestamp.to_bytes(4, 'big'))          # timestamp
    buf.extend([acc[0], acc[1], acc[2]])              # acc
    buf.extend([gyro[0], gyro[1], gyro[2]])          # gyro
    buf.extend([angle[0], angle[1], angle[2]])        # angle
    for _ in range(10):                               # EMG 10 frames × 8 ch
        buf.extend([emg_val] * 8)
    buf.append(battery)                               # battery
    buf.append(0x55)                                  # tail
    return bytes(buf)


def test_single_packet():
    parser = EMGFrameParser()
    raw = build_packet(timestamp=0x12345678, acc=(1, 2, 3), gyro=(4, 5, 6),
                       angle=(7, 8, 9), emg_val=42, battery=85)
    packets = parser.feed_data(raw)
    assert len(packets) == 1, f"Expected 1 packet, got {len(packets)}"
    p = packets[0]
    assert p.timestamp == 0x12345678, f"Timestamp mismatch: {p.timestamp:#x}"
    assert p.acc == (1, 2, 3), f"Acc mismatch: {p.acc}"
    assert p.gyro == (4, 5, 6), f"Gyro mismatch: {p.gyro}"
    assert p.angle == (7, 8, 9), f"Angle mismatch: {p.angle}"
    assert len(p.emg) == 10, f"EMG frames: {len(p.emg)}"
    assert all(ch == 42 for frame in p.emg for ch in frame), "EMG values mismatch"
    assert p.battery == 85, f"Battery mismatch: {p.battery}"
    print("[OK] test_single_packet passed")


def test_multiple_packets():
    parser = EMGFrameParser()
    raw = build_packet(timestamp=100) + build_packet(timestamp=200)
    packets = parser.feed_data(raw)
    assert len(packets) == 2
    assert packets[0].timestamp == 100
    assert packets[1].timestamp == 200
    print("[OK] test_multiple_packets passed")


def test_fragmented_feed():
    parser = EMGFrameParser()
    full = build_packet(timestamp=999)
    # Feed byte by byte
    packets = []
    for i in range(len(full)):
        result = parser.feed_data(full[i:i + 1])
        if result:
            packets.extend(result)
    assert len(packets) == 1
    assert packets[0].timestamp == 999
    print("[OK] test_fragmented_feed passed")


def test_garbage_skipped():
    parser = EMGFrameParser()
    raw = b'\x00\x01\x02' + build_packet(timestamp=42) + b'\xFF\xFE'
    packets = parser.feed_data(raw)
    assert len(packets) == 1
    assert packets[0].timestamp == 42
    print("[OK] test_garbage_skipped passed")


def test_bad_tail_skipped():
    parser = EMGFrameParser()
    raw = build_packet(timestamp=1)
    # Corrupt tail
    corrupted = bytearray(raw)
    corrupted[97] = 0x00
    packets = parser.feed_data(bytes(corrupted))
    assert len(packets) == 0, "Bad tail should be rejected"
    print("[OK] test_bad_tail_skipped passed")


def test_imu_array_property():
    p = EMGDataPacket(
        timestamp=0, acc=(1, 2, 3), gyro=(4, 5, 6),
        angle=(7, 8, 9), emg=[[0]*8]*10, battery=100,
    )
    assert p.imu_array == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    print("[OK] test_imu_array_property passed")


def test_reset():
    parser = EMGFrameParser()
    parser.feed_data(build_packet(timestamp=1)[:50])  # partial
    parser.reset()
    # Fresh parser should parse cleanly after reset
    packets = parser.feed_data(build_packet(timestamp=42))
    assert len(packets) == 1
    assert packets[0].timestamp == 42
    print("[OK] test_reset passed")


if __name__ == '__main__':
    test_single_packet()
    test_multiple_packets()
    test_fragmented_feed()
    test_garbage_skipped()
    test_bad_tail_skipped()
    test_imu_array_property()
    test_reset()
    print("\nAll parser tests passed.")
