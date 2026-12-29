$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Get-ServiceState([string]$Name) {
    $service = Get-Service -Name $Name -ErrorAction SilentlyContinue
    if ($service) { return $service.Status.ToString() }
    'Not installed'
}

function Get-SyncthingState {
    $result = [ordered]@{ Installed = $false; Running = $false; Connected = $false; FolderState = 'Unavailable'; Files = 0; Bytes = 0 }
    $configPath = Join-Path $env:LOCALAPPDATA 'Syncthing\config.xml'
    if (-not (Test-Path -LiteralPath $configPath)) { return [pscustomobject]$result }
    $result.Installed = $true
    $result.Running = [bool](Get-Process syncthing -ErrorAction SilentlyContinue)
    if (-not $result.Running) { return [pscustomobject]$result }
    try {
        [xml]$config = Get-Content -LiteralPath $configPath -Raw
        $headers = @{ 'X-API-Key' = $config.configuration.gui.apikey }
        $connections = Invoke-RestMethod -Uri 'http://127.0.0.1:8384/rest/system/connections' -Headers $headers -TimeoutSec 2
        $result.Connected = @($connections.connections.psobject.Properties.Value | Where-Object connected).Count -gt 0
        $db = Invoke-RestMethod -Uri 'http://127.0.0.1:8384/rest/db/status?folder=studio-active-projects' -Headers $headers -TimeoutSec 2
        $result.FolderState = [string]$db.state
        $result.Files = [int64]$db.globalFiles
        $result.Bytes = [int64]$db.globalBytes
    } catch {
        $result.FolderState = 'API unavailable'
    }
    [pscustomobject]$result
}

$os = Get-CimInstance Win32_OperatingSystem
$computer = Get-CimInstance Win32_ComputerSystem
$processors = Get-CimInstance Win32_Processor
$cpu = [math]::Round(($processors | Measure-Object LoadPercentage -Average).Average, 0)
$memoryUsed = [math]::Round((1 - ($os.FreePhysicalMemory / $os.TotalVisibleMemorySize)) * 100, 1)
$drives = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Sort-Object DeviceID | ForEach-Object {
    [pscustomobject]@{
        Name = $_.DeviceID
        TotalGB = [math]::Round($_.Size / 1GB, 1)
        FreeGB = [math]::Round($_.FreeSpace / 1GB, 1)
        UsedPercent = if ($_.Size) { [math]::Round((1 - $_.FreeSpace / $_.Size) * 100, 1) } else { 0 }
    }
})
$directAdapter = Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object {
    $_.Status -eq 'Up' -and (Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress -like '192.168.77.*'
} | Select-Object -First 1
$directIp = if ($directAdapter) { (Get-NetIPAddress -InterfaceIndex $directAdapter.ifIndex -AddressFamily IPv4).IPAddress } else { $null }
$linkGbps = 0
if ($directAdapter) {
    $linkText = [string]$directAdapter.LinkSpeed
    if ($linkText -match '^([\d.]+)\s+Gbps$') { $linkGbps = [double]$matches[1] }
    elseif ($linkText -match '^([\d.]+)\s+Mbps$') { $linkGbps = [math]::Round(([double]$matches[1] / 1000), 3) }
}
$networkStats = if ($directAdapter) { Get-NetAdapterStatistics -Name $directAdapter.Name -ErrorAction SilentlyContinue } else { $null }
$gpuNames = @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name -Unique)
$gpuPercent = $null
$nvidiaSmi = @(
    (Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue).Source,
    "$env:SystemRoot\System32\nvidia-smi.exe",
    "$env:ProgramFiles\NVIDIA Corporation\NVSMI\nvidia-smi.exe"
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if ($nvidiaSmi) {
    $load = & $nvidiaSmi --query-gpu=utilization.gpu --format=csv,noheader,nounits 2>$null | Select-Object -First 1
    if ($load -match '^\s*(\d+)') { $gpuPercent = [int]$matches[1] }
} else {
    try {
        $samples = (Get-Counter '\GPU Engine(*engtype_3D)\Utilization Percentage' -ErrorAction Stop).CounterSamples
        if ($samples) { $gpuPercent = [math]::Min(100, [math]::Round(($samples | Measure-Object CookedValue -Sum).Sum, 0)) }
    } catch {}
}
$developmentProcesses = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
    $_.ProcessName -match '^(code|node|python|pythonw|git|dotnet|cargo|rustc|docker|msbuild)$'
})
$backupStatusPath = if ($env:COMPUTERNAME -eq 'MAIN-PC') {
    "D:\Studio-Shared\Backups\backup-status-$env:COMPUTERNAME.json"
} else {
    "Z:\Backups\backup-status-$env:COMPUTERNAME.json"
}
$backupStatus = if (Test-Path -LiteralPath $backupStatusPath) {
    try {
        $status = Get-Content -LiteralPath $backupStatusPath -Raw | ConvertFrom-Json
        [pscustomobject]@{ State=[string]$status.State; LastRun=[string]$status.LastRun; Message=[string]$status.Message }
    } catch { [pscustomobject]@{ State='Invalid status'; LastRun=$null } }
} else { [pscustomobject]@{ State='Not configured'; LastRun=$null } }
$smb = if ($env:COMPUTERNAME -eq 'MAIN-PC') {
    if (Get-SmbShare -Name 'Studio-Shared' -ErrorAction SilentlyContinue) { 'Sharing' } else { 'Unavailable' }
} else {
    if (Test-Path 'Z:\') { 'Z: mapped' } elseif (Get-SmbMapping -LocalPath 'Z:' -ErrorAction SilentlyContinue) { 'Mapped, disconnected' } else { 'Not mapped' }
}

[pscustomobject]@{
    Computer = $env:COMPUTERNAME
    Online = $true
    CpuPercent = $cpu
    MemoryPercent = $memoryUsed
    MemoryGB = [math]::Round($computer.TotalPhysicalMemory / 1GB, 1)
    UptimeHours = [math]::Round(((Get-Date) - $os.LastBootUpTime).TotalHours, 1)
    Drives = $drives
    DirectIPv4 = $directIp
    LinkGbps = $linkGbps
    ReceivedBytes = if ($networkStats) { [int64]$networkStats.ReceivedBytes } else { 0 }
    SentBytes = if ($networkStats) { [int64]$networkStats.SentBytes } else { 0 }
    GPU = [pscustomobject]@{ Names=$gpuNames; Percent=$gpuPercent }
    Development = [pscustomobject]@{ ActiveProcesses=$developmentProcesses.Count; Names=@($developmentProcesses.ProcessName | Sort-Object -Unique) }
    Backup = $backupStatus
    SSH = Get-ServiceState 'sshd'
    SMB = $smb
    Syncthing = Get-SyncthingState
} | ConvertTo-Json -Depth 6 -Compress
