# Parsed Experiment Results

Only machine-generated or directly measured CSV files belong here. Keep raw
ping output, iperf3 JSON, qdisc statistics, and PCAPNG files in their scenario
folders so every processed value can be traced to its source.

`run-ping.ps1` produces one row per reply or timeout with scenario, run, sample,
target, RTT in milliseconds, and status. `run-iperf3.ps1` records duration,
bytes, bits per second, and TCP retransmissions from iperf3 JSON. Do not edit
measured rows to match expected values.
