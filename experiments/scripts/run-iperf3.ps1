param(
    [Parameter(Mandatory = $true)]
    [string]$Server,

    [ValidateSet("baseline", "typical_internet", "poor_mobile", "severe")]
    [string]$Scenario = "baseline",

    [ValidateRange(1, 999)]
    [int]$Run = 1,

    [ValidateRange(1, 3600)]
    [int]$Seconds = 30,

    [ValidateRange(1, 65535)]
    [int]$Port = 5201
)

$ErrorActionPreference = "Stop"
if (-not (Get-Command iperf3 -ErrorAction SilentlyContinue)) {
    throw "iperf3 is not installed or is not on PATH. Install it on both peers first."
}

$runLabel = $Run.ToString("00")
$scenarioDirectory = Join-Path "experiments" $Scenario
$resultsDirectory = Join-Path "experiments" "results"
$rawPath = Join-Path $scenarioDirectory "iperf3-run-$runLabel.json"
$csvPath = Join-Path $resultsDirectory "$Scenario-iperf3-run-$runLabel.csv"

foreach ($path in @($rawPath, $csvPath)) {
    if (Test-Path -LiteralPath $path) {
        throw "Refusing to overwrite existing evidence: $path"
    }
}

New-Item -ItemType Directory -Force -Path $scenarioDirectory, $resultsDirectory | Out-Null
& iperf3 -c $Server -p $Port -t $Seconds --json | Set-Content -LiteralPath $rawPath -Encoding UTF8
if ($LASTEXITCODE -ne 0) {
    throw "iperf3 failed with exit code $LASTEXITCODE. Raw output was retained at $rawPath"
}

$result = Get-Content -LiteralPath $rawPath -Raw | ConvertFrom-Json
$row = [pscustomobject]@{
    scenario = $Scenario
    run = $Run
    server = $Server
    port = $Port
    duration_s = $result.end.sum_sent.seconds
    sent_bytes = $result.end.sum_sent.bytes
    sent_bits_per_second = $result.end.sum_sent.bits_per_second
    received_bytes = $result.end.sum_received.bytes
    received_bits_per_second = $result.end.sum_received.bits_per_second
    retransmits = $result.end.sum_sent.retransmits
    started_at = $result.start.timestamp.time
}
$row | Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding UTF8
Write-Host "Raw iperf3 output: $rawPath"
Write-Host "Parsed result: $csvPath"
