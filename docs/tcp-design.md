# TCP Design

**Owner:** Hamid Khan · **Branch:** `feature/tcp-transfer`
**Code:** `src/transport/tcp/`, `src/application/chat.py`, `message.py`, `file_transfer.py`

## Purpose

TCP carries PeerLink chat messages and files between peers. TCP is a byte stream with no
message borders, so we add our own framing on top of it.

## Frame format

```
+-------------------+-------------+---------------------------+
| length (4 bytes)  | type (1 B)  | payload (length-1 bytes)  |
| big-endian int    | message.py  | UTF-8 text or file bytes  |
+-------------------+-------------+---------------------------+
 \__ framing.py __/  \___________ message.py ________________/
```

`length` counts the type byte plus the payload. A frame is at most 16 MiB, so a larger one
raises `FrameTooLargeError`. `recvexact()` keeps reading until all bytes have arrived, because
`recv()` can return less. `sendframe()` uses one `sendall()` for each frame.

## Message types

| Type | Name | Payload |
|------|------|---------|
| 1 | CHAT | `name|time|text` |
| 2 | FILE_META | `filename|size|sha256|chunksize` |
| 3 | FILE_CHUNK | raw file bytes (1024 per chunk) |
| 4 | FILE_END | SHA-256 of the file |
| 5 / 6 | PING / PONG | empty |
| 7 | ERROR | error text |
| 8 | FILE_ACCEPT | byte offset to start from (`0`, or the resume point) |
| 9 / 10 / 11 | CONNECT_REQUEST / ACCEPT / REJECT | user name |

## Connection flow

1. `TCPServer.start()` binds and listens. `accept()` runs in its own thread.
2. Each accepted peer gets a `PeerConnection` and **one reader thread** (`handlepeer`).
3. `connecttopeer(host,port)` connects with a 5 s timeout. A refused or timed-out connection raises `ConnectionError`.
4. `PeerConnection.send()` uses a lock, so two threads never mix their frames.
5. `stop()` closes the listening socket and every peer. The reader threads then end.

## File transfer flow

```
Sender                                   Receiver
  | FILE_META name|size|sha|chunk  --->  |  safe name, open name.part (+ .part.info)
  | <---  FILE_ACCEPT offset             |  offset = size of a matching old .part, else 0
  | FILE_CHUNK x N (from offset)   --->  |  append to .part
  | FILE_END sha                   --->  |  check size + SHA-256
  |                                      |  OK  -> rename to final file, add to inbox
  | <---  ERROR (only on failure)        |  bad -> delete .part, send ERROR
```

- **Safe names:** `makesafename()` strips folders (so `../evil.txt` becomes `evil.txt`) and odd characters, and renames Windows reserved names.
- **Resume:** if `name.part` and its `.part.info` (same size and SHA-256) exist, the receiver
  answers with the current `.part` size. The sender then seeks to that byte and sends only the rest.

## How to run

```
python -m src.transport.tcp.nagle_experiment [count] [size]     # default 200 64
python -m unittest tests.test_tcp tests.test_file_transfer -v
python -m unittest discover -s tests -p "test_*.py"
```

The Nagle experiment runs a local echo server twice: once with Nagle ON (default) and once with
it OFF (`TCP_NODELAY=1`). It uses two patterns: **ping-pong** (send one frame, wait for its echo)
and **burst** (send all frames, then read all echoes). Results go to `src/transport/tcp/nagle_results.csv`.

Measured on localhost, Windows 11, Python 3.13.5, 200 frames × 64 bytes (2026-12-15):

| Mode | Pattern | Mean ms | Median ms | p95 ms | Total ms |
|------|---------|---------|-----------|--------|----------|
| Nagle ON | ping-pong | 0.043 | 0.036 | 0.083 | 8.710 |
| Nagle ON | burst | – | – | – | 4.783 |
| Nagle OFF | ping-pong | 0.033 | 0.028 | 0.054 | 6.598 |
| Nagle OFF | burst | – | – | – | 3.022 |

On localhost the differences are very small and noisy. An earlier run showed burst faster with
Nagle ON, so these numbers alone do not show a clear winner. The real effect needs network
delay, for example `tc netem` (Ibrahim's experiments).

## 3-peer demo checklist

- [ ] Start three peers on different ports (`python -m src.application.chat A 6001`, and the same with `B 6002` and `C 6003`).
- [ ] In B and C, run `/online`, then `/request A`. In A, run `/accept B` and `/reject C`. C should see the rejection.
- [ ] A and B exchange chat messages (type a line and press Enter). `/peers` lists the connected peers.
- [ ] Run `/sendfile PATH` with a text file and a binary file. Check that `[file] saved ... (SHA-256 OK)` appears.
- [ ] Stop a large transfer halfway, then send it again. Check that the log says "resuming ... from byte N".
- [ ] Run `/quit` in one peer. The other peers keep running.

## Limitations

- No encryption yet. Chat and files travel in plain text.
- Resume is simple. It only works when the same file name, size and SHA-256 are sent again.
- `sendfile()` returning `True` only means all chunks were sent. It does not mean the receiver
  verified the file. A SHA-256 failure arrives later as an `ERROR` message.
- The `received_files` folder is created in the folder where the program is started.
