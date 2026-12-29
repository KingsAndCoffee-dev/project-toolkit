[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('msi-direct','main-pc-direct')][string]$PeerAlias,
    [int]$Port = 8765
)

$ErrorActionPreference = 'Stop'
$dashboardRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$nodeStatusScript = Join-Path $dashboardRoot 'Get-NodeStatus.ps1'
$indexPath = Join-Path $dashboardRoot 'index.html'
$ssh = 'C:\Windows\System32\OpenSSH\ssh.exe'
$cache = $null
$cacheAt = [datetime]::MinValue
$stateRoot = Join-Path $env:LOCALAPPDATA 'StudioDashboard'
$historyPath = Join-Path $stateRoot 'history.jsonl'
$historyAt = [datetime]::MinValue
$sessionToken = [guid]::NewGuid().ToString('N')

function Get-Alerts($Nodes) {
    $alerts = @()
    foreach ($node in @($Nodes)) {
        if (-not $node.Online) {
            $alerts += [pscustomobject]@{ Severity='critical'; Node=$node.Computer; Message='Node telemetry is offline.' }
            continue
        }
        foreach ($drive in @($node.Drives)) {
            if ($drive.FreeGB -lt 15 -or $drive.UsedPercent -ge 90) {
                $alerts += [pscustomobject]@{ Severity='warning'; Node=$node.Computer; Message="$($drive.Name) has $($drive.FreeGB) GB free." }
            }
        }
        if ($node.SSH -ne 'Running') { $alerts += [pscustomobject]@{ Severity='critical'; Node=$node.Computer; Message='SSH service is not running.' } }
        if (-not $node.Syncthing.Connected) { $alerts += [pscustomobject]@{ Severity='warning'; Node=$node.Computer; Message='Syncthing peer is disconnected.' } }
        if ($node.Backup.State -in @('Failed','Warning','Not configured','Invalid status')) {
            $alerts += [pscustomobject]@{ Severity='warning'; Node=$node.Computer; Message="Backup: $($node.Backup.State)." }
        } elseif ($node.Backup.LastRun) {
            try {
                if (((Get-Date) - [datetime]$node.Backup.LastRun).TotalHours -gt 36) {
                    $alerts += [pscustomobject]@{ Severity='warning'; Node=$node.Computer; Message='Last backup is more than 36 hours old.' }
                }
            } catch {}
        }
    }
    @($alerts)
}

function Add-HistorySample($Data) {
    if (((Get-Date) - $script:historyAt).TotalMinutes -lt 5) { return }
    New-Item -ItemType Directory -Path $stateRoot -Force | Out-Null
    $sample = [pscustomobject]@{
        At = $Data.GeneratedAt
        Nodes = @($Data.Nodes | Where-Object Online | ForEach-Object {
            [pscustomobject]@{ Computer=$_.Computer; CPU=$_.CpuPercent; GPU=$_.GPU.Percent; Memory=$_.MemoryPercent; Received=$_.ReceivedBytes; Sent=$_.SentBytes }
        })
    }
    ($sample | ConvertTo-Json -Depth 5 -Compress) | Add-Content -LiteralPath $historyPath -Encoding UTF8
    $script:historyAt = Get-Date
    if ((Get-Item -LiteralPath $historyPath).Length -gt 20MB) {
        $cutoff = (Get-Date).AddDays(-30)
        $kept = @(Get-Content -LiteralPath $historyPath | Where-Object {
            try { [datetime](($_ | ConvertFrom-Json).At) -ge $cutoff } catch { $false }
        })
        $kept | Set-Content -LiteralPath $historyPath -Encoding UTF8
    }
}

function Get-DashboardData {
    $local = (& $nodeStatusScript | ConvertFrom-Json)
    $peer = $null
    $errorText = $null
    try {
        $remoteCommand = "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File %LOCALAPPDATA%\StudioDashboard\Get-NodeStatus.ps1"
        $raw = & $ssh -o BatchMode=yes -o ConnectTimeout=3 -o StrictHostKeyChecking=yes $PeerAlias $remoteCommand 2>&1
        if ($LASTEXITCODE -ne 0) { throw ($raw -join ' ') }
        $peer = ($raw -join "`n") | ConvertFrom-Json
    } catch {
        $errorText = $_.Exception.Message
        $peer = [pscustomobject]@{ Computer = if ($PeerAlias -eq 'msi-direct') { 'MSI' } else { 'MAIN-PC' }; Online = $false }
    }
    $peerIPv4 = if ($PeerAlias -eq 'msi-direct') { '192.168.77.2' } else { '192.168.77.1' }
    $latency = $null
    try { $latency = [math]::Round((Test-Connection -ComputerName $peerIPv4 -Count 1 -ErrorAction Stop).ResponseTime, 1) } catch {}
    $nodes = @($local, $peer)
    $data = [pscustomobject]@{
        GeneratedAt = (Get-Date).ToString('o')
        Viewer = $env:COMPUTERNAME
        LatencyMs = $latency
        PeerError = $errorText
        Nodes = $nodes
        Alerts = @(Get-Alerts $nodes)
    }
    Add-HistorySample $data
    $data
}

