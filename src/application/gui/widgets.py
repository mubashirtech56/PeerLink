"""Small reusable widgets for the PeerLink window."""

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QProgressBar,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)


class PeerRow(QWidget):
    """One discovered peer: status dot, name, address and a request button."""

    requestClicked = Signal(str)  # username

    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.username = info.get("username", "Unknown")
        self.online = True

        self.dot = QLabel("●")
        self.dot.setObjectName("peerDot")
        self.name_label = QLabel(self.username)
        self.name_label.setObjectName("peerName")
        self.addr_label = QLabel()
        self.addr_label.setObjectName("muted")
        self.state_label = QLabel()
        self.state_label.setObjectName("peerState")
        self.button = QPushButton("Request connection")
        self.button.clicked.connect(lambda: self.requestClicked.emit(self.username))

        text = QVBoxLayout()
        text.setSpacing(0)
        text.addWidget(self.name_label)
        text.addWidget(self.addr_label)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.addWidget(self.dot)
        layout.addLayout(text, 1)
        layout.addWidget(self.state_label)
        layout.addWidget(self.button)

        self.set_info(info)
        self.set_state(online=True, connected=False, requested=False)

    def set_info(self, info):
        self.addr_label.setText(str(info.get("ip", "?")) + ":" + str(info.get("tcp_port", "?")))

    def set_state(self, online, connected, requested):
        self.online = online
        self.dot.setProperty("online", "yes" if online else "no")
        self.dot.style().unpolish(self.dot)
        self.dot.style().polish(self.dot)
        self.dot.setToolTip("Online" if online else "Offline")
        if connected:
            self.state_label.setText("Connected")
            self.state_label.setVisible(True)
            self.button.setVisible(False)
        elif not online:
            self.state_label.setText("Offline")
            self.state_label.setVisible(True)
            self.button.setVisible(False)
        else:
            self.state_label.setVisible(False)
            self.button.setVisible(True)
            self.button.setEnabled(not requested)
            self.button.setText("Requested…" if requested else "Request connection")

    def state_text(self):
        """What the row currently shows (used by tests)."""
        if self.state_label.isVisibleTo(self):
            return self.state_label.text()
        return self.button.text()


class RequestBanner(QFrame):
    """Non-blocking banner listing incoming connection requests."""

    accepted = Signal(str)
    rejected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("requestBanner")
        self._rows = {}
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 6, 8, 6)
        self.setVisible(False)

    def add_request(self, username):
        if username in self._rows:
            return
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel("<b>" + _escape(username) + "</b> wants to connect")
        accept = QPushButton("Accept")
        accept.setObjectName("acceptButton")
        reject = QPushButton("Reject")
        accept.clicked.connect(lambda: self._answer(username, True))
        reject.clicked.connect(lambda: self._answer(username, False))
        layout.addWidget(label, 1)
        layout.addWidget(accept)
        layout.addWidget(reject)
        self._layout.addWidget(row)
        self._rows[username] = (row, accept, reject)
        self.setVisible(True)

    def remove_request(self, username):
        entry = self._rows.pop(username, None)
        if entry is not None:
            entry[0].setParent(None)
            entry[0].deleteLater()
        self.setVisible(len(self._rows) > 0)

    def usernames(self):
        return list(self._rows.keys())

    def buttons_for(self, username):
        """(accept_button, reject_button) for a request (used by tests)."""
        entry = self._rows[username]
        return entry[1], entry[2]

    def _answer(self, username, accept):
        self.remove_request(username)
        if accept:
            self.accepted.emit(username)
        else:
            self.rejected.emit(username)


