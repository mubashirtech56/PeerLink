"""GUI adapters around the existing chat and file-transfer backend.

Hamid's ChatApp and FileTransfer report many events with print() only. These
subclasses keep all original logic (every override calls super()) and emit
GuiBridge signals next to it, so the terminal chat keeps working unchanged.

Nothing in this module touches widgets. Methods marked "worker thread" do
network I/O and must be called from a QThreadPool runnable, never from the UI.
"""

import itertools
import os
import threading

from PySide6.QtCore import QRunnable

from src.application.chat import ChatApp, parsechat
from src.application.file_transfer import ACCEPT_TIMEOUT, FileTransfer
from src.application.message import (
    CHAT, CONNECT_ACCEPT, CONNECT_REJECT, CONNECT_REQUEST,
    ERROR, FILE_CHUNK, FILE_END, FILE_META,
    MessageError, parsemessage,
)

SENDING = "sending"
RECEIVING = "receiving"


class Job(QRunnable):
    """Run one function on a QThreadPool thread and report crashes as readable errors."""

    def __init__(self, bridge, description, fn, *args):
        super().__init__()
        self.bridge = bridge
        self.description = description
        self.fn = fn
        self.args = args

    def run(self):
        try:
            self.fn(*self.args)
        except Exception as e:  # never let a worker die silently
            self.bridge.error.emit(self.description + " failed: " + str(e))


class _ProgressPeer:
    """Stands in for a PeerConnection during FileTransfer.sendfile().

    sendfile() only prints its progress, so this wrapper counts the FILE_CHUNK
    bytes that pass through send() and emits progress signals instead.
    """

    def __init__(self, peer, transfer, transfer_id, size):
        self._peer = peer
        self._transfer = transfer
        self._id = transfer_id
        self._size = size
        self._started = False
        self._last_percent = -1
        self.name = peer.name
        self.sent = 0

    def send(self, data):
        self._peer.send(data)  # let OSError reach sendfile(), which handles it
        if len(data) == 0 or data[0] != FILE_CHUNK:
            return
        bridge = self._transfer.bridge
        if not self._started:
            self._started = True
            offset = max(self._transfer.acceptoffset, 0)
            self.sent = offset
            if offset > 0:
                bridge.transferStatus.emit(self._id, "Resumed from byte " + str(offset) + " of " + str(self._size))
            else:
                bridge.transferStatus.emit(self._id, "Sending…")
        self.sent += len(data) - 1  # minus the 1-byte message type
        percent = self.sent * 100 // self._size if self._size > 0 else 100
        if percent != self._last_percent:
            self._last_percent = percent
            bridge.transferProgress.emit(self._id, percent)

    def __getattr__(self, attr):
        return getattr(self._peer, attr)


