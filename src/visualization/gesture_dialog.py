"""Dialog for adding, editing, and removing gesture definitions."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QFormLayout, QGroupBox, QMessageBox,
    QHeaderView,
)


class GestureDialog(QDialog):
    """Modal dialog to manage the gesture list.

    Shows a table of all gestures with Add / Edit / Delete buttons.
    Edit is done inline via a form below the table.
    """

    def __init__(self, gesture_manager, parent=None) -> None:
        super().__init__(parent)
        self._mgr = gesture_manager
        self.setWindowTitle("Manage Gestures")
        self.resize(500, 400)
        self._editing_id: int | None = None

        layout = QVBoxLayout(self)

        # Table
        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["ID", "Name", "Label", ""])
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        hdr = self._table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self._table)

        # Edit form
        form_group = QGroupBox("Add / Edit")
        form_layout = QFormLayout(form_group)
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("e.g. fist")
        self._label_edit = QLineEdit()
        self._label_edit.setPlaceholderText("e.g. 握拳")
        form_layout.addRow("Name:", self._name_edit)
        form_layout.addRow("Label:", self._label_edit)

        btn_row = QHBoxLayout()
        self._save_btn = QPushButton("Save")
        self._save_btn.clicked.connect(self._on_save)
        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self._clear_form)
        self._delete_btn = QPushButton("Delete")
        self._delete_btn.clicked.connect(self._on_delete)
        self._delete_btn.setVisible(False)
        btn_row.addWidget(self._save_btn)
        btn_row.addWidget(self._cancel_btn)
        btn_row.addWidget(self._delete_btn)
        btn_row.addStretch()
        form_layout.addRow(btn_row)
        layout.addWidget(form_group)

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        self._rebuild_table()

    def _rebuild_table(self) -> None:
        gestures = self._mgr.gestures
        self._table.setRowCount(len(gestures))
        for i, g in enumerate(gestures):
            self._table.setItem(i, 0, QTableWidgetItem(str(g["id"])))
            self._table.setItem(i, 1, QTableWidgetItem(g["name"]))
            self._table.setItem(i, 2, QTableWidgetItem(g["label"]))
            edit_btn = QPushButton("Edit")
            edit_btn.clicked.connect(lambda checked, idx=i: self._on_edit(idx))
            self._table.setCellWidget(i, 3, edit_btn)

    def _on_edit(self, row: int) -> None:
        g = self._mgr.gestures[row]
        self._editing_id = g["id"]
        self._name_edit.setText(g["name"])
        self._label_edit.setText(g["label"])
        self._delete_btn.setVisible(True)

    def _clear_form(self) -> None:
        self._editing_id = None
        self._name_edit.clear()
        self._label_edit.clear()
        self._delete_btn.setVisible(False)

    def _on_save(self) -> None:
        name = self._name_edit.text().strip()
        label = self._label_edit.text().strip()
        if not name or not label:
            QMessageBox.warning(self, "Validation", "Name and label are required.")
            return
        try:
            if self._editing_id is not None:
                self._mgr.update(self._editing_id, name, label)
            else:
                self._mgr.add(name, label)
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
            return
        self._clear_form()
        self._rebuild_table()

    def _on_delete(self) -> None:
        if self._editing_id is None:
            return
        g = self._mgr.get_by_id(self._editing_id)
        label = g["label"] if g else str(self._editing_id)
        ans = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete gesture '{label}'?\n\n"
            "Existing recording data for this gesture will not be deleted.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._mgr.remove(self._editing_id)
            self._clear_form()
            self._rebuild_table()
