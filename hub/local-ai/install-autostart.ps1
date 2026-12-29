# Creates a Startup-folder shortcut so the local model bridge starts at sign-in, then starts it now.
# Undo: delete the shortcut "Local AI bridge" from the folder that opens with  shell:startup
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'Local AI bridge.lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = "$env:LOCALAPPDATA\Programs\Python\Python312\pythonw.exe"
$shortcut.Arguments = '"' + (Join-Path $PSScriptRoot 'bridge.py') + '"'
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Local model bridge on 127.0.0.1:9931'
$shortcut.Save()
"Created: $link"
# Launch through Explorer so the bridge does not belong to the app that ran this script.
explorer.exe $link
