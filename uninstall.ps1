$ErrorActionPreference = 'Stop'
$app = Join-Path $env:LOCALAPPDATA 'NoirRemotePublic\app'
$startup = [Environment]::GetFolderPath('Startup')
foreach ($name in @('Noir Remote Public.lnk','Noir Remote Public Brightness.lnk')) {
    Remove-Item -LiteralPath (Join-Path $startup $name) -ErrorAction SilentlyContinue
}
# Match the dedicated virtual environment, not arbitrary Python processes.
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and ($_.CommandLine -like "*$app\.venv\Scripts\python.exe*" -or $_.CommandLine -like "*$app\.venv\Scripts\pythonw.exe*")
} | ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
Write-Host "Startup removed. Installed files and token retained under $env:LOCALAPPDATA\NoirRemotePublic; delete manually if desired."
