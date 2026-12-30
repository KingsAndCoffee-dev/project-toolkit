# Installs the verified Orca 1.4.324 for this user, with usage data turned off first.
$setup = 'C:\Users\you\Downloads\orca-1.4.324\orca-windows-setup.exe'
$want = '1d3471e78a89ebb2cb3aa6a0990fdc835322b3edb01a1ecf2ee6d1340eece095'
if ((Get-FileHash $setup -Algorithm SHA256).Hash -ne $want) { throw 'Installer changed since it was checked; not installing.' }
foreach ($name in 'DO_NOT_TRACK', 'ORCA_TELEMETRY_DISABLED') {
    [Environment]::SetEnvironmentVariable($name, '1', 'User')
    Set-Item "env:$name" '1'
}
Start-Process -Wait -FilePath $setup -ArgumentList '/S'
Get-ChildItem "$env:LOCALAPPDATA\Programs" -Filter *.exe -Recurse -Depth 3 | Where-Object FullName -Match 'orca' | ForEach-Object FullName
Write-Output 'install-orca: done'
