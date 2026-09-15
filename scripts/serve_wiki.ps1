<#
.SYNOPSIS
    Launches the local STK Attitude Designer documentation server at http://127.0.0.1:8000
.DESCRIPTION
    Activates the local virtual environment and runs MkDocs live reload server.
#>

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectDir = Split-Path -Parent $ScriptDir
$VenvPython = Join-Path $ProjectDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Virtual environment not found at $VenvPython. Using system python." -ForegroundColor Yellow
    $VenvPython = "python"
}

Write-Host "Starting STK Attitude Designer Local Wiki Server..." -ForegroundColor Cyan
& $VenvPython (Join-Path $ScriptDir "serve_wiki.py") $args

