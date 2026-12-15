# Controlled Container-Lab Analysis

These are measured Docker Linux-container results, not physical-device LAN or PeerLink application results. Each scenario contains three runs. Netem was applied to both client and server egress interfaces.

| Scenario | Runs | RTT (ms) | Jitter (ms) | Loss (%) | Received (Mbit/s) | Retransmits |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 3 | 0.164 | 0.084 | 0 | 3734.238 | 13010 |
| typical_internet | 3 | 101.85 | 19.668 | 1.667 | 5.4 | 40 |
| poor_mobile | 3 | 303.8 | 57.146 | 8.333 | 0.525 | 30 |
| severe | 3 | 560.376 | 164.251 | 25 | 0.186 | 49 |

## Observations

- Average RTT and jitter increased as configured delay and jitter increased.
- Single-stream TCP throughput fell sharply under combined delay, loss, and rate limiting.
- Observed loss varies around the configured random loss probability; the short sample must not be treated as the exact configured percentage.
- The high baseline container throughput and retransmit count reflect a local virtual network under heavy load, not physical Wi-Fi capacity.
- Physical two-device PeerLink runs remain required before these results can support LAN or application-level claims.

Raw ping, iperf3 JSON, and qdisc statistics are retained in each scenario folder. The source measurements are in container-lab-measurements.csv.