class ChatInput(QPlainTextEdit):
    """Message box: Enter sends, Shift+Enter inserts a new line."""

    submitted = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("Type a message…  (Enter to send, Shift+Enter for a new line)")
        self.setFixedHeight(70)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not (event.modifiers() & Qt.ShiftModifier):
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class TransferTable(QTableWidget):
    """Transfers list: file, direction, peer, progress bar, status and an action button."""

    openFolderClicked = Signal(str)  # saved file path

    COL_FILE, COL_DIRECTION, COL_PEER, COL_PROGRESS, COL_STATUS, COL_ACTION = range(6)

    def __init__(self, parent=None):
        super().__init__(0, 6, parent)
        self.setHorizontalHeaderLabels(["File", "Direction", "Peer", "Progress", "Status", ""])
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setSelectionMode(QTableWidget.NoSelection)
        header = self.horizontalHeader()
        header.setSectionResizeMode(self.COL_STATUS, QHeaderView.Stretch)
        for col in (self.COL_FILE, self.COL_DIRECTION, self.COL_PEER):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.COL_PROGRESS, QHeaderView.Fixed)
        header.setSectionResizeMode(self.COL_ACTION, QHeaderView.Fixed)
        self.setColumnWidth(self.COL_PROGRESS, 110)
        self.setColumnWidth(self.COL_ACTION, 100)
        self.setWordWrap(False)
        self._rows = {}  # transfer_id -> dict with row widgets and state

    def add_transfer(self, transfer_id, filename, direction, peer):
        if transfer_id in self._rows:
            return
        row = self.rowCount()
        self.insertRow(row)
        self.setItem(row, self.COL_FILE, QTableWidgetItem(filename))
        arrow = "↑ Sending" if direction == "sending" else "↓ Receiving"
        self.setItem(row, self.COL_DIRECTION, QTableWidgetItem(arrow))
        self.setItem(row, self.COL_PEER, QTableWidgetItem(peer))
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        self.setCellWidget(row, self.COL_PROGRESS, bar)
        status = QTableWidgetItem("Starting…")
        self.setItem(row, self.COL_STATUS, status)
        self._rows[transfer_id] = {"row": row, "bar": bar, "status": status, "peer": peer,
                                   "direction": direction, "done": False, "path": ""}
        self.scrollToBottom()

    def set_status(self, transfer_id, text):
        entry = self._rows.get(transfer_id)
        if entry is not None and not entry["done"]:
            entry["status"].setText(text)
            entry["status"].setToolTip(text)

    def set_progress(self, transfer_id, percent):
        entry = self._rows.get(transfer_id)
        if entry is not None:
            entry["bar"].setValue(max(0, min(100, percent)))

    def finish(self, transfer_id, text, path):
        entry = self._rows.get(transfer_id)
        if entry is None:
            return
        entry["done"] = True
        entry["status"].setText(text)
        entry["status"].setForeground(Qt.darkGreen)
        entry["bar"].setValue(100)
        entry["status"].setToolTip(text)
        if path:
            entry["path"] = path
            # short form in the row (folder\file), full path in the tooltip
            short = os.path.join(os.path.basename(os.path.dirname(path)), os.path.basename(path))
            entry["status"].setText(text + " · " + short)
            entry["status"].setToolTip(text + "\nSaved to: " + path)
            button = QPushButton("Open folder")
            button.clicked.connect(lambda: self.openFolderClicked.emit(path))
            self.setCellWidget(entry["row"], self.COL_ACTION, button)

    def fail(self, transfer_id, reason):
        entry = self._rows.get(transfer_id)
        if entry is None:
            return
        entry["done"] = True
        entry["status"].setText("Failed: " + reason)
        entry["status"].setToolTip(reason)
        entry["status"].setForeground(Qt.darkRed)

    def fail_unfinished(self, peer, direction, reason):
        for transfer_id, entry in self._rows.items():
            if entry["peer"] == peer and entry["direction"] == direction and not entry["done"]:
                self.fail(transfer_id, reason)

    # read helpers (used by tests)
    def status_of(self, transfer_id):
        return self._rows[transfer_id]["status"].text()

    def progress_of(self, transfer_id):
        return self._rows[transfer_id]["bar"].value()

    def has_open_button(self, transfer_id):
        return self.cellWidget(self._rows[transfer_id]["row"], self.COL_ACTION) is not None


def _escape(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))
