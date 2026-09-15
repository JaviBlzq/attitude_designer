[CmdletBinding()]
param(
    [string]$Python = ".venv-py39\Scripts\python.exe",
    [switch]$SkipTests,
    [switch]$NoClean,
    [switch]$SkipPyInstaller
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $repoRoot $Python
$buildPath = Join-Path $repoRoot "build"
$distPath = Join-Path $repoRoot "dist"
$releasePath = Join-Path $repoRoot "release"
$appPath = Join-Path $distPath "STK Attitude Designer"
$exePath = Join-Path $appPath "STK Attitude Designer.exe"

Push-Location $repoRoot
try {
    if (-not (Test-Path -LiteralPath $pythonPath)) { throw "Python not found: $pythonPath" }
    $actualVersion = & $pythonPath -c "import platform; print(platform.python_version())"
    if ($actualVersion -ne "3.9.4") { throw "Release build requires Python 3.9.4; found $actualVersion." }
    $version = & $pythonPath -c "from stk_attitude_designer import __version__; print(__version__)"
    $product = "STK-Attitude-Designer-v$version"

    if (-not $NoClean) {
        foreach ($target in @($buildPath, $distPath)) {
            if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
        }
    }
    New-Item -ItemType Directory -Force -Path $releasePath | Out-Null

    if (-not $SkipTests) {
        & $pythonPath -m pytest -q
        if ($LASTEXITCODE -ne 0) { throw "pytest failed." }
        & $pythonPath -m ruff check src tests scripts
        if ($LASTEXITCODE -ne 0) { throw "ruff failed." }
        & $pythonPath -m compileall -q src
        if ($LASTEXITCODE -ne 0) { throw "compileall failed." }
    }

    if (-not $SkipPyInstaller) {
        & $pythonPath -m PyInstaller --noconfirm --clean STKAttitudeDesigner.spec
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $exePath)) {
            throw "PyInstaller did not create the expected executable: $exePath"
        }
    }
    elseif (-not (Test-Path -LiteralPath $exePath)) {
        throw "Cannot skip PyInstaller because the executable does not exist: $exePath"
    }

    $binaryZip = Join-Path $releasePath "$product-win64.zip"
    if (Test-Path -LiteralPath $binaryZip) { Remove-Item -LiteralPath $binaryZip -Force }
    Compress-Archive -LiteralPath $appPath -DestinationPath $binaryZip -CompressionLevel Optimal

    & $pythonPath -m pip wheel . --no-deps --no-build-isolation --wheel-dir $releasePath
    if ($LASTEXITCODE -ne 0) { throw "Python wheel build failed." }

    $sourceZip = Join-Path $releasePath "$product-source.zip"
    if (Test-Path -LiteralPath ".git") {
        if (Test-Path -LiteralPath $sourceZip) { Remove-Item -LiteralPath $sourceZip -Force }
        & git archive --format=zip --output=$sourceZip HEAD
        if ($LASTEXITCODE -ne 0) { throw "git archive failed." }
    }

    $artifacts = Get-ChildItem -LiteralPath $releasePath -File | Where-Object Name -ne "SHA256SUMS.txt"
    $checksumPath = Join-Path $releasePath "SHA256SUMS.txt"
    $lines = foreach ($artifact in $artifacts) {
        $hash = Get-FileHash -Algorithm SHA256 -LiteralPath $artifact.FullName
        "$($hash.Hash.ToLowerInvariant())  $($artifact.Name)"
    }
    Set-Content -LiteralPath $checksumPath -Value $lines -Encoding ascii
    Write-Host "Release staged in $releasePath"
}
finally {
    Pop-Location
}
