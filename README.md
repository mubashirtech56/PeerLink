# PeerLink | Peer-to-Peer Chat & File Transfer System

PeerLink is a Computer Networks Lab project that implements a peer-to-peer communication system using raw TCP and UDP sockets. It supports real-time messaging and file transfers while exploring the behavior and performance of different transport protocols.

The project includes custom reliable UDP mechanisms such as Stop-and-Wait, Go-Back-N, and Selective Repeat, along with acknowledgements, sequence numbers, retransmissions, and flow control.

It also focuses on network performance analysis by measuring RTT, jitter, throughput, goodput, packet loss, and link utilization under different network conditions. Wireshark will be used to capture and analyze network traffic.

**Key Features:**
- TCP-based peer-to-peer chat and file transfer.
- Custom reliable UDP implementation.
- Stop-and-Wait, Go-Back-N, and Selective Repeat protocols.
- Peer discovery using UDP broadcast or multicast.
- NAT traversal using UDP hole punching.
- Network performance and link utilization analysis.
- Wireshark traffic capture and analysis.

**Course:** Computer Networks Lab  
**Section:** BCS-5A  
**Institution:** FAST-NUCES Peshawar  
**Date:** November 13, 2026

**Team Members:**
- Muhammad Hamza (22P-9420)
- Mubashir Ali (23K-6077)
- Muhammad Taha Rizwan (23P-0037)
- Hamid Khan (23P-0044)
- Muhammad Ibrahim Khalil (23P-0504)

**[Architecture](docs/architecture.md)** 


**Mubashir's Contributions**
[Click Here](mubashirwork.md)

## Running the GUI

The desktop GUI uses PySide6 (Qt Widgets). Install the dependencies once, then start it from the project root:

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m src.main
```

A startup dialog asks for your display name and TCP port (default 5000). You can skip it with
`python -m src.main --name Hamza --port 6000`. The terminal chat still works with
`python -m src.main --cli NAME PORT` (same as `python -m src.application.chat NAME PORT`).

**Testing with two peers:** start two copies on different TCP ports, on the same PC or on two PCs in the same LAN
(allow Python through the Windows firewall when asked):

```bash
python -m src.main --name Alice --port 6000
python -m src.main --name Bob --port 6001
```

Each peer appears in the other's "Peers on the network" list. Click **Request connection**, accept the request in the
other window, then chat and use **Send file…**. Received files are saved in `received_files/`.
GUI tests: `python -m unittest tests.test_gui` (runs headless). Details: [GUI integration](docs/gui-integration.md).
