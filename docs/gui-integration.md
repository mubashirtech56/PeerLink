# PeerLink GUI Integration

**Owner:** Muhammad Hamza (22P-9420)  
**Branch:** `feature/pyside6-gui`  
**Last updated:** November 29, 2026

This document describes how the PySide6 desktop GUI talks to the existing backend
(Hamid's TCP chat and file transfer, Mubashir's discovery), and what it relies on.

## 1. Starting the GUI

```bash
pip install -r requirements.txt
python -m src.main                          # startup dialog asks for name and TCP port
python -m src.main --name Alice --port 6000 # skip the dialog
python -m src.main --cli NAME PORT          # terminal chat, unchanged
```

The GUI only uses the `QtCore`, `QtGui` and `QtWidgets` modules, so it also runs with the
smaller `PySide6-Essentials` package. `requirements.txt` lists the normal `PySide6` package.

## 2. Package layout (`src/application/gui/`)

| File | Purpose |
|------|---------|
| `app.py` | `run_gui()`: stylesheet, startup dialog loop, creates the backend and the main window |
| `startup_dialog.py` | Name and port input with validation and a "port already in use" check |
| `validation.py` | `validate_name`, `validate_port`, `check_port_available` (no Qt imports) |
| `bridge.py` | `GuiBridge`: Qt signals that carry every backend event to the UI thread |
| `backend.py` | `GuiChatApp` and `GuiFileTransfer` subclasses, plus the `Job` worker runnable |
| `main_window.py` | Main window: peers, request banner, chat, transfers, status bar, shutdown |
| `widgets.py` | `PeerRow`, `RequestBanner`, `ChatInput`, `TransferTable` |

## 3. Threading model

- **UI thread:** only this thread touches widgets.
- **Worker threads:** every network action runs as a `Job` (a `QRunnable`) on a `QThreadPool`:
  `request`, `accept`, `reject`, `send_chat`, and file sends.
  File sends use a separate pool limited to **one thread**, because `FileTransfer` keeps a single
  `acceptevent`/`acceptoffset` and cannot run two `sendfile()` calls at the same time.
- **Backend threads** (TCP reader threads, discovery threads) never touch widgets. They emit
  `GuiBridge` signals. The bridge lives on the UI thread, so Qt queues those emits onto the UI thread.
- **Polling:** a 1-second `QTimer` reads cheap backend state on the UI thread
  (`discovery.get_peers()` through `getonlinepeers()`, and `getallpeers()`), and turns the
  differences into `peerFound`, `peerLost`, `peerConnected` and `peerDisconnected` signals.
  Polling never calls anything that blocks.
- **Shutdown:** closing the window stops the poll timer, wakes a send that is waiting for
  `FILE_ACCEPT` (`GuiFileTransfer.cancel_all()`), calls `ChatApp.stop()`, then waits up to 8 s for
  both thread pools. Verified: no discovery/server threads remain and the TCP port is free afterwards.

## 4. Bridge signals

| Signal | Arguments | Emitted by |
|--------|-----------|------------|
| `chatReceived` | time, name, text | `GuiChatApp.handlemessage` (CHAT) |
| `peerFound` / `peerLost` | info dict / peer_id | UI poller (discovery table) |
| `connectionRequested` | username | `GuiChatApp.handlemessage` (CONNECT_REQUEST) |
| `requestSent` / `requestFailed` | username / username, reason | `GuiChatApp.request` |
| `connectionAccepted` / `connectionRejected` | username | `GuiChatApp.handlemessage` (CONNECT_ACCEPT / CONNECT_REJECT) |
| `peerConnected` / `peerDisconnected` | username | UI poller (accepted peers with an open TCP connection) |
| `transferStarted` | transfer_id, file name, direction, peer | file send queue / FILE_META received |
| `transferStatus` / `transferProgress` | transfer_id, text / transfer_id, percent | `GuiFileTransfer` |
| `transferFinished` / `transferFailed` | transfer_id, text, saved path / transfer_id, reason | `GuiFileTransfer` |
| `error` | text | any readable error (worker crash, file error from a peer, ...) |

## 5. Backend API used (no backend files were changed)

All integration uses existing public methods, callbacks and state. Every override calls `super()`,
so the original logic, including the existing `print()` output, still runs.

**`ChatApp` (Hamid, `src/application/chat.py`)**, subclassed as `GuiChatApp`:
- `__init__(name, port, host, onChat=None, otherHandler=GuiFileTransfer.handlemessage)`
- `handlemessage()`: overridden to emit chat and `CONNECT_*` events after `super()`. Chat payloads
  are parsed with the existing `parsechat()`, so the GUI gets name, time and text separately.
- `connect()`: overridden only to remember the exception text, because `requestconnection()`
  catches connection errors and prints them. The GUI shows that text as the failure reason.
- Used unchanged: `requestconnection`, `acceptrequest`, `rejectrequest`, `sendtoall`,
  `getonlinepeers`, `getallpeers`, `pending_requests`, `registry`, `stop`.

**`FileTransfer` (Hamid, `src/application/file_transfer.py`)**, subclassed as `GuiFileTransfer`:
- `sendfile()` is called with a thin wrapper around the peer (`_ProgressPeer`). The wrapper counts
  the `FILE_CHUNK` bytes that pass through `send()` to report progress, and reads `acceptoffset`
  to report a resumed transfer. After `sendfile()` returns, `acceptevent`/`acceptoffset` tell the
  GUI whether the send timed out, was refused, or lost the connection.
