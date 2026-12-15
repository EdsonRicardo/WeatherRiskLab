param([switch]$Background)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$serverArgs = @(
    '-m', 'uvicorn', 'weather_risk_lab.api.main:app',
    '--host', '127.0.0.1', '--port', '8000'
)

if (-not [System.IO.File]::Exists($python)) {
    throw 'Create the Python virtual environment and install the backend first.'
}

if ($Background) {
    Start-Process -FilePath $python -ArgumentList $serverArgs -NoNewWindow -PassThru
} else {
    & $python @serverArgs
    if ($LASTEXITCODE -ne 0) {
        throw "The backend exited with code $LASTEXITCODE."
    }
}
