[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('MSI','MainPC')][string]$Target,
    [Parameter(Mandatory)][ValidateSet('Status','Network')][string]$Task
)

$ErrorActionPreference='Stop'
$alias=if($Target -eq 'MSI'){'msi-direct'}else{'main-pc-direct'}
$commands=@{
    Status = '$ProgressPreference=''SilentlyContinue'';$os=Get-CimInstance Win32_OperatingSystem;$cs=Get-CimInstance Win32_ComputerSystem;[pscustomobject]@{Computer=$env:COMPUTERNAME;User=[Security.Principal.WindowsIdentity]::GetCurrent().Name;UptimeHours=[math]::Round(((Get-Date)-$os.LastBootUpTime).TotalHours,1);MemoryUsedPercent=[math]::Round((1-$os.FreePhysicalMemory/$os.TotalVisibleMemorySize)*100,1);Sshd=(Get-Service sshd).Status.ToString()}|ConvertTo-Json -Compress'
    Network = '$ProgressPreference=''SilentlyContinue'';Get-NetIPConfiguration|Where-Object {$_.IPv4Address}|Select-Object InterfaceAlias,@{n="IPv4";e={$_.IPv4Address.IPAddress}},@{n="Gateway";e={$_.IPv4DefaultGateway.NextHop}}|ConvertTo-Json -Compress'
}
$encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($commands[$Task]))
& 'C:\Windows\System32\OpenSSH\ssh.exe' -o BatchMode=yes -o StrictHostKeyChecking=yes $alias powershell.exe -NoProfile -NonInteractive -OutputFormat Text -EncodedCommand $encoded
if($LASTEXITCODE -ne 0){throw "Remote task $Task failed on $Target with exit code $LASTEXITCODE."}
