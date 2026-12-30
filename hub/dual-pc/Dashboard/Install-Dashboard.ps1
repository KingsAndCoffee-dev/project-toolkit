[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('msi-direct','main-pc-direct')][string]$PeerAlias)

$ErrorActionPreference = 'Stop'
$source = Split-Path -Parent $MyInvocation.MyCommand.Path
$target = Join-Path $env:LOCALAPPDATA 'StudioDashboard'
New-Item -ItemType Directory -Path $target -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $source 'Get-NodeStatus.ps1') -Destination $target -Force
Copy-Item -LiteralPath (Join-Path $source 'Start-Dashboard.ps1') -Destination $target -Force
Copy-Item -LiteralPath (Join-Path $source 'index.html') -Destination $target -Force

$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$target\Start-Dashboard.ps1`" -PeerAlias $PeerAlias"
$account = "$env:COMPUTERNAME\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute $powershell -Argument $arguments
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $account
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Stop-ScheduledTask -TaskName 'Studio-Dashboard' -ErrorAction SilentlyContinue
$deadline = (Get-Date).AddSeconds(10)
while ((Get-ScheduledTask -TaskName 'Studio-Dashboard' -ErrorAction SilentlyContinue).State -eq 'Running' -and (Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 250
}
$deadline = (Get-Date).AddSeconds(10)
while ((Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 250
}
Start-Sleep -Seconds 1
Register-ScheduledTask -TaskName 'Studio-Dashboard' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName 'Studio-Dashboard'
$deadline = (Get-Date).AddSeconds(10)
do {
    Start-Sleep -Milliseconds 500
    $listening = Test-NetConnection -ComputerName 127.0.0.1 -Port 8765 -InformationLevel Quiet -WarningAction SilentlyContinue
} until ($listening -or (Get-Date) -ge $deadline)
if (-not $listening) { throw 'Dashboard did not start on localhost:8765.' }
[pscustomobject]@{ Computer=$env:COMPUTERNAME; URL='http://127.0.0.1:8765'; Peer=$PeerAlias; Task='Studio-Dashboard' } | ConvertTo-Json -Compress
