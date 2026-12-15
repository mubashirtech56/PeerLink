"""PeerLink main window.

Threading rules used here:
- Only the UI thread touches widgets.
- Network actions run as Job objects on QThreadPools (general pool, plus a
  single-thread pool for file sends because FileTransfer handles one send at a time).
- Backend events arrive as GuiBridge signals (queued onto the UI thread).
- A 1-second QTimer polls cheap backend state (discovered peers, accepted
  peers) and turns the differences into bridge signals.
"""

import html
import os
import time

from PySide6.QtCore import QThreadPool, QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from src.application.gui.backend import Job, RECEIVING
from src.application.gui.widgets import ChatInput, PeerRow, RequestBanner, TransferTable

OFFLINE_REMOVE_SECONDS = 30
SHUTDOWN_WAIT_MS = 8000


class MainWindow(QMainWindow):
    def __init__(self, app, bridge, poll_interval_ms=1000, parent=None):
        super().__init__(parent)
        self.app = app
        self.bridge = bridge
        self._closed = False

        self.pool = QThreadPool(self)
        self.file_pool = QThreadPool(self)
        self.file_pool.setMaxThreadCount(1)

        self._peers = {}               # peer_id -> {"info", "online", "offline_since", "item", "row"}
        self._known_online = set()     # peer_ids seen by the last poll
        self._known_connected = set()  # usernames seen by the last poll
        self._connected = set()        # usernames currently connected (drives the UI)
        self._requested = set()        # usernames we sent a request to and are waiting on

        self.setWindowTitle("PeerLink – " + app.name)
        self.resize(1100, 700)
        self._build_ui()
        self._connect_signals()
        self._update_send_state()
        self._update_status()
        self.add_system_line("You are " + app.name + ", listening on TCP port " + str(app.port) +
                             ". Peers on the same network appear on the left.")

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll_backend)
        if poll_interval_ms > 0:
            self.poll_timer.start(poll_interval_ms)
            QTimer.singleShot(0, self.poll_backend)

    # ---------------- layout ----------------

    def _build_ui(self):
        # left: discovered peers
        self.peer_list = QListWidget()
        self.peer_list.setObjectName("peerList")
        self.peer_list.setSelectionMode(QListWidget.NoSelection)
        self.no_peers_label = QLabel("Searching the local network…\nOther PeerLink users will appear here.")
        self.no_peers_label.setObjectName("muted")
        self.no_peers_label.setAlignment(Qt.AlignCenter)
        self.no_peers_label.setWordWrap(True)
        peers_box = QGroupBox("Peers on the network")
        peers_layout = QVBoxLayout(peers_box)
        peers_layout.addWidget(self.no_peers_label)
        peers_layout.addWidget(self.peer_list, 1)

        # centre: requests banner, chat history, input
        self.request_banner = RequestBanner()
        self.chat_view = QTextBrowser()
        self.chat_view.setObjectName("chatView")
        self.chat_view.setOpenExternalLinks(False)
        self.chat_view.document().setDefaultStyleSheet(
            ".time { color: #8a8f98; }"
            ".me { color: #1a5fb4; font-weight: bold; }"
            ".peer { color: #26a269; font-weight: bold; }"
            ".system { color: #77767b; font-style: italic; }"
            ".error { color: #c01c28; }")
        self.chat_input = ChatInput()
        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("primaryButton")
        self.send_hint = QLabel()
        self.send_hint.setObjectName("muted")
        input_row = QHBoxLayout()
        input_row.addWidget(self.chat_input, 1)
        input_row.addWidget(self.send_button)
        chat_box = QGroupBox("Chat")
        chat_layout = QVBoxLayout(chat_box)
        chat_layout.addWidget(self.request_banner)
        chat_layout.addWidget(self.chat_view, 1)
        chat_layout.addLayout(input_row)
        chat_layout.addWidget(self.send_hint)

        # bottom: transfers
        self.send_file_button = QPushButton("Send file…")
        self.transfer_table = TransferTable()
        transfer_box = QGroupBox("File transfers")
        transfer_layout = QVBoxLayout(transfer_box)
        top = QHBoxLayout()
        top.addWidget(self.send_file_button)
        top.addStretch(1)
        transfer_layout.addLayout(top)
        transfer_layout.addWidget(self.transfer_table, 1)

        right = QSplitter(Qt.Vertical)
        right.addWidget(chat_box)
        right.addWidget(transfer_box)
        right.setStretchFactor(0, 3)
        right.setStretchFactor(1, 2)

        main = QSplitter(Qt.Horizontal)
        main.addWidget(peers_box)
        main.addWidget(right)
        main.setStretchFactor(0, 1)
        main.setStretchFactor(1, 3)
        main.setSizes([340, 760])

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(main)
        self.setCentralWidget(container)

        # status bar
        self.status_name = QLabel()
        self.status_port = QLabel()
        self.status_online = QLabel()
        self.status_connected = QLabel()
        for label in (self.status_name, self.status_port, self.status_online, self.status_connected):
            self.statusBar().addPermanentWidget(label)

    def _connect_signals(self):
        b = self.bridge
        b.chatReceived.connect(self.on_chat_received)
        b.peerFound.connect(self.on_peer_found)
        b.peerLost.connect(self.on_peer_lost)
        b.connectionRequested.connect(self.on_connection_requested)
        b.requestSent.connect(self.on_request_sent)
        b.requestFailed.connect(self.on_request_failed)
        b.connectionAccepted.connect(self.on_connection_accepted)
        b.connectionRejected.connect(self.on_connection_rejected)
        b.peerConnected.connect(self.on_peer_connected)
        b.peerDisconnected.connect(self.on_peer_disconnected)
        b.transferStarted.connect(self.transfer_table.add_transfer)
        b.transferStatus.connect(self.transfer_table.set_status)
        b.transferProgress.connect(self.transfer_table.set_progress)
        b.transferFinished.connect(self.on_transfer_finished)
        b.transferFailed.connect(self.on_transfer_failed)
        b.error.connect(self.on_error)

        self.send_button.clicked.connect(self.send_message)
        self.chat_input.submitted.connect(self.send_message)
        self.send_file_button.clicked.connect(self.choose_and_send_file)
        self.request_banner.accepted.connect(self.accept_request)
        self.request_banner.rejected.connect(self.reject_request)
        self.transfer_table.openFolderClicked.connect(self.open_folder)

    # ---------------- polling (UI thread, cheap reads only) ----------------

    def poll_backend(self):
        if self._closed:
            return
        try:
            online = {}
            for info in self.app.online_peers():
                online[info["peer_id"]] = info
            connected = set(self.app.connected_usernames())
        except Exception as e:
            self.bridge.error.emit("Could not read the peer list: " + str(e))
            return
        for peer_id, info in online.items():
            known = self._peers.get(peer_id)
            if peer_id not in self._known_online or known is None or not known["online"]:
                self.bridge.peerFound.emit(info)
        for peer_id in self._known_online - set(online):
            self.bridge.peerLost.emit(peer_id)
        self._known_online = set(online)
        for username in sorted(connected - self._known_connected):
            self.bridge.peerConnected.emit(username)
        for username in sorted(self._known_connected - connected):
            self.bridge.peerDisconnected.emit(username)
        self._known_connected = connected
        self._remove_old_offline_peers()

    def _remove_old_offline_peers(self):
        now = time.time()
        for peer_id in list(self._peers):
            entry = self._peers[peer_id]
            if not entry["online"] and now - entry["offline_since"] > OFFLINE_REMOVE_SECONDS:
                self.peer_list.takeItem(self.peer_list.row(entry["item"]))
                del self._peers[peer_id]
        self._update_peer_placeholder()

    # ---------------- peers ----------------

    def on_peer_found(self, info):
        peer_id = info.get("peer_id")
        if not peer_id:
            return
        entry = self._peers.get(peer_id)
        if entry is None:
            row = PeerRow(info)
            row.requestClicked.connect(self.request_connection)
            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            self.peer_list.addItem(item)
            self.peer_list.setItemWidget(item, row)
            entry = {"info": info, "online": True, "offline_since": 0, "item": item, "row": row}
            self._peers[peer_id] = entry
        else:
            entry["info"] = info
            entry["online"] = True
            entry["row"].set_info(info)
        self._refresh_peer_row(entry)
        self._update_peer_placeholder()
        self._update_status()

    def on_peer_lost(self, peer_id):
        entry = self._peers.get(peer_id)
        if entry is None:
            return
        entry["online"] = False
        entry["offline_since"] = time.time()
        self._refresh_peer_row(entry)
        self._update_status()

    def _refresh_peer_row(self, entry):
        username = entry["info"].get("username", "")
        entry["row"].set_state(online=entry["online"],
                               connected=username in self._connected,
                               requested=username in self._requested)
        entry["item"].setSizeHint(entry["row"].sizeHint())

    def _refresh_all_peer_rows(self):
        for entry in self._peers.values():
            self._refresh_peer_row(entry)

    def _update_peer_placeholder(self):
        self.no_peers_label.setVisible(len(self._peers) == 0)

    def peer_row_for(self, username):
        """The PeerRow showing this username, or None (used by tests)."""
        for entry in self._peers.values():
            if entry["info"].get("username") == username:
                return entry["row"]
        return None

    def online_count(self):
        return sum(1 for e in self._peers.values() if e["online"])

    # ---------------- connection requests ----------------

    def request_connection(self, username):
        if username in self._requested or username in self._connected:
            return
        self._requested.add(username)
        self._refresh_all_peer_rows()
        self.add_system_line("Sending a connection request to " + username + "…")
        self.pool.start(Job(self.bridge, "Connection request to " + username, self.app.request, username))

    def on_request_sent(self, username):
        self.add_system_line("Request sent to " + username + ". Waiting for them to accept.")

    def on_request_failed(self, username, reason):
        self._requested.discard(username)
        self._refresh_all_peer_rows()
        self.add_error_line("Could not connect to " + username + ": " + reason)

    def on_connection_requested(self, username):
        self.request_banner.add_request(username)
        self.add_system_line(username + " wants to connect. Accept or reject above.")

    def accept_request(self, username):
        self.add_system_line("You accepted " + username + ".")
        self.pool.start(Job(self.bridge, "Accepting " + username, self.app.accept, username))

    def reject_request(self, username):
        self.add_system_line("You rejected " + username + ".")
        self.pool.start(Job(self.bridge, "Rejecting " + username, self.app.reject, username))

    def on_connection_accepted(self, username):
        self._requested.discard(username)
        self.add_system_line(username + " accepted your connection request.")
        self._refresh_all_peer_rows()

    def on_connection_rejected(self, username):
        self._requested.discard(username)
        self.add_system_line(username + " rejected your connection request.")
        self._refresh_all_peer_rows()

    def on_peer_connected(self, username):
        if username in self._connected:
            return
        self._connected.add(username)
        self._requested.discard(username)
        self.add_system_line("Connected to " + username + ".")
        self._refresh_all_peer_rows()
        self._update_send_state()
        self._update_status()

    def on_peer_disconnected(self, username):
        if username not in self._connected:
            return
        self._connected.discard(username)
        self.add_system_line(username + " disconnected.")
        self.transfer_table.fail_unfinished(username, RECEIVING,
                                            "connection closed (sending the same file again resumes it)")
        self._refresh_all_peer_rows()
        self._update_send_state()
        self._update_status()

    # ---------------- chat ----------------

    def send_message(self):
        text = self.chat_input.toPlainText().strip()
        if text == "" or not self._connected:
            return
        self.chat_input.clear()
        self._append_html('<div class="line"><span class="time">[' + time.strftime("%H:%M:%S") +
                          ']</span> <span class="me">You:</span> ' + _text_to_html(text) + "</div>")
        self.pool.start(Job(self.bridge, "Sending the message", self.app.send_chat, text))

    def on_chat_received(self, time_text, name, text):
        self._append_html('<div class="line"><span class="time">[' + html.escape(time_text) +
                          ']</span> <span class="peer">' + html.escape(name) + ":</span> " +
                          _text_to_html(text) + "</div>")

    def add_system_line(self, text):
        self._append_html('<div class="line"><span class="system">' + time.strftime("%H:%M:%S") +
                          " · " + html.escape(text) + "</span></div>")

    def add_error_line(self, text):
        self._append_html('<div class="line"><span class="error">' + time.strftime("%H:%M:%S") +
                          " · " + html.escape(text) + "</span></div>")

    def _append_html(self, fragment):
        self.chat_view.append(fragment)
        bar = self.chat_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _update_send_state(self):
        has_peers = len(self._connected) > 0
        self.send_button.setEnabled(has_peers)
        self.send_file_button.setEnabled(has_peers)
        if has_peers:
            self.send_hint.setText("Messages and files go to all connected peers: " +
                                   ", ".join(sorted(self._connected)))
        else:
            self.send_hint.setText("Not connected to anyone yet. Use \"Request connection\" next to a peer, "
                                   "or accept an incoming request, to start chatting.")

    # ---------------- files ----------------

    def choose_and_send_file(self):
        if not self._connected:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Choose a file to send")
        if path:
            self.send_file(path)

    def send_file(self, path):
        jobs = self.app.prepare_file_send(path)
        if len(jobs) == 0:
            self.add_error_line("Not sent: no connected peers.")
            return
        self.add_system_line("Sending " + os.path.basename(path) + " to " + str(len(jobs)) + " peer(s).")
        for job in jobs:
            self.file_pool.start(Job(self.bridge, "Sending " + os.path.basename(path), self.app.run_file_job, job))

    def on_transfer_finished(self, transfer_id, text, path):
        self.transfer_table.finish(transfer_id, text, path)

    def on_transfer_failed(self, transfer_id, reason):
        self.transfer_table.fail(transfer_id, reason)

    def open_folder(self, path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))

    # ---------------- errors and status ----------------

    def on_error(self, text):
        self.add_error_line(text)
        self.statusBar().showMessage(text, 8000)

    def _update_status(self):
        self.status_name.setText("  Name: " + self.app.name + "  ")
        self.status_port.setText("  TCP port: " + str(self.app.port) + "  ")
        self.status_online.setText("  Online peers: " + str(self.online_count()) + "  ")
        self.status_connected.setText("  Connected: " + str(len(self._connected)) + "  ")

    # ---------------- shutdown ----------------

    def closeEvent(self, event):
        self.shutdown()
        event.accept()

    def shutdown(self):
        """Stop the backend and wait for worker threads. Safe to call twice."""
        if self._closed:
            return
        self._closed = True
        self.poll_timer.stop()
        self.statusBar().showMessage("Shutting down…")
        transfer = getattr(self.app, "transfer", None)
        if transfer is not None:
            transfer.cancel_all()  # wakes a send that is waiting for FILE_ACCEPT
        try:
            self.app.stop()        # closes the sockets, so blocked sends and reads end
        except Exception as e:
            print("[gui] error while stopping the backend:", e)
        self.pool.waitForDone(SHUTDOWN_WAIT_MS)
        self.file_pool.waitForDone(SHUTDOWN_WAIT_MS)


def _text_to_html(text):
    return html.escape(text).replace("\n", "<br>")
