# Wireshark Capture Guide

Capture on the interface that carries traffic between the two physical peers.
Record the interface name in the scenario metadata.

PeerLink uses TCP 5000 (or the selected GUI port) and UDP 5001-5004. When the
two demo peers use TCP 6000 and 6001, use this capture filter:

```text
tcp portrange 6000-6001 or tcp port 5000 or udp portrange 5001-5004
```

With Dumpcap installed, start a capture before discovery and stop it after the
file transfer finishes:

```powershell
dumpcap -i <INTERFACE_NUMBER> -f "tcp portrange 6000-6001 or tcp port 5000 or udp portrange 5001-5004" -w experiments/baseline/baseline-run-01.pcapng
```

Useful Wireshark display filters:

```text
tcp.port in {5000 6000 6001} || udp.port in {5001 5002 5003 5004}
tcp.analysis.retransmission || tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack || tcp.analysis.lost_segment
udp.port == 5002
udp.port == 5003
udp.port == 5004
```

For each scenario, save screenshots showing:

1. Discovery traffic and source/destination addresses.
2. TCP handshake and PeerLink application traffic.
3. File-transfer traffic and any retransmissions/duplicate ACKs.
4. UDP rendezvous or hole-punch traffic when tested.
5. Wireshark Statistics > Conversations or I/O Graphs with units visible.

Name screenshots `<scenario>-run-<NN>-<observation>.png`. Add a short note in
the scenario README stating packet numbers, the filter used, and what the image
demonstrates. A screenshot without its corresponding PCAP is not sufficient
evidence.