class GuiFileTransfer(FileTransfer):
    """FileTransfer that reports progress, results and errors through a GuiBridge."""

    def __init__(self, bridge, savefolder=None):
        if savefolder is None:
            super().__init__()
        else:
            super().__init__(savefolder)
        self.bridge = bridge
        self.labeler = lambda peer: peer.name   # replaced by GuiChatApp with a username lookup
        self._ids = itertools.count(1)
        self._guard = threading.Lock()
        self._receiving = {}      # peer.name -> [transfer_id, last percent]
        self._last_sent = {}      # peer.name -> transfer_id of the last file sent to that peer
        self._last_error = {}     # peer.name -> last error text sent to or received from that peer
        self._cancelled = False

    def new_id(self):
        with self._guard:
            return "t" + str(next(self._ids))

    # ---------- sending (worker thread) ----------

    def send_with_progress(self, peer, path, transfer_id):
        """Send one file to one peer and report the outcome. Worker thread only.

        FileTransfer keeps one accept event for the whole object, so the GUI
        runs these calls one at a time on a single-thread pool.
        """
        if self._cancelled:
            self.bridge.transferFailed.emit(transfer_id, "Cancelled (window closed)")
            return False
        if not os.path.isfile(path):
            self.bridge.transferFailed.emit(transfer_id, "File not found: " + path)
            return False
        size = os.path.getsize(path)
        self.bridge.transferStatus.emit(transfer_id, "Waiting for the peer to accept…")
        with self._guard:
            self._last_error.pop(peer.name, None)
        proxy = _ProgressPeer(peer, self, transfer_id, size)
        ok = self.sendfile(proxy, path)
        if ok:
            with self._guard:
                self._last_sent[peer.name] = transfer_id
            self.bridge.transferProgress.emit(transfer_id, 100)
            self.bridge.transferFinished.emit(transfer_id, "Sent (receiver verifies SHA-256)", "")
            return True
        self.bridge.transferFailed.emit(transfer_id, self._send_failure_reason(peer, size, proxy))
        return False

    def _send_failure_reason(self, peer, size, proxy):
        if self._cancelled:
            return "Cancelled (window closed)"
        with self._guard:
            peer_error = self._last_error.get(peer.name)
        if not self.acceptevent.is_set():
            return "Timed out: no reply from the peer within " + str(ACCEPT_TIMEOUT) + " s"
        if self.acceptoffset < 0 or self.acceptoffset > size:
            if peer_error:
                return "Refused by peer: " + peer_error
            return "Refused by peer"
        return "Connection lost after " + str(proxy.sent) + " of " + str(size) + " bytes"

    def cancel_all(self):
        """Wake a sendfile() that is waiting for FILE_ACCEPT (used on shutdown)."""
        self._cancelled = True
        self.acceptoffset = -1
        self.acceptevent.set()

    # ---------- receiving (TCP reader threads) ----------

    def handlemessage(self, peer, msgtype, payload):
        if msgtype == FILE_META:
            super().handlemessage(peer, msgtype, payload)
            self._after_meta(peer)
        elif msgtype == FILE_CHUNK:
            super().handlemessage(peer, msgtype, payload)
            self._after_chunk(peer)
        elif msgtype == FILE_END:
            with self._guard:
                entry = self._receiving.pop(peer.name, None)
                saved_before = len(self.inbox)
            super().handlemessage(peer, msgtype, payload)
            self._after_end(peer, entry, saved_before)
        elif msgtype == ERROR:
            text = payload.decode("utf-8", "replace")
            with self._guard:
                self._last_error[peer.name] = text
                failed_id = None
                if peer.name != self.waitingname:
                    failed_id = self._last_sent.pop(peer.name, None)
            super().handlemessage(peer, msgtype, payload)
            if failed_id is not None:
                # the receiver rejected a file we already finished sending (e.g. SHA-256 mismatch)
                self.bridge.transferFailed.emit(failed_id, "Receiver reported: " + text)
            self.bridge.error.emit(self.labeler(peer) + " reported a file error: " + text)
        else:
            super().handlemessage(peer, msgtype, payload)

    def senderror(self, peer, text):
        with self._guard:
            self._last_error[peer.name] = text
        super().senderror(peer, text)

    def _state(self, peer):
        with self.lock:
            return self.states.get(peer.name)

    def _after_meta(self, peer):
        state = self._state(peer)
        if state is None:  # bad FILE_META, senderror() already explained why
            with self._guard:
                text = self._last_error.get(peer.name, "bad file offer")
            self.bridge.error.emit("Could not receive a file from " + self.labeler(peer) + ": " + text)
            return
        transfer_id = self.new_id()
        percent = state["received"] * 100 // state["size"] if state["size"] > 0 else 0
        with self._guard:
            self._receiving[peer.name] = [transfer_id, percent]
        self.bridge.transferStarted.emit(transfer_id, state["name"], RECEIVING, self.labeler(peer))
        if state["received"] > 0:
            self.bridge.transferStatus.emit(
                transfer_id, "Resumed from byte " + str(state["received"]) + " of " + str(state["size"]))
        else:
            self.bridge.transferStatus.emit(transfer_id, "Receiving…")
        self.bridge.transferProgress.emit(transfer_id, percent)

    def _after_chunk(self, peer):
        state = self._state(peer)
        with self._guard:
            entry = self._receiving.get(peer.name)
            if entry is not None and state is None:
                # writechunk() dropped the transfer (too much data); senderror() saved the reason
                self._receiving.pop(peer.name, None)
                reason = self._last_error.get(peer.name, "transfer aborted")
            else:
                reason = None
        if entry is None:
            return
        if reason is not None:
            self.bridge.transferFailed.emit(entry[0], reason)
            return
        percent = state["received"] * 100 // state["size"] if state["size"] > 0 else 100
        if percent != entry[1]:
            entry[1] = percent
            self.bridge.transferProgress.emit(entry[0], percent)

    def _after_end(self, peer, entry, saved_before):
        if entry is None:
            return
        with self.lock:
            saved = len(self.inbox) > saved_before
            path = self.inbox[-1] if saved else None
        if saved:
            self.bridge.transferProgress.emit(entry[0], 100)
            self.bridge.transferFinished.emit(entry[0], "Completed – SHA-256 OK", os.path.abspath(path))
        else:
            with self._guard:
                reason = self._last_error.get(peer.name, "the file could not be verified")
            self.bridge.transferFailed.emit(entry[0], reason)


