"""Tests for the PySide6 GUI (runs headless with QT_QPA_PLATFORM=offscreen).

The window tests use a fake backend, so no sockets are opened. The file-transfer
adapter tests connect two real GuiFileTransfer objects through in-memory peers.
"""

import contextlib
import hashlib
import io
import os
import shutil
import socket
import tempfile
import threading
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_PYSIDE6 = True
except ImportError:
    HAVE_PYSIDE6 = False

if HAVE_PYSIDE6:
    from src.application.gui.backend import RECEIVING, SENDING, GuiFileTransfer
    from src.application.gui.bridge import GuiBridge
    from src.application.gui.main_window import MainWindow
    from src.application.gui.startup_dialog import StartupDialog
    from src.application.gui.validation import check_port_available, validate_name, validate_port
    from src.application.message import parsemessage


def qt_app():
    return QApplication.instance() or QApplication([])


class FakeTransfer:
    def __init__(self):
        self.cancelled = False

    def cancel_all(self):
        self.cancelled = True


class FakeApp:
    """Stands in for GuiChatApp: records calls, opens no sockets."""

    def __init__(self, name="Tester", port=6000):
        self.name = name
        self.port = port
        self.transfer = FakeTransfer()
        self.online = []
        self.connected = []
        self.calls = []
        self.lock = threading.Lock()
        self.stopped = False

    def record(self, *call):
        with self.lock:
            self.calls.append(call)

    def online_peers(self):
        return [dict(p) for p in self.online]

    def connected_usernames(self):
        return list(self.connected)

    def request(self, username):
        self.record("request", username)

    def accept(self, username):
        self.record("accept", username)

    def reject(self, username):
        self.record("reject", username)

    def send_chat(self, text):
        self.record("send_chat", text)

    def prepare_file_send(self, path):
        return [("peer", path, "t1")]

    def run_file_job(self, job):
        self.record("run_file_job", job)

    def stop(self):
        self.stopped = True


@unittest.skipUnless(HAVE_PYSIDE6, "PySide6 is not installed")
class TestValidation(unittest.TestCase):
    def test_names(self):
        self.assertEqual(validate_name("  Hamza "), ("Hamza", None))
        self.assertIsNotNone(validate_name("")[1])
        self.assertIsNotNone(validate_name("   ")[1])
        self.assertIsNotNone(validate_name("a|b")[1])
        self.assertIsNotNone(validate_name("x" * 25)[1])

    def test_ports(self):
        self.assertEqual(validate_port("6000"), (6000, None))
        for bad in ["", "abc", "60.5", "-1", "80", "70000"]:
            self.assertIsNone(validate_port(bad)[0], bad)
            self.assertIsNotNone(validate_port(bad)[1], bad)

    def test_port_in_use_is_reported(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("0.0.0.0", 0))
        sock.listen(1)
        port = sock.getsockname()[1]
        try:
            self.assertIn("already in use", check_port_available(port))
        finally:
            sock.close()
        self.assertIsNone(check_port_available(port))


@unittest.skipUnless(HAVE_PYSIDE6, "PySide6 is not installed")
class TestStartupDialog(unittest.TestCase):
    def setUp(self):
        qt_app()

    def test_rejects_bad_input_and_accepts_good_input(self):
        dialog = StartupDialog("", 5000, port_checker=lambda port: None)
        self.assertFalse(dialog.try_accept())           # empty name
        self.assertTrue(dialog.error_label.isVisibleTo(dialog))
        dialog.name_edit.setText("Hamza")
        dialog.port_edit.setText("99999")
        self.assertFalse(dialog.try_accept())           # port out of range
        self.assertIn("between", dialog.error_label.text())
        dialog.port_edit.setText("6000")
        self.assertTrue(dialog.try_accept())
        self.assertEqual((dialog.name, dialog.port), ("Hamza", 6000))

    def test_port_in_use_message_is_shown(self):
        dialog = StartupDialog("Hamza", 6000, port_checker=lambda port: "TCP port 6000 is already in use")
        self.assertFalse(dialog.try_accept())
        self.assertIn("already in use", dialog.error_label.text())
        self.assertIsNone(dialog.port)


