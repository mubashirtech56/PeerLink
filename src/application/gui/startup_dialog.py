"""Startup dialog: display name and TCP port."""

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout,
)

from src.application.gui.validation import check_port_available, validate_name, validate_port


class StartupDialog(QDialog):
    def __init__(self, default_name="", default_port=5000, error_text="",
                 port_checker=check_port_available, default_rendezvous="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Start PeerLink")
        self.port_checker = port_checker
        self.name = None
        self.port = None
        self.rendezvous = None

        intro = QLabel("Choose how other peers will see you and which TCP port to listen on.")
        intro.setWordWrap(True)
        self.name_edit = QLineEdit(default_name)
        self.name_edit.setPlaceholderText("e.g. Hamza")
        self.port_edit = QLineEdit(str(default_port))
        self.rendezvous_edit = QLineEdit(default_rendezvous or "")
        self.rendezvous_edit.setPlaceholderText("optional, e.g. 192.168.1.100:5004")
        self.error_label = QLabel(error_text)
        self.error_label.setObjectName("errorText")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(error_text != "")

        form = QFormLayout()
        form.addRow("Display name:", self.name_edit)
        form.addRow("TCP port:", self.port_edit)
        form.addRow("Rendezvous server:", self.rendezvous_edit)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Start")
        self.buttons.accepted.connect(self.try_accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(self.error_label)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(360)

    def show_error(self, text):
        self.error_label.setText(text)
        self.error_label.setVisible(True)

    def try_accept(self):
        name, error = validate_name(self.name_edit.text())
        if error:
            self.show_error(error)
            self.name_edit.setFocus()
            return False
        port, error = validate_port(self.port_edit.text())
        if error:
            self.show_error(error)
            self.port_edit.setFocus()
            return False
        error = self.port_checker(port) if self.port_checker else None
        if error:
            self.show_error(error)
            self.port_edit.setFocus()
            return False
        self.name = name
        self.port = port
        r = self.rendezvous_edit.text().strip()
        self.rendezvous = r if r else None
        self.accept()
        return True
