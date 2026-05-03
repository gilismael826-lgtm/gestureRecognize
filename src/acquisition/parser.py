"""HEX protocol parser for 8-channel sEMG armband data packets."""

from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass
class EMGDataPacket:
    """Single data packet containing EMG and IMU data.

    Packets arrive at 50 Hz, each containing 10 EMG frames (500 Hz effective)
    and 1 IMU frame (50 Hz).
    """

    timestamp: int
    acc: Tuple[int, int, int]
    gyro: Tuple[int, int, int]
    angle: Tuple[int, int, int]
    emg: List[List[int]]
    battery: int

    @property
    def emg_array(self) -> List[List[int]]:
        """10 EMG frames, each with 8 channel values."""
        return self.emg

    @property
    def imu_array(self) -> List[int]:
        """9-axis IMU data: AccX AccY AccZ GyroX GyroY GyroZ Pitch Roll Yaw."""
        return [
            self.acc[0], self.acc[1], self.acc[2],
            self.gyro[0], self.gyro[1], self.gyro[2],
            self.angle[0], self.angle[1], self.angle[2],
        ]


class EMGFrameParser:
    """Stateful parser for the 98-byte HEX frame protocol.

    Frame structure (98 bytes):
        Header(2) Len(1) Timestamp(4) Acc(3) Gyro(3) Angle(3)
        EMG×10×8(80) Battery(1) Tail(1)
    """

    FRAME_HEADER = b'\xAA\xAA'
    FRAME_TAIL = 0x55
    FRAME_LEN = 98

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed_data(self, data: bytes) -> List[EMGDataPacket]:
        """Feed raw bytes and return any complete packets parsed."""
        self._buffer.extend(data)
        packets: List[EMGDataPacket] = []

        while True:
            idx = self._buffer.find(self.FRAME_HEADER)
            if idx < 0:
                # Keep last byte if it could be the start of a header
                if self._buffer and self._buffer[-1] == self.FRAME_HEADER[0]:
                    del self._buffer[:-1]
                else:
                    self._buffer.clear()
                break
            if idx > 0:
                del self._buffer[:idx]

            if len(self._buffer) < self.FRAME_LEN:
                break

            if self._buffer[97] != self.FRAME_TAIL:
                del self._buffer[:2]
                continue

            try:
                packet = EMGDataPacket(
                    timestamp=int.from_bytes(self._buffer[3:7], 'big'),
                    acc=(self._buffer[7], self._buffer[8], self._buffer[9]),
                    gyro=(self._buffer[10], self._buffer[11], self._buffer[12]),
                    angle=(self._buffer[13], self._buffer[14], self._buffer[15]),
                    emg=[
                        [self._buffer[16 + f * 8 + c] for c in range(8)]
                        for f in range(10)
                    ],
                    battery=self._buffer[96],
                )
                packets.append(packet)
            except (IndexError, ValueError):
                pass

            del self._buffer[:self.FRAME_LEN]

        return packets

    def reset(self) -> None:
        """Reset parser state, discarding buffered data."""
        self._buffer.clear()
