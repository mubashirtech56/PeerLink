# Cross-Network NAT Traversal Evidence

> Replace this template with the actual two-device run data. Do not mark the task complete until evidence files and screenshots are attached.

## 1. Test Environment

| Field | Device A / Server | Device B |
|---|---|---|
| OS and version |  |  |
| Device model |  |  |
| Private IP |  |  |
| Public IP observed by rendezvous |  |  |
| NAT/router type |  |  |
| Network type | Wi-Fi / hotspot / ethernet | Wi-Fi / hotspot / ethernet |
| PeerLink peer ID |  |  |
| Firewall/antivirus |  |  |
| TCP/UDP local ports |  |  |

Rendezvous server public host:
Date/time (UTC):
PeerLink commit:
Test command/set:

## 2. Rendezvous and Endpoint Exchange

Record JSON output or screenshots for both devices.

| Result | Device A | Device B |
|---|---|---|
| Registration ACK |  |  |
| Mapped IP |  |  |
| Mapped port |  |  |
| Target endpoint |  |  |
| Connection request |  |  |

## 3. Hole-Punch Result

| Test | Result | Notes |
|---|---|---|
| Same-LAN UDP discovery | Pass / Fail / Not applicable |  |
| Rendezvous registration | Pass / Fail |  |
| Endpoint exchange | Pass / Fail |  |
| Bidirectional PUNCH_SYN/PUNCH_ACK | Pass / Fail |  |
| Direct UDP data exchange after punch | Pass / Fail |  |
| TCP chat/file fallback | Pass / Fail / Not tested |  |

Attempts:
Interval:
Timeout:
Elapsed time:
Outcome:

## 4. Packet/Evidence Capture

Attach:
- JSON output from `src/discovery/physical_nat_test.py` for both peers.
- Rendezvous server terminal log.
- Wireshark capture filtering UDP port `5004` and the mapped/hole-punch ports.
- Annotated screenshots showing registration, endpoint exchange, and punch success/failure.

Suggested Wireshark filters:

```text
udp.port == 5004
udp contains "PEERLINK"
```

## 5. Limitations

Examples:
- Symmetric NAT or CGNAT may change mapped ports by destination.
- Enterprise or mobile firewalls may block inbound UDP.
- UDP hole punching cannot traverse every NAT without a TURN/relay fallback.
- LAN broadcast discovery is not used across separate routed networks.

## 6. Conclusion

- Cross-network rendezvous:
- Direct NAT traversal:
- NAT type or observed behavior:
- Reproducible result:
- Remaining work:
