[CmdletBinding()]
param([int]$KeyTestTimeoutMinutes = 10)

$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $exe = 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
    $args = '-NoProfile -NoExit -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -KeyTestTimeoutMinutes ' + $KeyTestTimeoutMinutes
    Start-Process -FilePath $exe -ArgumentList $args -Verb RunAs -WorkingDirectory $PSScriptRoot
    return
}
if ($env:COMPUTERNAME -ine 'MAIN-PC') { throw 'This script must run on MAIN-PC.' }

$publicKey = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config\msi-dualpc.pub') -Raw).Trim()
if ($publicKey -notmatch '^ssh-ed25519\s+[A-Za-z0-9+/=]+') { throw 'MSI public key is invalid.' }
$authorizedKeys = 'C:\ProgramData\ssh\administrators_authorized_keys'
Set-Content -LiteralPath $authorizedKeys -Value ('from="192.168.77.2" ' + $publicKey) -Encoding ascii
& icacls.exe $authorizedKeys /inheritance:r /grant:r 'SYSTEM:F' 'Administrators:F' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Failed to secure administrators_authorized_keys ACL.' }

function Set-SshdLine {
    param([string]$Path,[string]$Pattern,[string]$Replacement)
    $lines = [Collections.Generic.List[string]](Get-Content -LiteralPath $Path)
    $matchIndex = $lines.Count
    for ($i=0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^\s*Match\s+') { $matchIndex=$i; break } }
    $found=$false
    for ($i=0; $i -lt $matchIndex; $i++) { if ($lines[$i] -match $Pattern) { $lines[$i]=$Replacement; $found=$true; break } }
    if (-not $found) { $lines.Insert($matchIndex,$Replacement) }
    Set-Content -LiteralPath $Path -Value $lines -Encoding ascii
}

$configPath='C:\ProgramData\ssh\sshd_config'
$backup='C:\ProgramData\ssh\sshd_config.dualpc-before-hardening'
Copy-Item -LiteralPath $configPath -Destination $backup -Force
Set-SshdLine $configPath '^\s*Subsystem\s+sftp\s+' 'Subsystem sftp "C:/Program Files/OpenSSH/sftp-server.exe"'
$sshd='C:\Program Files\OpenSSH\sshd.exe'
& $sshd -t -f $configPath
if($LASTEXITCODE -ne 0){Copy-Item $backup $configPath -Force;throw 'SFTP configuration validation failed; original restored.'}
Restart-Service sshd
$fingerprint=& 'C:\Program Files\OpenSSH\ssh-keygen.exe' -lf 'C:\ProgramData\ssh\ssh_host_ed25519_key.pub' -E sha256
Write-Host "MAIN-PC ED25519 host-key fingerprint: $fingerprint"

$marker='C:\Users\you\.ssh\dualpc-reverse-key-test.ok'
if(Test-Path $marker){Remove-Item $marker -Force}
Write-Host "Waiting up to $KeyTestTimeoutMinutes minutes for MSI reverse key-only verification marker: $marker"
$deadline=(Get-Date).AddMinutes($KeyTestTimeoutMinutes)
while((Get-Date)-lt $deadline -and -not(Test-Path $marker)){Start-Sleep -Seconds 2}
if(-not(Test-Path $marker)){throw 'Reverse key test timed out. Password authentication remains unchanged.'}

Set-SshdLine $configPath '^\s*#?\s*PubkeyAuthentication\s+' 'PubkeyAuthentication yes'
Set-SshdLine $configPath '^\s*#?\s*PasswordAuthentication\s+' 'PasswordAuthentication no'
Set-SshdLine $configPath '^\s*#?\s*KbdInteractiveAuthentication\s+' 'KbdInteractiveAuthentication no'
Set-SshdLine $configPath '^\s*#?\s*PermitEmptyPasswords\s+' 'PermitEmptyPasswords no'
& $sshd -t -f $configPath
if($LASTEXITCODE -ne 0){Copy-Item $backup $configPath -Force;throw 'Hardened config failed validation; original restored.'}
Restart-Service sshd
Remove-Item $marker -Force
Write-Host 'Main-PC OpenSSH hardened successfully. Password and keyboard-interactive login are disabled.'