@unittest.skipUnless(HAVE_PYSIDE6, "PySide6 is not installed")
class TestMainWindow(unittest.TestCase):
    def setUp(self):
        self.qt = qt_app()
        self.bridge = GuiBridge()
        self.app = FakeApp()
        self.window = MainWindow(self.app, self.bridge, poll_interval_ms=0)

    def tearDown(self):
        self.window.shutdown()
        self.window.deleteLater()
        self.qt.processEvents()

    def chat_text(self):
        return self.window.chat_view.toPlainText()

    def test_window_builds(self):
        self.assertIn("Tester", self.window.windowTitle())
        self.assertIn("6000", self.window.status_port.text())
        self.assertTrue(self.window.no_peers_label.isVisibleTo(self.window))

    def test_peer_list_follows_discovery_and_connection_events(self):
        info = {"peer_id": "p1", "username": "Alice", "ip": "192.168.1.5", "tcp_port": 6001}
        self.bridge.peerFound.emit(info)
        row = self.window.peer_row_for("Alice")
        self.assertIsNotNone(row)
        self.assertEqual(row.addr_label.text(), "192.168.1.5:6001")
        self.assertEqual(row.state_text(), "Request connection")
        self.assertIn("Online peers: 1", self.window.status_online.text())

        row.button.click()
        self.window.pool.waitForDone(2000)
        self.assertIn(("request", "Alice"), self.app.calls)
        self.assertEqual(row.state_text(), "Requested…")

        self.bridge.peerConnected.emit("Alice")
        self.assertEqual(row.state_text(), "Connected")
        self.assertIn("Connected: 1", self.window.status_connected.text())

        self.bridge.peerDisconnected.emit("Alice")
        self.assertIn("Alice disconnected", self.chat_text())
        self.bridge.peerLost.emit("p1")
        self.assertEqual(row.state_text(), "Offline")
        self.assertIn("Online peers: 0", self.window.status_online.text())

    def test_rejected_request_frees_the_button(self):
        self.bridge.peerFound.emit({"peer_id": "p2", "username": "Bob", "ip": "10.0.0.2", "tcp_port": 6002})
        row = self.window.peer_row_for("Bob")
        row.button.click()
        self.window.pool.waitForDone(2000)
        self.bridge.connectionRejected.emit("Bob")
        self.assertEqual(row.state_text(), "Request connection")
        self.assertIn("Bob rejected your connection request", self.chat_text())
        row.button.click()
        self.window.pool.waitForDone(2000)
        self.bridge.requestFailed.emit("Bob", "connection refused")
        self.assertIn("Could not connect to Bob: connection refused", self.chat_text())
        self.assertTrue(row.button.isEnabled())

    def test_send_enabled_only_with_connected_peers(self):
        self.assertFalse(self.window.send_button.isEnabled())
        self.assertFalse(self.window.send_file_button.isEnabled())
        self.assertIn("Not connected", self.window.send_hint.text())
        self.bridge.peerConnected.emit("Alice")
        self.assertTrue(self.window.send_button.isEnabled())
        self.assertTrue(self.window.send_file_button.isEnabled())
        self.bridge.peerDisconnected.emit("Alice")
        self.assertFalse(self.window.send_button.isEnabled())

    def test_chat_send_and_receive(self):
        self.window.chat_input.setPlainText("ignored, nobody connected")
        self.window.send_message()
        self.window.pool.waitForDone(2000)
        self.assertEqual(self.app.calls, [])

        self.bridge.peerConnected.emit("Alice")
        self.window.chat_input.setPlainText("hello <b>world</b>")
        self.window.send_button.click()
        self.window.pool.waitForDone(2000)
        self.assertIn(("send_chat", "hello <b>world</b>"), self.app.calls)
        self.assertEqual(self.window.chat_input.toPlainText(), "")
        self.assertIn("You: hello <b>world</b>", self.chat_text())  # shown as text, not HTML

        self.bridge.chatReceived.emit("12:00:01", "Alice", "hi there")
        self.assertIn("[12:00:01] Alice: hi there", self.chat_text())

    def test_request_banner_accept_and_reject(self):
        self.bridge.connectionRequested.emit("Carol")
        self.bridge.connectionRequested.emit("Dave")
        banner = self.window.request_banner
        self.assertTrue(banner.isVisibleTo(self.window))
        self.assertEqual(sorted(banner.usernames()), ["Carol", "Dave"])
        accept, _ = banner.buttons_for("Carol")
        accept.click()
        _, reject = banner.buttons_for("Dave")
        reject.click()
        self.window.pool.waitForDone(2000)
        self.assertIn(("accept", "Carol"), self.app.calls)
        self.assertIn(("reject", "Dave"), self.app.calls)
        self.assertEqual(banner.usernames(), [])
        self.assertFalse(banner.isVisibleTo(self.window))

    def test_transfer_rows(self):
        table = self.window.transfer_table
        self.bridge.transferStarted.emit("t1", "notes.txt", RECEIVING, "Alice")
        self.bridge.transferStatus.emit("t1", "Receiving…")
        self.bridge.transferProgress.emit("t1", 40)
        self.assertEqual(table.progress_of("t1"), 40)
        self.assertEqual(table.status_of("t1"), "Receiving…")
        self.bridge.transferFinished.emit("t1", "Completed – SHA-256 OK", "C:/x/received_files/notes.txt")
        self.assertEqual(table.progress_of("t1"), 100)
        self.assertIn("SHA-256 OK", table.status_of("t1"))
        self.assertIn("notes.txt", table.status_of("t1"))
        self.assertTrue(table.has_open_button("t1"))

        self.bridge.transferStarted.emit("t2", "big.bin", SENDING, "Alice")
        self.bridge.transferFailed.emit("t2", "Timed out: no reply from the peer within 10 s")
        self.assertIn("Failed: Timed out", table.status_of("t2"))
        self.assertFalse(table.has_open_button("t2"))

    def test_disconnect_marks_unfinished_receive_as_failed(self):
        self.bridge.peerConnected.emit("Alice")
        self.bridge.transferStarted.emit("t3", "half.bin", RECEIVING, "Alice")
        self.bridge.transferProgress.emit("t3", 50)
        self.bridge.peerDisconnected.emit("Alice")
        self.assertIn("connection closed", self.window.transfer_table.status_of("t3"))

    def test_send_file_queues_a_job(self):
        self.bridge.peerConnected.emit("Alice")
        self.window.send_file("C:/some/file.txt")
        self.window.file_pool.waitForDone(2000)
        self.assertIn(("run_file_job", ("peer", "C:/some/file.txt", "t1")), self.app.calls)

    def test_errors_are_shown(self):
        self.bridge.error.emit("Alice reported a file error: SHA-256 mismatch")
        self.assertIn("SHA-256 mismatch", self.chat_text())

    def test_poll_turns_backend_state_into_events(self):
        self.app.online = [{"peer_id": "p9", "username": "Eve", "ip": "10.0.0.9", "tcp_port": 6009}]
        self.app.connected = ["Eve"]
        self.window.poll_backend()
        self.assertEqual(self.window.peer_row_for("Eve").state_text(), "Connected")
        self.assertTrue(self.window.send_button.isEnabled())
        self.app.online = []
        self.app.connected = []
        self.window.poll_backend()
        self.assertEqual(self.window.peer_row_for("Eve").state_text(), "Offline")
        self.assertIn("Eve disconnected", self.chat_text())
        self.assertFalse(self.window.send_button.isEnabled())

    def test_close_stops_backend(self):
        self.window.close()
        self.assertTrue(self.app.stopped)
        self.assertTrue(self.app.transfer.cancelled)
        self.window.shutdown()  # second call must be harmless


