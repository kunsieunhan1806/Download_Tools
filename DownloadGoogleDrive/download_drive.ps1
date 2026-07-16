$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$DefaultPython = Join-Path $Root ".venv\Scripts\python.exe"
$Script = Join-Path $Root "download_drive.py"
$Requirements = Join-Path $Root "requirements.txt"
$env:PYTHONUTF8 = "1"

$Python = $DefaultPython
if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host "Creating Python virtual environment..."
    python -m venv (Join-Path $Root ".venv")
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

Write-Host "Installing/verifying dependencies..."
& $Python -m pip install --disable-pip-version-check -r $Requirements
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python $Script @args
exit $LASTEXITCODE
