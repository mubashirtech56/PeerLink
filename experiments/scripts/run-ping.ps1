param(
    [Parameter(Mandatory = $true)]
    [string]$Target,

    [ValidateSet("baseline", "typical_internet", "poor_mobile", "severe")]
    [string]$Scenario = "baseline",

    [ValidateRange(1, 999)]
    [int]$Run = 1,

    [ValidateRange(1, 10000)]
    [int]$Count = 30,

    [ValidateRange(100, 60000)]
    [int]$TimeoutMs = 2000
)

$ErrorActionPreference = "Stop"
$runLabel = $Run.ToString("00")
$scenarioDirectory = Join-Path "experiments" $Scenario
$resultsDirectory = Join-Path "experiments" "results"
$rawPath = Join-Path $scenarioDirectory "ping-run-$runLabel.txt"
$metadataPath = Join-Path $scenarioDirectory "ping-run-$runLabel.metadata.json"
$csvPath = Join-Path $resultsDirectory "$Scenario-ping-run-$runLabel.csv"

foreach ($path in @($rawPath, $metadataPath, $csvPath)) {
    if (Test-Path -LiteralPath $path) {
        throw "Refusing to overwrite existing evidence: $path"
    }
}

New-Item -ItemType Directory -Force -Path $scenarioDirectory, $resultsDirectory | Out-Null
$started = (Get-Date).ToUniversalTime()
$output = & ping.exe -n $Count -w $TimeoutMs $Target 2>&1
$exitCode = $LASTEXITCODE
$finished = (Get-Date).ToUniversalTime()
$output | Set-Content -LiteralPath $rawPath -Encoding UTF8

$samples = [System.Collections.Generic.List[object]]::new()
$sampleNumber = 0
foreach ($line in $output) {
    $text = $line.ToString()
    if ($text -match "TTL=") {
        $sampleNumber++
        $rtt = $null
        if ($text -match "time<1ms") {
            $rtt = 0.5
        } elseif ($text -match "time[=<]([0-9]+)ms") {
            $rtt = [double]$Matches[1]
        }
        $samples.Add([pscustomobject]@{
            scenario = $Scenario
            run = $Run
            sample = $sampleNumber
            target = $Target
            rtt_ms = $rtt
            status = "reply"
        })
    } elseif ($text -match "timed out|unreachable") {
        $sampleNumber++
        $samples.Add([pscustomobject]@{
            scenario = $Scenario
            run = $Run
            sample = $sampleNumber
            target = $Target
            rtt_ms = $null
            status = "no_reply"
        })
    }
}

if ($samples.Count -gt 0) {
    $samples | Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding UTF8
} else {
    '"scenario","run","sample","target","rtt_ms","status"' |
        Set-Content -LiteralPath $csvPath -Encoding UTF8
}
$metadata = [ordered]@{
    scenario = $Scenario
    run = $Run
    target = $Target
    requested_samples = $Count
    parsed_samples = $samples.Count
    timeout_ms = $TimeoutMs
    command = "ping.exe -n $Count -w $TimeoutMs $Target"
    started_at_utc = $started.ToString("o")
    finished_at_utc = $finished.ToString("o")
    exit_code = $exitCode
    raw_output = $rawPath
    parsed_output = $csvPath
}
$metadata | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $metadataPath -Encoding UTF8

Write-Host "Raw ping output: $rawPath"
Write-Host "Parsed samples: $csvPath"
Write-Host "Run metadata: $metadataPath"
if ($exitCode -ne 0) {
    Write-Warning "ping exited with code $exitCode; retain the files as failure evidence."
}