class MemoryPeer:
    """In-memory PeerConnection: delivers every frame straight to the other side's FileTransfer."""

    def __init__(self, name):
        self.name = name
        self.closed = False
        self.other_side = None   # (transfer, peer object the other side sees)

    def send(self, data):
        transfer, their_peer = self.other_side
        msg_type, payload = parsemessage(data)
        transfer.handlemessage(their_peer, msg_type, payload)


class Recorder:
    def __init__(self, bridge):
        self.events = []
        for name in ["transferStarted", "transferStatus", "transferProgress",
                     "transferFinished", "transferFailed", "error"]:
            getattr(bridge, name).connect(lambda *args, n=name: self.events.append((n,) + args))

    def of(self, name):
        return [e for e in self.events if e[0] == name]


@unittest.skipUnless(HAVE_PYSIDE6, "PySide6 is not installed")
class TestGuiFileTransfer(unittest.TestCase):
    def setUp(self):
        qt_app()
        self.tmp = tempfile.mkdtemp()
        self.sender_bridge = GuiBridge()
        self.receiver_bridge = GuiBridge()
        self.sent = Recorder(self.sender_bridge)
        self.received = Recorder(self.receiver_bridge)
        self.sender = GuiFileTransfer(self.sender_bridge, os.path.join(self.tmp, "sender_inbox"))
        self.receiver = GuiFileTransfer(self.receiver_bridge, os.path.join(self.tmp, "received"))
        self.to_receiver = MemoryPeer("receiver:1")
        self.to_sender = MemoryPeer("sender:2")
        self.to_receiver.other_side = (self.receiver, self.to_sender)
        self.to_sender.other_side = (self.sender, self.to_receiver)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_file(self, name, size):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(os.urandom(size))
        return path

    def test_send_and_receive_reports_progress_and_sha_ok(self):
        path = self.make_file("data.bin", 50000)
        with contextlib.redirect_stdout(io.StringIO()):
            ok = self.sender.send_with_progress(self.to_receiver, path, "s1")
        self.assertTrue(ok)
        # sender side
        progress = [e[2] for e in self.sent.of("transferProgress")]
        self.assertEqual(progress, sorted(progress))
        self.assertEqual(progress[-1], 100)
        self.assertIn("Sending…", [e[2] for e in self.sent.of("transferStatus")])
        self.assertEqual(self.sent.of("transferFinished")[0][1], "s1")
        # receiver side
        started = self.received.of("transferStarted")[0]
        self.assertEqual(started[2:4], ("data.bin", RECEIVING))
        finished = self.received.of("transferFinished")[0]
        self.assertIn("SHA-256 OK", finished[2])
        with open(path, "rb") as a, open(finished[3], "rb") as b:
            self.assertEqual(hashlib.sha256(a.read()).hexdigest(), hashlib.sha256(b.read()).hexdigest())
        self.assertEqual(self.received.of("transferFailed"), [])

    def test_resume_is_reported(self):
        path = self.make_file("resume.bin", 20000)
        with contextlib.redirect_stdout(io.StringIO()):
            # leave a matching half-received .part file behind, as an interrupted transfer would
            from src.application.file_transfer import filesha256
            os.makedirs(self.receiver.savefolder)
            part = os.path.join(self.receiver.savefolder, "resume.bin.part")
            with open(path, "rb") as src, open(part, "wb") as dst:
                dst.write(src.read(8192))
            with open(part + ".info", "w") as info:
                info.write("20000|" + filesha256(path))
            self.assertTrue(self.sender.send_with_progress(self.to_receiver, path, "s2"))
        self.assertTrue(any("Resumed from byte 8192" in e[2] for e in self.sent.of("transferStatus")))
        self.assertTrue(any("Resumed from byte 8192" in e[2] for e in self.received.of("transferStatus")))
        self.assertIn("SHA-256 OK", self.received.of("transferFinished")[0][2])

    def test_timeout_is_reported(self):
        silent = MemoryPeer("silent:3")
        silent.send = lambda data: None   # never answers FILE_META
        path = self.make_file("wait.bin", 100)
        with mock.patch("src.application.file_transfer.ACCEPT_TIMEOUT", 0.2), \
                mock.patch("src.application.gui.backend.ACCEPT_TIMEOUT", 0.2), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(self.sender.send_with_progress(silent, path, "s3"))
        self.assertIn("Timed out", self.sent.of("transferFailed")[0][2])

    def test_missing_file_is_reported(self):
        self.assertFalse(self.sender.send_with_progress(self.to_receiver, os.path.join(self.tmp, "nope"), "s4"))
        self.assertIn("File not found", self.sent.of("transferFailed")[0][2])


if __name__ == "__main__":
    unittest.main()