function Write-Response {
    param($Client, [int]$Status, [string]$ContentType, [byte[]]$Body)
    $reason = if ($Status -eq 200) { 'OK' } elseif ($Status -eq 403) { 'Forbidden' } else { 'Not Found' }
    $header = "HTTP/1.1 $Status $reason`r`nContent-Type: $ContentType`r`nContent-Length: $($Body.Length)`r`nCache-Control: no-store`r`nConnection: close`r`n`r`n"
    $stream = $Client.GetStream()
    $headerBytes = [Text.Encoding]::ASCII.GetBytes($header)
    $stream.Write($headerBytes, 0, $headerBytes.Length)
    $stream.Write($Body, 0, $Body.Length)
    $stream.Flush()
    $Client.Close()
}

$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
$listener.Start()
try {
    while ($true) {
        $client = $listener.AcceptTcpClient()
        try {
            $reader = New-Object IO.StreamReader($client.GetStream(), [Text.Encoding]::ASCII, $false, 1024, $true)
            $requestLine = $reader.ReadLine()
            $headers = @{}
            while ($line = $reader.ReadLine()) {
                if ($line -match '^([^:]+):\s*(.*)$') { $headers[$matches[1].ToLowerInvariant()] = $matches[2] }
            }
            $method = if ($requestLine -match '^(GET|POST)\s+') { $matches[1] } else { 'GET' }
            $path = if ($requestLine -match '^(?:GET|POST)\s+([^\s]+)') { $matches[1].Split('?')[0] } else { '/' }
            if ($path -eq '/api/status') {
                if (-not $cache -or ((Get-Date) - $cacheAt).TotalSeconds -gt 4) {
                    $cache = Get-DashboardData | ConvertTo-Json -Depth 8 -Compress
                    $cacheAt = Get-Date
                }
                Write-Response $client 200 'application/json; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes($cache))
            } elseif ($path -eq '/api/history') {
                $history = if (Test-Path -LiteralPath $historyPath) {
                    @(Get-Content -LiteralPath $historyPath -Tail 576 | ForEach-Object { try { $_ | ConvertFrom-Json } catch {} })
                } else { @() }
                Write-Response $client 200 'application/json; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject @($history) -Depth 6 -Compress)))
            } elseif ($path -eq '/api/session') {
                Write-Response $client 200 'application/json; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes((@{ Token=$sessionToken } | ConvertTo-Json -Compress)))
            } elseif ($method -eq 'POST' -and $path -like '/api/action/*') {
                $originOkay = -not $headers.ContainsKey('origin') -or $headers.origin -match '^http://127\.0\.0\.1:8765$'
                if (-not $originOkay -or $headers['x-studio-token'] -cne $sessionToken) {
                    Write-Response $client 403 'application/json; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes('{"ok":false,"message":"Forbidden"}'))
                } else {
                    $action = $path.Substring('/api/action/'.Length)
                    if ($action -eq 'syncthing-start') {
                        Start-ScheduledTask -TaskName 'Studio-Syncthing' -ErrorAction Stop
                        $message = 'Syncthing start requested.'
                    } elseif ($action -eq 'backup-run') {
                        Start-ScheduledTask -TaskName 'Studio-VersionedBackup' -ErrorAction Stop
                        $message = 'Backup task started.'
                    } else { throw 'Unknown dashboard action.' }
                    Write-Response $client 200 'application/json; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes((@{ok=$true;message=$message} | ConvertTo-Json -Compress)))
                }
            } elseif ($path -eq '/' -or $path -eq '/index.html') {
                Write-Response $client 200 'text/html; charset=utf-8' ([IO.File]::ReadAllBytes($indexPath))
            } else {
                Write-Response $client 404 'text/plain; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes('Not found'))
            }
        } catch { try { $client.Close() } catch {} }
    }
} finally {
    $listener.Stop()
}
