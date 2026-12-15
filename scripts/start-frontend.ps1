param([switch]$Background)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $projectRoot 'frontend'
$vite = Join-Path $frontendRoot 'node_modules\vite\bin\vite.js'
$node = (Get-Command node.exe -CommandType Application).Source
$viteOptions = @('--host', '127.0.0.1', '--port', '5173', '--strictPort')

if (-not [System.IO.File]::Exists($vite)) {
    throw 'Install the frontend dependencies first.'
}

if ($Background) {
    $processArgs = @('"{0}"' -f $vite) + @('"{0}"' -f $frontendRoot) + $viteOptions
    Start-Process -FilePath $node -ArgumentList $processArgs -NoNewWindow -PassThru
} else {
    & $node $vite $frontendRoot @viteOptions
    if ($LASTEXITCODE -ne 0) {
        throw "The frontend exited with code $LASTEXITCODE."
    }
}
