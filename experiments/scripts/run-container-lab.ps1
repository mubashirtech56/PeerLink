param(
    [ValidateRange(1, 20)]
    [int]$Runs = 3,

    [ValidateRange(1, 120)]
    [int]$IperfSeconds = 5,

    [ValidateRange(1, 100)]
    [int]$PingCount = 20
)

$ErrorActionPreference = "Stop"
$image = "alpine:3.20"
$labId = [guid]::NewGuid().ToString("N").Substring(0, 8)
$network = "peerlink-netem-$labId"
$client = "peerlink-client-$labId"
$server = "peerlink-server-$labId"
$resultsPath = "experiments/results/container-lab-measurements.csv"
$metadataPath = "experiments/results/container-lab-metadata.json"

foreach ($path in @($resultsPath, $metadataPath)) {
    if (Test-Path -LiteralPath $path) {
        throw "Refusing to overwrite existing evidence: $path"
    }
}

$scenarios = [ordered]@{
    baseline = @()
    typical_internet = @("delay", "50ms", "10ms", "distribution", "normal", "loss", "0.5%", "rate", "20mbit")
    poor_mobile = @("delay", "150ms", "40ms", "distribution", "normal", "loss", "3%", "rate", "5mbit")
    severe = @("delay", "300ms", "100ms", "distribution", "normal", "loss", "10%", "rate", "1mbit")
}