class GuiChatApp(ChatApp):
    """ChatApp that reports chat and connection events through a GuiBridge.

    The UI thread only calls the cheap read methods (online_peers,
    connected_usernames, has_pending_request). Everything else is a
    worker-thread method.
    """

    def __init__(self, name, port, bridge, transfer, host="0.0.0.0", rendezvous_server=None):
        self.bridge = bridge
        self.transfer = transfer
        self.peer_usernames = {}          # PeerConnection -> username
        self._names_lock = threading.Lock()
        self._local = threading.local()   # per worker thread: last connect() error
        try:
            super().__init__(name, port, host, None, transfer.handlemessage, rendezvous_server=rendezvous_server)
        except Exception:
            # e.g. discovery could not bind its UDP port after the TCP server started:
            # close the TCP server again so the port is not left open
            server = getattr(self, "server", None)
            if server is not None:
                server.stop()
            raise
        transfer.labeler = self.peerlabel

    # ---------- helpers ----------

    def peerlabel(self, peer):
        with self._names_lock:
            return self.peer_usernames.get(peer, peer.name)

    def _remember(self, peer, username):
        with self._names_lock:
            self.peer_usernames[peer] = username

    # ---------- cheap reads for the UI thread ----------

    def online_peers(self):
        """Discovered peers as a list of info dicts (copy of the discovery table)."""
        peers = []
        for peer_id, info in self.getonlinepeers():
            info = dict(info)
            info["peer_id"] = peer_id
            peers.append(info)
        return peers

    def connected_usernames(self):
        """Usernames of accepted peers whose TCP connection is still open."""
        return sorted(set(self.peerlabel(p) for p in self.getallpeers()))

    def has_pending_request(self, username):
        return username in self.pending_requests

    # ---------- overrides that add events next to the original logic ----------

    def connect(self, host, port):
        try:
            return super().connect(host, port)
        except Exception as e:
            # requestconnection() catches this and only prints it; keep the reason for the GUI
            self._local.error = str(e)
            raise

    def handlemessage(self, peer, data):
        try:
            msg_type, payload = parsemessage(data)
        except MessageError:
            super().handlemessage(peer, data)   # prints the problem, as before
            return
        if msg_type == CHAT:
            super().handlemessage(peer, data)
            name, time_text, text = parsechat(payload)
            self.bridge.chatReceived.emit(time_text, name, text)
        elif msg_type == CONNECT_REQUEST:
            username = payload.decode("utf-8", "replace")
            self._remember(peer, username)
            super().handlemessage(peer, data)
            self.bridge.connectionRequested.emit(username)
        elif msg_type == CONNECT_ACCEPT:
            username = payload.decode("utf-8", "replace")
            self._remember(peer, username)
            super().handlemessage(peer, data)
            self.bridge.connectionAccepted.emit(username)
        elif msg_type == CONNECT_REJECT:
            username = payload.decode("utf-8", "replace")
            super().handlemessage(peer, data)
            self.bridge.connectionRejected.emit(username)
        else:
            super().handlemessage(peer, data)

    # ---------- worker-thread actions ----------

    def request(self, username):
        """Send a connection request to a discovered peer. Worker thread only."""
        target = None
        for info in self.discovery.get_peers().values():
            if info.get("username") == username:
                target = info
                break
        if target is None:
            self.bridge.requestFailed.emit(username, "the peer is no longer online")
            return
        self._local.error = None
        self.requestconnection(username)
        if self._local.error:
            self.bridge.requestFailed.emit(username, self._local.error)
            return
        peer = self.registry.get(target["ip"] + ":" + str(int(target["tcp_port"])))
        if peer is None or peer.closed:
            self.bridge.requestFailed.emit(username, "the connection closed before the request was sent")
            return
        self._remember(peer, username)
        self.bridge.requestSent.emit(username)

    def accept(self, username):
        """Accept a pending connection request. Worker thread only."""
        if username not in self.pending_requests:
            self.bridge.error.emit("The request from " + username + " is no longer pending.")
            return
        try:
            self.acceptrequest(username)
        except OSError as e:
            self.bridge.error.emit("Could not accept " + username + ": " + str(e))

    def reject(self, username):
        """Reject a pending connection request. Worker thread only."""
        if username not in self.pending_requests:
            self.bridge.error.emit("The request from " + username + " is no longer pending.")
            return
        try:
            self.rejectrequest(username)
        except OSError as e:
            self.bridge.error.emit("Could not reject " + username + " cleanly: " + str(e))

    def send_chat(self, text):
        """Send a chat line to every accepted peer. Worker thread only."""
        count = self.sendtoall(text)
        if count == 0 and text.strip() != "":
            self.bridge.error.emit("Message not delivered: no connected peer could receive it.")

    # ---------- file sending ----------

    def prepare_file_send(self, path):
        """Create one queued transfer row per accepted peer (cheap, UI thread).

        Returns the jobs for run_file_job().
        """
        jobs = []
        name = os.path.basename(path)
        for peer in self.getallpeers():
            transfer_id = self.transfer.new_id()
            self.bridge.transferStarted.emit(transfer_id, name, SENDING, self.peerlabel(peer))
            self.bridge.transferStatus.emit(transfer_id, "Queued")
            jobs.append((peer, path, transfer_id))
        return jobs

    def run_file_job(self, job):
        """Send one queued file. Worker thread only (single-thread pool)."""
        peer, path, transfer_id = job
        self.transfer.send_with_progress(peer, path, transfer_id)
