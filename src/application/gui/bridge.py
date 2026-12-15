"""Thread-safe bridge from the network backend to the Qt UI.

Backend code runs on background threads (TCP reader threads, worker threads).
It must never touch widgets. Instead it emits these signals. The bridge object
lives on the UI thread, so Qt delivers every emit from another thread as a
queued call on the UI thread.
"""

from PySide6.QtCore import QObject, Signal


class GuiBridge(QObject):
    # chat
    chatReceived = Signal(str, str, str)          # time, sender name, text

    # discovery (emitted by the UI-side poller)
    peerFound = Signal(dict)                      # peer info: peer_id, username, ip, tcp_port
    peerLost = Signal(str)                        # peer_id

    # connection approval
    connectionRequested = Signal(str)             # username asking to connect to us
    requestSent = Signal(str)                     # username we sent a request to
    requestFailed = Signal(str, str)              # username, reason
    connectionAccepted = Signal(str)              # username that accepted our request
    connectionRejected = Signal(str)              # username that rejected our request
    peerConnected = Signal(str)                   # username now in the accepted peer list
    peerDisconnected = Signal(str)                # username that left the accepted peer list

    # file transfer; transfer_id identifies one row in the transfers table
    transferStarted = Signal(str, str, str, str)  # transfer_id, file name, direction, peer
    transferStatus = Signal(str, str)             # transfer_id, status text
    transferProgress = Signal(str, int)           # transfer_id, percent 0-100
    transferFinished = Signal(str, str, str)      # transfer_id, status text, saved path ("" when sending)
    transferFailed = Signal(str, str)             # transfer_id, reason

    # anything else the user should know about
    error = Signal(str)
