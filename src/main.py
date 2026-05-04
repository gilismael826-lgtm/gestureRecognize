"""Entry point for the sEMG gesture recognition application."""

import sys

from PyQt6.QtWidgets import QApplication

from app import EMGApplication
from dataset.pipeline import DataPipeline
from recording.gesture_manager import GestureManager
from recording.session_controller import SessionController
from visualization.main_window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("sEMG Gesture Recognition")

    emg_app = EMGApplication()
    gesture_mgr = GestureManager()
    session_ctrl = SessionController()
    pipeline = DataPipeline()

    window = MainWindow()
    window.set_emg_app(emg_app)
    window.set_recording(gesture_mgr, session_ctrl)
    window.set_dataset(pipeline)

    # ---- Wire application → GUI ----

    emg_app.emg_updated.connect(window.update_emg_data)
    emg_app.imu_updated.connect(window.update_imu_data)
    emg_app.connection_changed.connect(window.set_connection_status)
    emg_app.battery_updated.connect(window.set_battery)

    # ---- Wire control panel → application ----

    cp = window.control_panel
    cp.scan_clicked.connect(lambda: emg_app.scan_ports_async(window.set_ports))
    cp.connect_clicked.connect(emg_app.connect)
    cp.disconnect_clicked.connect(emg_app.disconnect)
    cp.filter_toggled.connect(emg_app.set_filter_enabled)
    cp.zscore_toggled.connect(emg_app.set_zscore_enabled)
    cp.normalize_toggled.connect(emg_app.set_normalize_enabled)

    # ---- Wire recording data feeds ----

    emg_app.emg_packet.connect(session_ctrl.feed_emg)
    emg_app.imu_packet.connect(session_ctrl.feed_imu)

    # ---- Init ----

    window.set_ports(emg_app.scan_ports())
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
