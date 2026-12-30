[CmdletBinding(SupportsShouldProcess)]
param()

$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $exe = 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
    $args = '-NoProfile -NoExit -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
    Start-Process -FilePath $exe -ArgumentList $args -Verb RunAs -WorkingDirectory $PSScriptRoot
    return
}

if ($env:COMPUTERNAME -ine 'MAIN-PC') { throw 'This script must run on MAIN-PC.' }

$sshdPath = 'C:\Program Files\OpenSSH\sshd.exe'
if (-not (Test-Path -LiteralPath $sshdPath)) {
    $winget = '%LOCALAPPDATA%\Microsoft\WindowsApps\winget.exe'
    if (-not (Test-Path -LiteralPath $winget)) { throw 'winget.exe was not found for the approved MSI installation.' }
    & $winget install --id Microsoft.OpenSSH.Preview --exact --version 10.0.0.0 --source winget --accept-source-agreements --accept-package-agreements --disable-interactivity --override '/quiet /norestart ADDLOCAL=Server'
    if ($LASTEXITCODE -ne 0) { throw "Verified Microsoft OpenSSH MSI installation failed with winget exit code $LASTEXITCODE." }
}
$signature = Get-AuthenticodeSignature -FilePath $sshdPath
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
    throw "Installed sshd.exe signature verification failed: $($signature.Status), $($signature.SignerCertificate.Subject)"
}

$managedRule = 'DualPC-SSH-In'
if (-not (Get-NetFirewallRule -Name $managedRule -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name $managedRule -DisplayName 'Dual-PC SSH from MSI only' -Group 'Dual-PC Toolkit' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 22 -LocalAddress '192.168.77.1' -RemoteAddress '192.168.77.2' -InterfaceType Wired -Profile Any | Out-Null
}

Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP*' -ErrorAction SilentlyContinue |
    Where-Object Name -ne $managedRule |
    Disable-NetFirewallRule

Set-Service -Name sshd -StartupType Automatic
Start-Service -Name sshd

$rule = Get-NetFirewallRule -Name $managedRule
$address = $rule | Get-NetFirewallAddressFilter
$port = $rule | Get-NetFirewallPortFilter
[pscustomobject]@{
    Computer = $env:COMPUTERNAME
    Sshd = (Get-Service sshd).Status
    StartType = (Get-Service sshd).StartType
    FirewallEnabled = $rule.Enabled
    LocalAddress = $address.LocalAddress -join ','
    RemoteAddress = $address.RemoteAddress -join ','
    LocalPort = $port.LocalPort
    ServerBinary = $sshdPath
    AuthenticodeSigner = $signature.SignerCertificate.Subject
    PasswordAuthentication = 'Unchanged until key login is configured and tested'
}
