$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Host "Creating TaskFlow virtual environment..." -ForegroundColor Cyan
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment. Install Python 3.10+ and retry." }
}

Write-Host "Installing/checking free open-source requirements..." -ForegroundColor Cyan
& $Python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Check your internet connection and run the script again." }

Write-Host "Starting TaskFlow at http://127.0.0.1:8000" -ForegroundColor Green
& $Python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