function Invoke-Docker([string[]]$DockerArguments) {
    $previousErrorPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $output = & docker @DockerArguments 2>&1
    $exitCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorPreference
    if ($exitCode -ne 0) {
        throw "docker $($DockerArguments -join ' ') failed:`n$($output -join "`n")"
    }
    return $output
}

function Set-Netem([string]$Container, [string[]]$Profile) {
    if ($Profile.Count -eq 0) {
        & docker exec $Container sh -c "tc qdisc del dev eth0 root 2>/dev/null || true" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Could not clear netem in $Container" }
    } else {
        Invoke-Docker (@("exec", $Container, "tc", "qdisc", "replace", "dev", "eth0", "root", "netem") + $Profile) | Out-Null
    }
}

$rows = [System.Collections.Generic.List[object]]::new()
$startedAt = (Get-Date).ToUniversalTime()

try {
    Invoke-Docker @("network", "create", $network) | Out-Null
    Invoke-Docker @("run", "-d", "--name", $server, "--network", $network, "--cap-add", "NET_ADMIN", $image, "sleep", "infinity") | Out-Null
    Invoke-Docker @("run", "-d", "--name", $client, "--network", $network, "--cap-add", "NET_ADMIN", $image, "sleep", "infinity") | Out-Null

    foreach ($container in @($client, $server)) {
        Invoke-Docker @("exec", $container, "apk", "add", "--no-cache", "iperf3", "iproute2", "iputils") | Out-Null
    }
    Invoke-Docker @("exec", "-d", $server, "iperf3", "-s") | Out-Null
    Start-Sleep -Seconds 1

    foreach ($entry in $scenarios.GetEnumerator()) {
        $scenario = $entry.Key
        $profile = [string[]]$entry.Value
        $scenarioDirectory = Join-Path "experiments" $scenario
        New-Item -ItemType Directory -Force -Path $scenarioDirectory | Out-Null

        Set-Netem $client $profile
        Set-Netem $server $profile
        $qdiscPath = Join-Path $scenarioDirectory "container-qdisc.txt"
        if (Test-Path -LiteralPath $qdiscPath) {
            throw "Refusing to overwrite existing evidence: $qdiscPath"
        }
        @(
            "client ($client)",
            (Invoke-Docker @("exec", $client, "tc", "-s", "qdisc", "show", "dev", "eth0") -join "`n"),
            "server ($server)",
            (Invoke-Docker @("exec", $server, "tc", "-s", "qdisc", "show", "dev", "eth0") -join "`n")
        ) | Set-Content -LiteralPath $qdiscPath -Encoding UTF8

        for ($run = 1; $run -le $Runs; $run++) {
            $runLabel = $run.ToString("00")
            $pingPath = Join-Path $scenarioDirectory "container-ping-run-$runLabel.txt"
            $iperfPath = Join-Path $scenarioDirectory "container-iperf3-run-$runLabel.json"
            foreach ($path in @($pingPath, $iperfPath)) {
                if (Test-Path -LiteralPath $path) {
                    throw "Refusing to overwrite existing evidence: $path"
                }
            }

            $previousErrorPreference = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            $pingOutput = & docker exec $client ping -c $PingCount -W 2 $server 2>&1
            $pingExit = $LASTEXITCODE
            $ErrorActionPreference = $previousErrorPreference
            $pingOutput | Set-Content -LiteralPath $pingPath -Encoding UTF8
            $rtts = [System.Collections.Generic.List[double]]::new()
            foreach ($line in $pingOutput) {
                if ($line.ToString() -match "time=([0-9.]+) ms") {
                    $rtts.Add([double]$Matches[1])
                }
            }
            $averageRtt = if ($rtts.Count -gt 0) {
                ($rtts | Measure-Object -Average).Average
            } else { $null }
            $jitter = if ($rtts.Count -gt 1) {
                $differences = for ($index = 1; $index -lt $rtts.Count; $index++) {
                    [math]::Abs($rtts[$index] - $rtts[$index - 1])
                }
                ($differences | Measure-Object -Average).Average
            } else { $null }

            $previousErrorPreference = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            $iperfOutput = & docker exec $client iperf3 -c $server -t $IperfSeconds --json 2>&1
            $iperfExit = $LASTEXITCODE
            $ErrorActionPreference = $previousErrorPreference
            if ($iperfExit -ne 0) {
                $iperfOutput | Set-Content -LiteralPath $iperfPath -Encoding UTF8
                throw "iperf3 failed for $scenario run $run"
            }
            $iperfOutput | Set-Content -LiteralPath $iperfPath -Encoding UTF8
            $iperf = ($iperfOutput -join "`n") | ConvertFrom-Json

            $rows.Add([pscustomobject]@{
                lab = "docker-container"
                scenario = $scenario
                run = $run
                ping_requested = $PingCount
                ping_replies = $rtts.Count
                packet_loss_percent = [math]::Round((($PingCount - $rtts.Count) / $PingCount) * 100, 3)
                average_rtt_ms = if ($null -ne $averageRtt) { [math]::Round($averageRtt, 3) } else { $null }
                mean_absolute_jitter_ms = if ($null -ne $jitter) { [math]::Round($jitter, 3) } else { $null }
                ping_exit_code = $pingExit
                iperf_duration_s = $iperf.end.sum_sent.seconds
                sent_bytes = $iperf.end.sum_sent.bytes
                sent_bits_per_second = $iperf.end.sum_sent.bits_per_second
                received_bytes = $iperf.end.sum_received.bytes
                received_bits_per_second = $iperf.end.sum_received.bits_per_second
                retransmits = $iperf.end.sum_sent.retransmits
                ping_raw = $pingPath
                iperf_raw = $iperfPath
            })
        }
    }

    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $resultsPath) | Out-Null
    $rows | Export-Csv -LiteralPath $resultsPath -NoTypeInformation -Encoding UTF8
    $metadata = [ordered]@{
        evidence_scope = "Controlled Docker container lab; not a physical-device LAN test"
        started_at_utc = $startedAt.ToString("o")
        finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
        git_branch = (git branch --show-current)
        git_commit = (git rev-parse HEAD)
        docker_server_version = (docker version --format "{{.Server.Version}}")
        image = $image
        runs_per_scenario = $Runs
        iperf_seconds = $IperfSeconds
        ping_count = $PingCount
        impairment_direction = "Both client and server egress interfaces"
        profiles = $scenarios
        result_csv = $resultsPath
    }
    $metadata | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $metadataPath -Encoding UTF8
    Write-Host "Container lab completed: $resultsPath"
} finally {
    $previousErrorPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    foreach ($container in @($client, $server)) {
        & docker rm -f $container 2>$null | Out-Null
    }
    & docker network rm $network 2>$null | Out-Null
    $ErrorActionPreference = $previousErrorPreference
}
