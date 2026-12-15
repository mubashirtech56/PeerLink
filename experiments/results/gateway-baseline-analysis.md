# Wi-Fi Gateway Baseline

Three measured runs targeted the active Wi-Fi default gateway at
`192.168.18.1`. Each run used 30 ICMP samples with a 2,000 ms timeout.

| Run | Samples | Replies | Loss | Average RTT | Mean absolute jitter |
|---:|---:|---:|---:|---:|---:|
| 1 | 30 | 30 | 0% | 1.133 ms | 0.276 ms |
| 2 | 30 | 30 | 0% | 1.033 ms | 0.069 ms |
| 3 | 30 | 30 | 0% | 3.133 ms | 4.414 ms |

Across all 90 samples, packet loss was 0% and average RTT was 1.767 ms.
Run 3 showed greater variation than runs 1 and 2.

This is a host-to-router Wi-Fi baseline. It is not a two-physical-device
PeerLink measurement and contains no application throughput result. Raw ping
output and per-run metadata are retained in `experiments/baseline/`; parsed
samples are retained beside this summary.
