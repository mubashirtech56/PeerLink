# PeerLink — Team Roles & Responsibilities

**Project:** Peer-to-Peer Chat and File Transfer System with TCP/UDP Transport and Link Utilization Analysis  
**Course:** Computer Networks Lab  
**Class:** BS Computer Science, BCS-5A  
**University:** FAST-NUCES Peshawar  

---

## Team Overview

| Member | Role | Primary Branch |
|--------|------|----------------|
| Muhammad Hamza | Reliable UDP & PySide6 GUI | `feature/protocol-design` / `feature/reliable-udp` / `feature/pyside6-gui` |
| Hamid Khan | TCP Chat & File Transfer | `feature/tcp-transfer` |
| Mubashir Ali | Peer Discovery & NAT Traversal | `feature/peer-discovery` |
| Muhammad Ibrahim Khalil | Network Experiments & Wireshark | `feature/network-experiments` |
| Muhammad Taha Rizwan | Performance Analysis & Final Report | `feature/performance-analysis` |

---

## Member 1: Muhammad Hamza

**Role:** Protocol Design, Reliable UDP, and PySide6 GUI

**Responsibilities:**
- Define the UDP header format and packet structure.
- Specify sequence numbers, ACK rules, and state machine.
- Implement reliable UDP variants:
  - Stop-and-Wait ARQ
  - Go-Back-N ARQ
  - Selective Repeat ARQ
- Implement receiver window management.
- Implement adaptive timeout using RFC 6298.
- Write unit tests for UDP and reliability.
- Share the protocol specification with all members before parallel development starts.
- Build the desktop GUI using PySide6 in a new GUI module; keep the existing chat, transfer, and discovery modules as service/API owners.
- Provide a peer list with online/offline state and request, accept, and reject actions.
- Provide chat history/input, file selection and send controls, transfer progress/status, and clear connection/error feedback.
- Keep network I/O off the Qt UI thread and communicate results back through Qt signals or another thread-safe Qt mechanism.
- Add a GUI launcher through `src/main.py`, document installation/startup, and coordinate integration contracts with Hamid and Mubashir.
- Add focused tests for GUI logic where practical and capture a working application screenshot for the presentation.

**Files Owned:**
- `docs/protocol-specification.md`
- `src/transport/udp/`
- `tests/test_udp.py`
- `tests/test_reliability.py`
- `src/main.py`
- New `src/application/gui/` package or equivalent PySide6 GUI module
- `screenshots/application/`

**Branches:**
- `feature/protocol-design`
- `feature/reliable-udp` (after protocol design is merged)
- `feature/pyside6-gui`

---

## Member 2: Hamid Khan

**Role:** TCP Chat and File Transfer

**Responsibilities:**
- Set up TCP server and client.
- Implement peer-to-peer connection handling.
- Implement length-prefixed framing.
- Implement chat message exchange.
- Implement chunked file transfer with integrity checks.
- Run Nagle algorithm experiments.
- Test with multiple peers.
- Add automated TCP framing, connection, chat, and file-transfer tests, including empty/large files, interrupted transfer/resume, and SHA-256 mismatch/error handling.
- Document the TCP/file-transfer API and GUI integration contract; coordinate interface changes with Hamza.
- Save Nagle experiment settings and measured results so the comparison is reproducible.
- Provide a multi-peer demo checklist and verify clean shutdown/error handling.

**Files Owned:**
- `src/transport/tcp/`
- `src/application/chat.py`
- `src/application/file_transfer.py`
- `src/application/message.py`
- `tests/test_tcp.py`
- `tests/test_file_transfer.py`

**Branch:** `feature/tcp-transfer`

---

## Member 3: Mubashir Ali

**Role:** Peer Discovery and NAT Traversal

**Responsibilities:**
- Study UDP discovery mechanisms.
- Implement UDP broadcast-based LAN peer discovery.
- Implement UDP multicast-based discovery.
- Create a rendezvous server for peer registration.
- Exchange public IP and port information.
- Implement UDP hole punching.
- Test on Wi-Fi and mobile hotspot.
- Document NAT limitations and traversal results.
- Document and test the discovery-to-chat API used by the GUI; coordinate peer identifiers, addresses, online state, and request/approval behavior with Hamza.
- Test discovery on separate physical devices on the same LAN, then test cross-network/NAT behavior where available; record environment and limitations.
- Provide repeatable steps for starting discovery/rendezvous services and interpreting failures.

**Files Owned:**
- `src/discovery/broadcast.py`
- `src/discovery/multicast.py`
- `src/discovery/rendezvous_server.py`
- `src/discovery/hole_punching.py`
- `tests/test_discovery.py`
- `docs/architecture.md`

**Branch:** `feature/peer-discovery`

---

## Member 4: Muhammad Ibrahim Khalil

**Role:** Network Experiments and Wireshark Analysis

