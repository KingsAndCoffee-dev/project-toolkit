[CmdletBinding()]
param(
    [int]$KeyTestTimeoutMinutes = 10
)

$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$isElevated = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isElevated) {
    $exe = 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
    $args = '-NoProfile -NoExit -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -KeyTestTimeoutMinutes ' + $KeyTestTimeoutMinutes
    Start-Process -FilePath $exe -ArgumentList $args -Verb RunAs -WorkingDirectory $PSScriptRoot
    return
}

if ($env:COMPUTERNAME -ine 'MSI') { throw 'This bootstrap must run on MSI.' }
$interactiveUser = $env:USERNAME
$publicKeyPath = Join-Path $PSScriptRoot 'config\main-pc-dualpc.pub'
if (-not (Test-Path -LiteralPath $publicKeyPath)) { throw "Missing public key: $publicKeyPath" }
$publicKey = (Get-Content -LiteralPath $publicKeyPath -Raw).Trim()
if ($publicKey -notmatch '^ssh-ed25519\s+[A-Za-z0-9+/=]+') { throw 'The bundled Main-PC public key is invalid.' }

$sshd = 'C:\Program Files\OpenSSH\sshd.exe'
if (-not (Test-Path -LiteralPath $sshd)) {
    $winget = "C:\Users\$interactiveUser\AppData\Local\Microsoft\WindowsApps\winget.exe"
    if (-not (Test-Path -LiteralPath $winget)) { throw 'winget.exe was not found for the approved MSI installation.' }
    & $winget install --id Microsoft.OpenSSH.Preview --exact --version 10.0.0.0 --source winget --accept-source-agreements --accept-package-agreements --disable-interactivity --override '/quiet /norestart ADDLOCAL=Server'
    if ($LASTEXITCODE -ne 0) { throw "Verified Microsoft OpenSSH MSI installation failed with winget exit code $LASTEXITCODE." }
}
$signature = Get-AuthenticodeSignature -FilePath $sshd
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
    throw "Installed sshd.exe signature verification failed: $($signature.Status), $($signature.SignerCertificate.Subject)"
}

$managedRule = 'DualPC-SSH-In'
if (-not (Get-NetFirewallRule -Name $managedRule -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name $managedRule -DisplayName 'Dual-PC SSH from Main-PC only' -Group 'Dual-PC Toolkit' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 22 -LocalAddress '192.168.77.2' -RemoteAddress '192.168.77.1' -InterfaceType Wired -Profile Any | Out-Null
}
Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP*' -ErrorAction SilentlyContinue |
    Where-Object Name -ne $managedRule |
    Disable-NetFirewallRule

$accountName = "$env:COMPUTERNAME\$interactiveUser"
$isAdministrator = [bool](Get-LocalGroupMember -Group 'Administrators' | Where-Object Name -ieq $accountName)
if ($isAdministrator) {
    $authorizedKeys = 'C:\ProgramData\ssh\administrators_authorized_keys'
    $authorizedLine = 'from="192.168.77.1" ' + $publicKey
    Set-Content -LiteralPath $authorizedKeys -Value $authorizedLine -Encoding ascii
    & icacls.exe $authorizedKeys /inheritance:r /grant:r 'SYSTEM:F' 'Administrators:F' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Failed to secure administrators_authorized_keys ACL.' }
} else {
    $sshDirectory = "C:\Users\$interactiveUser\.ssh"
    New-Item -ItemType Directory -Path $sshDirectory -Force | Out-Null
    $authorizedKeys = Join-Path $sshDirectory 'authorized_keys'
    $authorizedLine = 'from="192.168.77.1" ' + $publicKey
    Set-Content -LiteralPath $authorizedKeys -Value $authorizedLine -Encoding ascii
    & icacls.exe $sshDirectory /inheritance:r /grant:r "${accountName}:(OI)(CI)F" 'SYSTEM:(OI)(CI)F' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Failed to secure user SSH directory ACL.' }
}

Set-Service -Name sshd -StartupType Automatic
Start-Service -Name sshd
& $sshd -t
if ($LASTEXITCODE -ne 0) { throw 'Initial sshd configuration validation failed.' }
$hostKey = 'C:\ProgramData\ssh\ssh_host_ed25519_key.pub'
$hostFingerprint = & 'C:\Windows\System32\OpenSSH\ssh-keygen.exe' -lf $hostKey -E sha256
Write-Host "MSI ED25519 host-key fingerprint: $hostFingerprint"

$marker = "C:\Users\$interactiveUser\.ssh\dualpc-key-test.ok"
New-Item -ItemType Directory -Path (Split-Path $marker -Parent) -Force | Out-Null
if (Test-Path -LiteralPath $marker) { Remove-Item -LiteralPath $marker -Force }
Write-Host "SSH is listening only for 192.168.77.1. Waiting up to $KeyTestTimeoutMinutes minutes for Main-PC key-only verification marker: $marker"

$deadline = (Get-Date).AddMinutes($KeyTestTimeoutMinutes)
while ((Get-Date) -lt $deadline -and -not (Test-Path -LiteralPath $marker)) {
    Start-Sleep -Seconds 2
}
if (-not (Test-Path -LiteralPath $marker)) {
    throw 'Timed out before key verification. Password authentication remains unchanged; rerun after coordinating the test.'
}

function Set-SshdDirective {
    param([string]$Path,[string]$Name,[string]$Value)
    $lines = [Collections.Generic.List[string]](Get-Content -LiteralPath $Path)
    $matchIndex = $lines.Count
    for ($i=0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^\s*Match\s+') { $matchIndex=$i; break }
    }
    $found = $false
    for ($i=0; $i -lt $matchIndex; $i++) {
        if ($lines[$i] -match ('^\s*#?\s*' + [regex]::Escape($Name) + '\s+')) {
            $lines[$i] = "$Name $Value"
            $found = $true
            break
        }
    }
    if (-not $found) { $lines.Insert($matchIndex, "$Name $Value") }
    Set-Content -LiteralPath $Path -Value $lines -Encoding ascii
}

$configPath = 'C:\ProgramData\ssh\sshd_config'
$backupPath = 'C:\ProgramData\ssh\sshd_config.dualpc-before-hardening'
Copy-Item -LiteralPath $configPath -Destination $backupPath -Force
Set-SshdDirective -Path $configPath -Name 'Subsystem' -Value 'sftp "C:/Program Files/OpenSSH/sftp-server.exe"'
Set-SshdDirective -Path $configPath -Name 'PubkeyAuthentication' -Value 'yes'
Set-SshdDirective -Path $configPath -Name 'PasswordAuthentication' -Value 'no'
Set-SshdDirective -Path $configPath -Name 'KbdInteractiveAuthentication' -Value 'no'
Set-SshdDirective -Path $configPath -Name 'PermitEmptyPasswords' -Value 'no'
& $sshd -t -f $configPath
if ($LASTEXITCODE -ne 0) {
    Copy-Item -LiteralPath $backupPath -Destination $configPath -Force
    throw 'Hardened sshd_config failed validation; original configuration restored.'
}
Restart-Service -Name sshd
Remove-Item -LiteralPath $marker -Force
Write-Host 'MSI OpenSSH hardened successfully. Password and keyboard-interactive login are disabled. Keep this window open for the final Main-PC key-only retest.'
