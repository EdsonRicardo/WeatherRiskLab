$ErrorActionPreference = 'Stop'
$backend = $null
$frontend = $null

try {
    $backend = & (Join-Path $PSScriptRoot 'start-backend.ps1') -Background
    $frontend = & (Join-Path $PSScriptRoot 'start-frontend.ps1') -Background

    while (-not $backend.WaitForExit(250) -and -not $frontend.HasExited) {}

    if ($backend.HasExited -and $backend.ExitCode -ne 0) {
        throw "The backend exited with code $($backend.ExitCode)."
    }
    if ($frontend.HasExited -and $frontend.ExitCode -ne 0) {
        throw "The frontend exited with code $($frontend.ExitCode)."
    }
} finally {
    foreach ($service in @($frontend, $backend)) {
        if ($null -ne $service -and -not $service.HasExited) {
            Stop-Process -InputObject $service -ErrorAction SilentlyContinue
        }
    }
}
