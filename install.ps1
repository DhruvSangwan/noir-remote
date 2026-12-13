$ErrorActionPreference = 'Stop'
$app = Join-Path $env:LOCALAPPDATA 'NoirRemotePublic\app'
$port = if ($env:NOIR_PORT) { [int]$env:NOIR_PORT } else { 8765 }
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw "Port $port is already in use. Stop the other server or configure NOIR_PORT." }
New-Item -ItemType Directory -Force $app | Out-Null
Copy-Item "$PSScriptRoot\noir" $app -Recurse -Force
Copy-Item "$PSScriptRoot\brightness_tray.pyw", "$PSScriptRoot\requirements.txt" $app -Force
py -3.12 -m venv "$app\.venv"
if ($LASTEXITCODE) { throw 'Virtual environment creation failed' }
$python = "$app\.venv\Scripts\python.exe"
& $python -m pip install -r "$app\requirements.txt"
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
@"
Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = "$app"
shell.Run """$python"" -m noir", 0, False
"@ | Set-Content -Encoding Unicode "$app\start.vbs"
$shell = New-Object -ComObject WScript.Shell
$startup = [Environment]::GetFolderPath('Startup')
$link = $shell.CreateShortcut("$startup\Noir Remote Public.lnk")
$link.TargetPath = "$env:WINDIR\System32\wscript.exe"
$link.Arguments = '"' + "$app\start.vbs" + '"'
$link.WorkingDirectory = $app
$link.Save()
$link = $shell.CreateShortcut("$startup\Noir Remote Public Brightness.lnk")
$link.TargetPath = "$app\.venv\Scripts\pythonw.exe"
$link.Arguments = '"' + "$app\brightness_tray.pyw" + '"'
$link.WorkingDirectory = $app
$link.Save()
Write-Host 'Startup configured. Launch manually from the installed directory to obtain your private URL, or sign out and back in.'
Write-Host "Installed at $app"
