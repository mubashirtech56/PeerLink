param(
    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = "Stop"

if (Test-Path -LiteralPath $OutputPath) {
    throw "Refusing to overwrite existing evidence: $OutputPath"
}

$parent = Split-Path -Parent $OutputPath
if ($parent -and -not (Test-Path -LiteralPath $parent)) {
    New-Item -ItemType Directory -Path $parent | Out-Null
}

function Get-ToolVersion(
    [string]$Name,
    [string[]]$Arguments,
    [string[]]$CandidatePaths = @()
) {
    $explicitPath = $CandidatePaths |
        Where-Object { $_ -and (Test-Path -LiteralPath $_) } |
        Select-Object -First 1
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    $executablePath = if ($explicitPath) { $explicitPath } elseif ($command) {
        $command.Source
    } else {
        $null
    }
    if (-not $executablePath) {
        return [ordered]@{ installed = $false; path = $null; version = $null }
    }

    $versionText = $null
    try {
        $versionText = (& $executablePath @Arguments 2>&1 | Select-Object -First 1).ToString()
    } catch {
        $versionText = "version command failed: $($_.Exception.Message)"
    }
    return [ordered]@{ installed = $true; path = $executablePath; version = $versionText }
}

$adapterCollectionError = $null
$ipconfigFallback = $null
try {
    $adapters = @(Get-NetIPConfiguration -ErrorAction Stop | ForEach-Object {
        [ordered]@{
            interface_alias = $_.InterfaceAlias
            interface_index = $_.InterfaceIndex
            ipv4_addresses = @($_.IPv4Address | ForEach-Object { $_.IPAddress })
            ipv4_gateway = @($_.IPv4DefaultGateway | ForEach-Object { $_.NextHop })
            dns_servers = @($_.DNSServer.ServerAddresses)
        }
    })
} catch {
    $adapters = @()
    $adapterCollectionError = $_.Exception.Message
    $ipconfigFallback = (ipconfig.exe /all | Out-String).Trim()
}

$pythonCandidate = Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"
$iperfCandidate = Join-Path $env:LOCALAPPDATA "Programs\iperf3\iperf3.exe"

try {
    $osRecord = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop |
        Select-Object Caption, Version, BuildNumber, OSArchitecture
} catch {
    $osRecord = [ordered]@{
        caption = [System.Environment]::OSVersion.VersionString
        version = [System.Environment]::OSVersion.Version.ToString()
        build_number = [System.Environment]::OSVersion.Version.Build.ToString()
        os_architecture = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    }
}

$record = [ordered]@{
    captured_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    computer_name = $env:COMPUTERNAME
    os = $osRecord
    powershell_version = $PSVersionTable.PSVersion.ToString()
    adapters = @($adapters)
    adapter_collection_error = $adapterCollectionError
    ipconfig_fallback = $ipconfigFallback
    tools = [ordered]@{
        python = Get-ToolVersion "python" @("--version") @($pythonCandidate)
        iperf3 = Get-ToolVersion "iperf3" @("--version") @($iperfCandidate)
        tshark = Get-ToolVersion "tshark" @("--version")
        dumpcap = Get-ToolVersion "dumpcap" @("--version")
        ping = Get-ToolVersion "ping" @("-n", "1", "127.0.0.1")
        wsl = Get-ToolVersion "wsl" @("--version")
    }
    git_commit = (git rev-parse HEAD)
    git_branch = (git branch --show-current)
}

$record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding UTF8
Write-Host "Environment evidence written to $OutputPath"
