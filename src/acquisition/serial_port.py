"""Serial port manager for Bluetooth SPP (virtual COM port) communication."""

import threading
import time
from typing import Callable, List, Optional

import serial
import serial.tools.list_ports


class SerialManager:
    """Manages serial port connection with background read thread.

    The armband uses Bluetooth SPP, which appears as a standard COM port.
    """

    DEFAULT_BAUDRATE = 115200
    READ_TIMEOUT = 0.1

    def __init__(self) -> None:
        self._port: Optional[serial.Serial] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._callback: Optional[Callable[[bytes], None]] = None
        self._lock = threading.Lock()
        self._packet_count = 0
        self._last_rate_time = time.monotonic()
        self._current_rate = 0.0

    # ---- public API ----

    @staticmethod
    def scan_ports() -> List[str]:
        """Return list of available serial port names."""
        ports = serial.tools.list_ports.comports()
        return [p.device for p in sorted(ports)]

    def connect(self, port: str, baudrate: int = DEFAULT_BAUDRATE) -> bool:
        """Open the serial port and start the background read thread."""
        with self._lock:
            if self._running:
                return False
            try:
                self._port = serial.Serial(
                    port=port,
                    baudrate=baudrate,
                    timeout=self.READ_TIMEOUT,
                )
            except serial.SerialException:
                return False

            self._running = True
            self._packet_count = 0
            self._last_rate_time = time.monotonic()
            self._current_rate = 0.0

            self._thread = threading.Thread(
                target=self._read_loop,
                daemon=True,
            )
            self._thread.start()
        return True

    def disconnect(self) -> None:
        """Close the serial port and stop the background thread."""
        with self._lock:
            self._running = False
        # Wait for thread to exit
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        with self._lock:
            if self._port is not None and self._port.is_open:
                try:
                    self._port.close()
                except serial.SerialException:
                    pass
            self._port = None

    def set_data_callback(self, callback: Optional[Callable[[bytes], None]]) -> None:
        """Register a callback for raw bytes received from the serial port."""
        self._callback = callback

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return self._running and self._port is not None and self._port.is_open

    @property
    def packet_rate(self) -> float:
        """Estimated packets per second, updated in the read thread."""
        return self._current_rate

    # ---- internals ----

    def _read_loop(self) -> None:
        """Run in background thread: read and dispatch raw bytes."""
        buf = bytearray()
        buffer = self._port
        while True:
            with self._lock:
                if not self._running:
                    break
                port = self._port

            try:
                if port is None or not port.is_open:
                    time.sleep(0.01)
                    continue

                # Read whatever is available
                waiting = port.in_waiting
                if waiting == 0:
                    # Use a small time.sleep or rely on read timeout
                    chunk = port.read(1)
                    if not chunk:
                        continue
                else:
                    chunk = port.read(waiting)

                if chunk:
                    cb = self._callback
                    if cb is not None:
                        cb(chunk)

            except (serial.SerialException, OSError):
                time.sleep(0.01)
