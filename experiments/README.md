# PeerLink Network Experiments

This directory contains the reproducible test plan and raw evidence for Ibrahim's
network-experiment work. Do not enter estimated or reference values in result
files: every result must come from a recorded command or packet capture.

## Testbed

Use two physical hosts on the same LAN for the baseline. A third Linux host (or
Linux router/bridge in the traffic path) applies `tc netem` for impaired runs.

| Host | Purpose | Required software |
|---|---|---|
| Peer A | PeerLink sender and measurement client | Python, PeerLink, ping, iperf3, Wireshark |
| Peer B | PeerLink receiver and iperf3 server | Python, PeerLink, iperf3, Wireshark |
| Emulator | Adds delay/loss/rate limits | Linux, iproute2 (`tc`) |

Record host names, OS versions, interface names, addresses, topology, tool
versions, commands, scenario, run number, and duration with every experiment.

## Scenario definitions

The committed profiles are project test settings, not claims about every real
network. Each impaired condition is applied in both directions on the emulator.

| Scenario | Delay | Jitter | Loss | Rate |
|---|---:|---:|---:|---:|
| `baseline` | none | none | none | unlimited |
| `typical_internet` | 50 ms | 10 ms | 0.5% | 20 Mbit/s |
| `poor_mobile` | 150 ms | 40 ms | 3% | 5 Mbit/s |
| `severe` | 300 ms | 100 ms | 10% | 1 Mbit/s |

Run each scenario at least three times. Use the same hosts, interface, payload,
run duration, and application steps so results are comparable.

## Before the first run

1. Install Python and the project requirements on both peers.
2. Install `iperf3` on both peers and Wireshark/TShark on the capture host.
3. On Linux, install `iproute2` and identify the emulator interface with
   `ip -br link`. Do not guess the interface name.
4. Synchronize clocks and record the topology in the scenario metadata.
5. Start Peer B with `python -m src.main --name PeerB --port 6001` and Peer A
   with `python -m src.main --name PeerA --port 6000`.
6. Verify discovery, connection approval, chat, and a file transfer before
   collecting the baseline.

## Run sequence

From PowerShell on Peer A:

```powershell
./experiments/scripts/collect-environment.ps1 -OutputPath experiments/baseline/environment-peer-a.json
./experiments/scripts/run-ping.ps1 -Target <PEER_B_IP> -Scenario baseline -Run 1 -Count 30
./experiments/scripts/run-iperf3.ps1 -Server <PEER_B_IP> -Scenario baseline -Run 1 -Seconds 30
```

On Peer B, start `iperf3 -s` before the throughput run. Repeat run numbers 2
and 3. Capture the PeerLink exchange using the command in
[`capture-guide.md`](capture-guide.md).

For an impaired run, apply the matching profile on each Linux emulator egress
interface used by Peer A-to-B and B-to-A traffic:

```bash
sudo ./experiments/scripts/netem.sh apply typical_internet eth0
sudo ./experiments/scripts/netem.sh show typical_internet eth0
# Repeat for the second routed interface (for example, eth1).
# Run ping, iperf3, PeerLink chat/file transfer, and capture traffic.
sudo ./experiments/scripts/netem.sh clear typical_internet eth0
```

Always clear every modified interface after a run, including after an error.
Save the `show` output for both directions in that scenario's raw evidence.

## Evidence layout

Each scenario folder contains its own instructions and receives raw `.txt`,
`.json`, and `.pcapng` evidence. Parsed measurements go to
`experiments/results/*.csv`. Wireshark screenshots go to
`screenshots/wireshark/` and must identify the scenario and run.

The scripts refuse to overwrite existing evidence. Choose a new run number if
a filename already exists.
