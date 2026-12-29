# Ollama 0.40.25's default CUDA backend crashes on the RTX 3060 Ti; use cuda_v12 instead.
# Undo (for example after an Ollama update):
#   [Environment]::SetEnvironmentVariable('OLLAMA_LLM_LIBRARY', $null, 'User')   then restart Ollama.
[Environment]::SetEnvironmentVariable('OLLAMA_LLM_LIBRARY', 'cuda_v12', 'User')
"OLLAMA_LLM_LIBRARY = " + [Environment]::GetEnvironmentVariable('OLLAMA_LLM_LIBRARY', 'User')

# Restart the normal Ollama app only. The bridge's own server (port 11500) is left alone.
$app = Get-CimInstance Win32_Process -Filter "Name = 'ollama app.exe'"
foreach ($a in $app) {
    Get-CimInstance Win32_Process -Filter "ParentProcessId = $($a.ProcessId)" | ForEach-Object { taskkill /T /F /PID $_.ProcessId | Out-Null }
    Stop-Process -Id $a.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2
explorer.exe "$env:LOCALAPPDATA\Programs\Ollama\ollama app.exe"
"Ollama restarted"
