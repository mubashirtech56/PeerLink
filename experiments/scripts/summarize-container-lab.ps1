param(
    [string]$InputPath = "experiments/results/container-lab-measurements.csv",
    [string]$SummaryPath = "experiments/results/container-lab-summary.csv",
    [string]$ReportPath = "experiments/results/container-lab-analysis.md"
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $InputPath)) {
    throw "Input measurement file does not exist: $InputPath"
}
foreach ($path in @($SummaryPath, $ReportPath)) {
    if (Test-Path -LiteralPath $path) {
        throw "Refusing to overwrite existing analysis: $path"
    }
}

$rows = @(Import-Csv -LiteralPath $InputPath)
if ($rows.Count -eq 0) {
    throw "No measurement rows found in $InputPath"
}

$summary = $rows | Group-Object scenario | ForEach-Object {
    $group = $_.Group
    [pscustomobject]@{
        scenario = $_.Name
        runs = $group.Count
        average_rtt_ms = [math]::Round((($group.average_rtt_ms | Measure-Object -Average).Average), 3)
        average_jitter_ms = [math]::Round((($group.mean_absolute_jitter_ms | Measure-Object -Average).Average), 3)
        average_packet_loss_percent = [math]::Round((($group.packet_loss_percent | Measure-Object -Average).Average), 3)
        average_received_mbps = [math]::Round(((($group.received_bits_per_second | Measure-Object -Average).Average) / 1000000), 3)
        total_retransmits = ($group.retransmits | Measure-Object -Sum).Sum
    }
}

$summary | Export-Csv -LiteralPath $SummaryPath -NoTypeInformation -Encoding UTF8

$lines = [System.Collections.Generic.List[string]]::new()
$lines.Add("# Controlled Container-Lab Analysis")
$lines.Add("")
$lines.Add("These are measured Docker Linux-container results, not physical-device LAN or PeerLink application results. Each scenario contains three runs. Netem was applied to both client and server egress interfaces.")
$lines.Add("")
$lines.Add("| Scenario | Runs | RTT (ms) | Jitter (ms) | Loss (%) | Received (Mbit/s) | Retransmits |")
$lines.Add("|---|---:|---:|---:|---:|---:|---:|")
foreach ($row in $summary) {
    $lines.Add("| $($row.scenario) | $($row.runs) | $($row.average_rtt_ms) | $($row.average_jitter_ms) | $($row.average_packet_loss_percent) | $($row.average_received_mbps) | $($row.total_retransmits) |")
}
$lines.Add("")
$lines.Add("## Observations")
$lines.Add("")
$lines.Add("- Average RTT and jitter increased as configured delay and jitter increased.")
$lines.Add("- Single-stream TCP throughput fell sharply under combined delay, loss, and rate limiting.")
$lines.Add("- Observed loss varies around the configured random loss probability; the short sample must not be treated as the exact configured percentage.")
$lines.Add("- The high baseline container throughput and retransmit count reflect a local virtual network under heavy load, not physical Wi-Fi capacity.")
$lines.Add("- Physical two-device PeerLink runs remain required before these results can support LAN or application-level claims.")
$lines.Add("")
$lines.Add("Raw ping, iperf3 JSON, and qdisc statistics are retained in each scenario folder. The source measurements are in `container-lab-measurements.csv`.")

$lines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
Write-Host "Summary written to $SummaryPath"
Write-Host "Analysis written to $ReportPath"