**Responsibilities:**
- Prepare the testing environment.
- Run LAN baseline experiments.
- Configure `tc netem` for network emulation.
- Execute typical internet, poor mobile, and severe network scenarios.
- Run `iperf3` and `ping` measurements.
- Capture traffic with Wireshark.
- Analyze retransmissions and packet behavior.
- Save results as CSV and PCAP files.
- Capture and organize Wireshark screenshots.
- Record OS, interface, topology, tool versions, commands, scenario settings, and run duration for every experiment.
- Include repeated runs and label units/conditions in CSV files; retain raw results alongside any processed data.
- Capture a baseline before impaired-network scenarios and clearly distinguish measured results from reference/expected values.
- Verify captures include the relevant PeerLink traffic and annotate key packets, retransmissions, and observed limitations.

**Files Owned:**
- `experiments/baseline/`
- `experiments/typical_internet/`
- `experiments/poor_mobile/`
- `experiments/severe/`
- `experiments/results/`
- `screenshots/wireshark/`

**Branch:** `feature/network-experiments`

---

## Member 5: Muhammad Taha Rizwan

**Role:** Performance Analysis and Final Report

**Responsibilities:**
- Collect experimental data from CSV measurements.
- Calculate RTT and jitter.
- Calculate throughput and goodput.
- Calculate measured link utilization.
- Calculate theoretical utilization.
- Compare measured vs theoretical results.
- Generate Matplotlib graphs.
- Prepare the final report.
- Prepare the final demonstration.
- Validate metric calculations against small hand-checkable examples and document formulas, units, and assumptions.
- Make analysis scripts accept documented input files and produce reproducible CSV/graph outputs with labels, legends, and scenario names.
- Tie every graph and conclusion to an experiment result; do not report values without source data.
- Coordinate the presentation outline and demo sequence with all members; include completed evidence and clearly label pending features.

**Files Owned:**
- `analysis/utilization.py`
- `analysis/throughput.py`
- `analysis/comparison.py`
- `analysis/graphs.py`
- `src/monitoring/`
- `docs/`

**Branch:** `feature/performance-analysis`

---

## Shared / Integration Branches

| Branch | Owner / Purpose |
|--------|-----------------|
| `main` | Final stable project |
| `develop` | Integration of everyone's work |

---

## Integration Rules

1. Never push unfinished code directly to `main`.
2. Work only in your assigned feature branch.
3. Commit regularly with meaningful messages.
4. Test your module before opening a Pull Request.
5. Never modify another member's module without discussing it first.
6. Review integration changes before merging into `develop`.
7. Keep experimental results and screenshots in the repository.
8. Update documentation whenever you change a module's interface.

---

## Development Order

| Phase | Owner(s) | Deliverable |
|-------|----------|-------------|
| 1. Foundation | Hamza | Protocol specification, packet format, interfaces |
| 2. Parallel Build | Hamid, Hamza, Mubashir | TCP transport, reliable UDP, peer discovery |
| 3. Integration | All | Working PeerLink application on `develop` |
| 4. Experimentation | Ibrahim | CSV results and PCAP captures |
| 5. Analysis & Reporting | Taha | Graphs, utilization comparison, final report |

---

## Important Note

The **protocol specification must be completed first**. Hamza should share the packet format and function interfaces with all four other members before parallel development begins. This ensures all modules integrate cleanly into `develop`.

---

## Verified Project Status & Presentation Checklist

**Status date:** November 29, 2026
**Status basis:** Current `develop` branch, repository files, and `python -m unittest discover -s tests -p 'test_*.py'` (23 tests passing).

### Muhammad Hamza — Protocol Design & Reliable UDP

- [ ] UDP packet header format and packet structure implemented
- [ ] Sequence numbers and acknowledgement rules defined
- [ ] Stop-and-Wait ARQ implemented
- [ ] Go-Back-N ARQ implemented
- [ ] Selective Repeat ARQ implemented
- [ ] Receiver window management implemented
- [ ] RFC 6298 adaptive timeout implemented
- [ ] UDP and reliability unit tests completed
- [ ] Protocol specification finalized

**Presentation focus:** Packet format, acknowledgement/state machines, retransmission behavior, UDP testing results.

**Remaining:** All reliable UDP implementation and validation items above.

### Muhammad Hamid Khan — TCP Chat & File Transfer

- [x] TCP server and client setup
- [x] Peer-to-peer connection handling
- [x] Length-prefixed TCP framing
- [x] Chat message exchange
- [x] Chunked file transfer
- [x] SHA-256 file integrity verification
- [x] Resume support for partial transfers
- [x] Online peer discovery and connection approval in chat
- [ ] TCP unit tests with automated assertions
- [ ] File-transfer unit tests with automated assertions
- [ ] Nagle algorithm experiment
- [x] PySide6 GUI implemented by Hamza with peer list, chat, connection approvals, file sending, transfer status, and error states (`feature/pyside6-gui`, not yet merged)
- [x] GUI launcher, dependency/setup instructions, and application screenshot added (`src/main.py`, README "Running the GUI", `screenshots/application/peerlink-gui-two-peers.png`)
- [ ] GUI verified on the target Windows environment and demonstrated with two peers (verified on Windows 10 with two peers on one PC; two physical devices still pending — see `docs/gui-integration.md`)
- [ ] Test with multiple peers

