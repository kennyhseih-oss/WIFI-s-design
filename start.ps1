$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$bundledPython = "C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$url = "http://127.0.0.1:8765/"

try {
    $health = Invoke-WebRequest -UseBasicParsing "$url/api/health" -TimeoutSec 2
    if ($health.StatusCode -eq 200) {
        Start-Process $url
        exit 0
    }
} catch {
    # The local service is not running yet.
}

if (Test-Path $bundledPython) {
    Start-Process -FilePath $bundledPython -ArgumentList @(Join-Path $projectRoot "server.py") -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectRoot "workspace_data\server.log") -RedirectStandardError (Join-Path $projectRoot "workspace_data\server-error.log")
    Start-Sleep -Seconds 2
    Start-Process $url
    exit 0
}

$python = Get-Command py -ErrorAction SilentlyContinue
if ($python) {
    Start-Process -FilePath $python.Source -ArgumentList @("-3", (Join-Path $projectRoot "server.py")) -WorkingDirectory $projectRoot
    Start-Sleep -Seconds 2
    Start-Process $url
    exit 0
}

$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    Start-Process -FilePath $python.Source -ArgumentList @(Join-Path $projectRoot "server.py") -WorkingDirectory $projectRoot
    Start-Sleep -Seconds 2
    Start-Process $url
    exit 0
}

Write-Host "No Python runtime was found. Please send a screenshot of this message." -ForegroundColor Red
Read-Host "Press Enter to close"