- `handlemessage()`: overridden to read `states` and `inbox` around `super()` to report receive
  progress, resume, "Completed – SHA-256 OK" plus the saved path, and failures.
- `senderror()`: overridden to remember the error text (size mismatch, SHA-256 mismatch, bad
  FILE_META) and show it as the failure reason.

**`UDPBroadcastDiscovery` (Mubashir, `src/discovery/broadcast.py`)**, used through `ChatApp.discovery`:
- `get_peers()` (polled once a second through `getonlinepeers()`).
  `ChatApp` creates the discovery object without `on_peer_found`/`on_peer_lost`, so polling is used
  instead of those callbacks. Stale peers disappear when the discovery pruner drops them (6 s).
  The GUI then shows them as **Offline** and removes the row after 30 s.

## 6. Integration requests for Hamid / Mubashir

**No changes to Hamid's or Mubashir's files were needed or made.** The items below are optional
suggestions that would let the GUI drop some workarounds. None of them block the GUI.

| # | Owner | Suggestion | Why |
|---|-------|------------|-----|
| 1 | Hamid | Optional `on_event=None` callback in `ChatApp`/`FileTransfer`, called next to the existing `print()` calls | The GUI would no longer need to read `states`/`inbox`/`acceptevent` from outside |
| 2 | Hamid | Let `requestconnection()` return `True/False` or raise, not only print | The GUI currently wraps `connect()` to learn the failure reason |
| 3 | Hamid | Make `FileTransfer` support several sends at once (one accept event per peer) | Today the GUI must send files one after another |
| 4 | Hamid | Send a short "file OK" reply after the SHA-256 check | The sender can only show "Sent (receiver verifies SHA-256)"; it only hears back on failure |
| 5 | Hamid | Catch exceptions from `handlemessage()` inside `ChatApp.readloop()` | `TCPServer.handlepeer` already does this; the outgoing-connection reader would stop on an unexpected exception |
| 6 | Mubashir | Allow `ChatApp` to pass `on_peer_found`/`on_peer_lost` to the discovery object | The GUI could react at once instead of polling every second |

## 7. Known limitations

- **One send at a time.** A file sent to several peers is queued per peer (see #3 above).
- **Sender-side SHA-256.** Only the receiver verifies the hash. The sender's row says "Sent"
  and becomes "Failed: Receiver reported …" if the receiver sends an `ERROR` (see #4 above).
- **Peer identity.** Connections are matched to usernames using the `CONNECT_REQUEST`/`CONNECT_ACCEPT`
  payloads. Two peers with the same display name cannot be told apart, and
  `requestconnection(username)` picks the first match.
- **Interrupted receives.** If a peer disconnects mid-transfer, its receiving row is marked failed.
  Sending the same file again resumes from the `.part` file (existing backend feature).
- **Port-in-use check.** `TCPServer` sets `SO_REUSEADDR`, which on Windows allows a second program
  to bind a port that is already in use. The startup dialog therefore tests the port with a plain
  socket first. There is a small race if another program takes the port in between.

## 8. Test evidence (Windows 10, Python 3.12.10, PySide6 6.12.0, November 29, 2026)

**Automated:** `python -m unittest discover -s tests -p "test_*.py"` gives 44 tests OK (the original 23 + 21 in
`tests/test_gui.py`). The GUI tests run headless (`QT_QPA_PLATFORM=offscreen`, set automatically)
with a fake backend, plus real `GuiFileTransfer` objects connected in memory (progress, resume,
timeout, SHA-256 OK). They are skipped when PySide6 is not installed.

**Manual/scripted runs on one PC:**
1. GUI (Alice, TCP 6000) + two copies of the terminal chat (Bob 6001, Carol 6002) + a raw socket
   peer that never answers file offers. 43/43 checks passed:
   - broadcast discovery in both directions;
   - reject flow both ways (GUI → CLI and CLI → GUI);
   - accept flow both ways;
   - chat in both directions;
   - a text file and a 4 MB file to two peers, with SHA-256 identical and the progress bar going through 100+ values;
   - a 2 MB file CLI → GUI with "Completed – SHA-256 OK" and an identical hash;
   - while one send waited 10 s for `FILE_ACCEPT`, chat still worked and the event loop never paused for more than 25 ms; the send then ended as "Timed out";
   - "Bob disconnected" shown, and his row went Offline;
   - clean shutdown with no threads left and the port freed;
   - no tracebacks.
2. Two GUI windows (Alice 6000, Hamza 6001) on the real Windows display. 12/12 checks passed:
   discovery, request + accept, chat both ways, a 3 MB file and a text file in opposite directions
   with SHA-256 OK, disconnect shown, no threads left.
   Screenshot: `screenshots/application/peerlink-gui-two-peers.png`.

**Two instances on one PC:** discovery binds UDP 5002 with `SO_REUSEADDR`, and on this Windows 10
machine broadcast beacons reached every instance, so no workaround was needed.

**Still to verify:** the GUI on **two physical devices** on the same LAN (including the Windows
firewall prompt) has not been tested yet. It should be recorded together with Mubashir's two-device
discovery evidence.
