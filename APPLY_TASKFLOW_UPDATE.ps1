param(
    [Parameter(Mandatory = $true)]
    [string]$TargetPath
)

$ErrorActionPreference = "Stop"
$SourceRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$TargetPath = [System.IO.Path]::GetFullPath($TargetPath)

if (-not (Test-Path -LiteralPath $TargetPath -PathType Container)) {
    throw "Target project folder does not exist: $TargetPath"
}

Write-Host "Applying TaskFlow Professional update..." -ForegroundColor Cyan
Write-Host "Source: $SourceRoot"
Write-Host "Target: $TargetPath"

& robocopy $SourceRoot $TargetPath /E /R:1 /W:1 /XD .git .venv venv env node_modules instance __pycache__ /XF .env *.db *.sqlite *.sqlite3 *.log
$CopyCode = $LASTEXITCODE
if ($CopyCode -ge 8) {
    throw "File copy failed (Robocopy exit code $CopyCode)."
}

Write-Host "TaskFlow files updated successfully." -ForegroundColor Green
Write-Host "Local .env, instance data, Git history, and virtual environments were preserved."
Write-Host "Next: cd `"$TargetPath`" and run .\RUN_TASKFLOW.ps1"
