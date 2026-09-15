[CmdletBinding()]
param(
    [string]$Python = "python",
    [switch]$Install
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"

Push-Location $repoRoot
try {
    if (-not (Test-Path -LiteralPath $venvPython)) {
        $version = & $Python -c "import platform; print(platform.python_version())"
        if ($version -ne "3.9.4") {
            throw "Python 3.9.4 is required to create the supported work-PC environment; found $version."
        }
        & $Python -m venv .venv
        $Install = $true
    }

    $venvVersion = & $venvPython -c "import platform; print(platform.python_version())"
    if ($venvVersion -ne "3.9.4") {
        throw ".venv uses Python $venvVersion; recreate it with Python 3.9.4."
    }

    if ($Install) {
        & $venvPython -m pip install -U "pip<26"
        & $venvPython -m pip install -r requirements-py39.txt
        & $venvPython -m pip install -e . --no-deps
    }

    & $venvPython -m stk_attitude_designer
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
