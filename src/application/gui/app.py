"""Start the PeerLink desktop GUI."""

import sys

from PySide6.QtWidgets import QApplication, QDialog

from src.application.gui.backend import GuiChatApp, GuiFileTransfer
from src.application.gui.bridge import GuiBridge
from src.application.gui.main_window import MainWindow
from src.application.gui.startup_dialog import StartupDialog
from src.application.gui.validation import check_port_available, validate_name, validate_port
from src.utils.constants import TCP_PORT

STYLESHEET = """
QWidget { font-size: 10pt; }
QGroupBox { font-weight: bold; border: 1px solid #d0d4da; border-radius: 6px; margin-top: 10px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
QLabel#muted { color: #6b7079; font-size: 9pt; }
QLabel#errorText { color: #c01c28; }
QLabel#peerName { font-weight: bold; }
QLabel#peerState { color: #26a269; font-weight: bold; }
QLabel#peerDot[online="yes"] { color: #2ec27e; font-size: 14pt; }
QLabel#peerDot[online="no"] { color: #9a9996; font-size: 14pt; }
QFrame#requestBanner { background: #fff6d5; border: 1px solid #e5c454; border-radius: 6px; }
QPushButton { padding: 4px 10px; }
QPushButton#primaryButton, QPushButton#acceptButton { background: #1a5fb4; color: white; border: none; border-radius: 4px; padding: 5px 14px; }
QPushButton#primaryButton:disabled { background: #9fb7d6; }
QTextBrowser#chatView { background: #ffffff; }
"""


def create_backend(name, port, bridge, rendezvous_server=None):
    transfer = GuiFileTransfer(bridge)
    return GuiChatApp(name, port, bridge, transfer, rendezvous_server=rendezvous_server)


def run_gui(name=None, port=None, rendezvous_server=None):
    """Show the startup dialog (skipped when a valid name and port are given) and the main window."""
    qt_app = QApplication.instance() or QApplication(sys.argv)
    qt_app.setApplicationName("PeerLink")
    qt_app.setStyleSheet(STYLESHEET)
    bridge = GuiBridge()

    error_text = ""
    use_given = name is not None and port is not None
    backend = None
    while backend is None:
        if use_given:
            use_given = False
            name_ok, error_text = validate_name(name)
            port_ok = None
            if not error_text:
                port_ok, error_text = validate_port(str(port))
            if not error_text:
                error_text = check_port_available(port_ok) or ""
            if error_text:
                continue
            name, port = name_ok, port_ok
        else:
            dialog = StartupDialog(name or "", port or TCP_PORT, error_text or "", default_rendezvous=rendezvous_server or "")
            if dialog.exec() != QDialog.Accepted:
                return 0
            name, port = dialog.name, dialog.port
            rendezvous_server = dialog.rendezvous
        try:
            backend = create_backend(name, port, bridge, rendezvous_server=rendezvous_server)
        except OSError as e:
            error_text = "Could not start PeerLink on TCP port " + str(port) + ": " + str(e)

    window = MainWindow(backend, bridge)
    window.show()
    return qt_app.exec()