**Presentation focus:** TCP framing, chat flow, file transfer, SHA-256 verification, resume behavior, connection approval.

**Remaining:** Test coverage, Nagle experiment, GUI, and multi-peer demonstration evidence.

### Mubashir Ali — Peer Discovery & NAT Traversal

- [x] UDP broadcast discovery implemented
- [x] UDP multicast discovery implemented
- [x] Rendezvous server/client implemented
- [x] Public IP and port signaling implemented
- [x] UDP hole punching implemented
- [x] Discovery callback and stale-peer handling implemented
- [x] Discovery unit and integration tests (`23/23` suite includes discovery tests)
- [x] Architecture and NAT documentation
- [ ] Cross-network/NAT traversal evidence on two physical devices
- [ ] Wi-Fi and mobile-hotspot test report with limitations
- [ ] Validate discovery and connection approval on two physical devices and record test environment/results
- [x] Confirm GUI-facing discovery/API contract with Hamza; do not duplicate GUI implementation (verified: GUI integrates via ChatApp.discovery.get_peers() polling; no discovery code changes required)

**Presentation focus:** Discovery packets, broadcast/multicast comparison, NAT types, rendezvous signaling, hole-punching sequence.

**Remaining:** Capture and document real cross-network/NAT test evidence.

### Muhammad Ibrahim Khalil — Network Experiments & Wireshark

- [ ] LAN baseline environment prepared and documented with topology, interfaces, tool versions, commands, and run metadata
- [ ] `tc netem` typical-internet scenario completed
- [ ] Poor-mobile-network scenario completed
- [ ] Severe-network scenario completed
- [ ] `iperf3` measurements saved
- [ ] `ping` measurements saved
- [ ] Packet-loss and retransmission analysis completed
- [ ] Repeated, labeled CSV results saved under `experiments/results/` with raw data retained
- [ ] PCAP files saved under the experiment folders and checked for relevant PeerLink traffic
- [ ] Annotated Wireshark screenshots saved under `screenshots/wireshark/`
- [ ] Application screenshots coordinated with Hamza and saved under `screenshots/application/`

**Presentation focus:** Testbed, network conditions, TCP/UDP captures, retransmissions, packet behavior, screenshots.

**Remaining:** Entire network-experiment and packet-capture workstream.

### Muhammad Taha Rizwan — Performance Analysis & Final Report

- [ ] RTT and jitter calculations implemented and checked against hand-calculated examples
- [ ] Throughput, goodput, and packet-loss calculations implemented with documented units/definitions
- [ ] Measured and theoretical link utilization implemented with assumptions documented
- [ ] Analysis reads Ibrahim's documented CSV format and handles missing/invalid data clearly
- [ ] Labeled Matplotlib graphs generated from committed experiment data
- [ ] Measured-versus-theoretical comparison and written interpretation completed
- [ ] Final report includes methods, results, limitations, and references to committed evidence
- [ ] Presentation slides prepared from the verified checklist, with each section attributed to its owner
- [ ] Live demo plan includes startup, two-peer discovery/approval, chat, file transfer, and fallback screenshots/video evidence

**Presentation focus:** Metrics, formulas, graphs, measured/theoretical utilization, conclusions, live demonstration.

**Remaining:** Analysis implementation, experimental data, graphs, report, and presentation preparation.

### Shared Integration Status

- [x] Discovery branch work merged into `develop`
- [x] TCP chat and file-transfer branch work merged into `develop`
- [x] Peer discovery/chat request feature merged into `develop`
- [x] Existing discovery tests pass
- [ ] Reliable UDP work integrated
- [ ] PySide6 GUI integrated and verified with the TCP chat/file-transfer APIs
- [ ] Final application entry point and launcher completed
- [ ] Network experiment evidence completed
- [ ] Performance analysis completed
- [ ] Final demonstration rehearsal completed with a tested backup path if LAN/firewall behavior blocks the live demo
- [ ] Final stable release merged from `develop` to `main`

### Presentation Ownership Summary

| Section | Primary Presenter | Supporting Evidence |
|---------|-------------------|---------------------|
| Problem and architecture | Mubashir Ali | `docs/architecture.md` |
| PySide6 GUI | Muhammad Hamza | GUI source, two-peer demo, `screenshots/application/` |
| TCP design and chat | Hamid Khan | `src/transport/tcp/`, `src/application/chat.py` |
| File transfer | Hamid Khan | `src/application/file_transfer.py` |
| Reliable UDP design | Muhammad Hamza | `docs/protocol-specification.md`, `src/transport/udp/` |
| Discovery and NAT traversal | Mubashir Ali | `src/discovery/`, `tests/test_discovery.py` |
| Experiment setup and captures | Muhammad Ibrahim Khalil | `experiments/`, `screenshots/wireshark/` |
| Metrics and graphs | Muhammad Taha Rizwan | `analysis/`, `src/monitoring/` |
| Demonstration | Team | Working app, GUI, file transfer, and live network capture |