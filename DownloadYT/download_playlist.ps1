param(
    [string]$Url,
    [string]$Config,
    [string]$Output,
    [ValidateSet("mp4", "best", "audio", "mp3")]
    [string]$Mode,
    [string]$AudioQuality,
    [ValidateSet("", "chrome", "edge", "firefox", "brave", "opera", "vivaldi")]
    [string]$CookiesFromBrowser = "",
    [int]$PlaylistStart = 0,
    [int]$PlaylistEnd = 0,
    [string]$LimitRate = "",
    [string]$StatusFile,
    [switch]$DryRun,
    [switch]$NoDryRun,
    [switch]$StatusOnly,
    [switch]$SkipDownloaded,
    [switch]$Redownload
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$Script = Join-Path $Root "download_playlist.py"
$Requirements = Join-Path $Root "requirements.txt"
$env:PYTHONUTF8 = "1"

Set-Location $Root

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment..."
    python -m venv (Join-Path $Root ".venv")
}

Write-Host "Installing/updating dependencies..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r $Requirements

$PythonArgs = @($Script)

if ($PSBoundParameters.ContainsKey("Config") -and $Config -ne "") {
    $PythonArgs += @("--config", $Config)
}

if ($PSBoundParameters.ContainsKey("Url") -and $Url -ne "") {
    $PythonArgs += $Url
}

if ($PSBoundParameters.ContainsKey("Output") -and $Output -ne "") {
    $PythonArgs += @("--output", $Output)
}

if ($PSBoundParameters.ContainsKey("Mode") -and $Mode -ne "") {
    $PythonArgs += @("--mode", $Mode)
}

if ($PSBoundParameters.ContainsKey("AudioQuality") -and $AudioQuality -ne "") {
    $PythonArgs += @("--audio-quality", $AudioQuality)
}

if ($CookiesFromBrowser -ne "") {
    $PythonArgs += @("--cookies-from-browser", $CookiesFromBrowser)
}

if ($PlaylistStart -gt 0) {
    $PythonArgs += @("--playlist-start", $PlaylistStart)
}

if ($PlaylistEnd -gt 0) {
    $PythonArgs += @("--playlist-end", $PlaylistEnd)
}

if ($LimitRate -ne "") {
    $PythonArgs += @("--limit-rate", $LimitRate)
}

if ($PSBoundParameters.ContainsKey("StatusFile") -and $StatusFile -ne "") {
    $PythonArgs += @("--status-file", $StatusFile)
}

if ($DryRun) {
    $PythonArgs += "--dry-run"
}

if ($NoDryRun) {
    $PythonArgs += "--no-dry-run"
}

if ($StatusOnly) {
    $PythonArgs += "--status-only"
}

if ($SkipDownloaded) {
    $PythonArgs += "--skip-downloaded"
}

if ($Redownload) {
    $PythonArgs += "--redownload"
}

& $VenvPython @PythonArgs
