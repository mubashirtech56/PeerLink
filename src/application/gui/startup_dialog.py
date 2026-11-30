"""Startup dialog: display name, TCP port, and rendezvous server."""

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QVBoxLayout, QWidget,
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

        # --- Name field ---
        self.name_edit = QLineEdit(default_name)
        self.name_edit.setPlaceholderText("e.g. Hamza")

        # --- Port field ---
        self.port_edit = QLineEdit(str(default_port))

        # --- Rendezvous field + Detect button ---
        self.rendezvous_edit = QLineEdit(default_rendezvous or "")
        self.rendezvous_edit.setPlaceholderText("e.g. 100.120.237.119:5004")

        self.detect_button = QPushButton("Detect My IP")
        self.detect_button.setToolTip("Auto-detect your local IP and fill the rendezvous address")
        self.detect_button.setMaximumWidth(120)
        self.detect_button.clicked.connect(self._detect_local_rendezvous)

        rendezvous_wrapper = QWidget()
        wrapper_layout = QHBoxLayout()
        wrapper_layout.setContentsMargins(0, 0, 0, 0)
        wrapper_layout.addWidget(self.rendezvous_edit, stretch=1)
        wrapper_layout.addWidget(self.detect_button)
        rendezvous_wrapper.setLayout(wrapper_layout)

        # --- Error label ---
        self.error_label = QLabel(error_text)
        self.error_label.setObjectName("errorText")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(error_text != "")

        # --- Form layout ---
        form = QFormLayout()
        form.addRow("Display name:", self.name_edit)
        form.addRow("TCP port:", self.port_edit)
        form.addRow("Rendezvous server:", rendezvous_wrapper)

        # --- Buttons ---
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Start")
        self.buttons.accepted.connect(self.try_accept)
        self.buttons.rejected.connect(self.reject)

        # --- Main layout ---
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(self.error_label)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(400)

    # ------------------------------------------------------------------ #
    # Detect local IP
    # ------------------------------------------------------------------ #
    def _detect_local_rendezvous(self):
        """Auto-detect the machine's primary IPv4 address and fill the rendezvous field."""
        try:
            import socket
            # Dummy UDP connect to discover the outward-facing IP (no data sent).
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            self.rendezvous_edit.setText(f"{local_ip}:5004")
        except Exception as e:
            self.show_error(f"Failed to detect local IP: {e}")

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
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
