# Creates a Startup-folder shortcut so the orchestrator starts at sign-in, then starts it now.
# It runs the released copy, not the source folder. Undo: delete "DSM Orchestrator" in  shell:startup
$app = Join-Path $env:USERPROFILE '.dsm-orchestrator\app\run.py'
if (-not (Test-Path -LiteralPath $app)) { throw 'Release the orchestrator first: python orchestrator\run.py release' }
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'DSM Orchestrator.lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = "$env:LOCALAPPDATA\Programs\Python\Python312\pythonw.exe"
$shortcut.Arguments = "`"$app`" serve"
$shortcut.WorkingDirectory = Split-Path $app
$shortcut.Description = 'DSM Orchestrator on http://127.0.0.1:8770'
$shortcut.Save()
"Created: $link"
# Desktop icon: starts the app if it is not running, then opens it in its own window.
$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'DSM.lnk'
$open = (New-Object -ComObject WScript.Shell).CreateShortcut($desk)
$open.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$open.Arguments = '-NoProfile -WindowStyle Hidden -Command "if (-not (Get-NetTCPConnection -LocalPort 8770 -State Listen -ErrorAction SilentlyContinue)) { Invoke-Item (Join-Path ([Environment]::GetFolderPath(''Startup'')) ''DSM Orchestrator.lnk''); Start-Sleep 4 }; Start-Process msedge ''--app=http://127.0.0.1:8770''"'
$open.WindowStyle = 7
$open.Description = 'Open the DSM dashboard'
$open.IconLocation = "$env:SystemRoot\System32\imageres.dll,109"
$open.Save()
"Created: $desk"
# Launch through Explorer so it does not belong to the app that ran this script.
explorer.exe $link
