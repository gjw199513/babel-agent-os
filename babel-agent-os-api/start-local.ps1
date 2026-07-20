#requires -Version 5.1
param(
    [string]$UvPath = 'uv.exe',
    [string]$BindHost = '127.0.0.1',
    [int]$Port = 52301
)

$ErrorActionPreference = 'Stop'
$ApiDir = $PSScriptRoot

if (-not (Test-Path (Join-Path $ApiDir '.venv\Scripts\python.exe'))) {
    throw 'API environment is not ready. Run the root bootstrap script first.'
}

& $UvPath run --no-sync --project $ApiDir python (Join-Path $ApiDir 'scripts\prepare_embedding_model.py')
if ($LASTEXITCODE -ne 0) {
    throw 'Local embedding model preparation failed. Check the network/mirror settings and .runtime directory.'
}

& $UvPath run --no-sync --project $ApiDir flask --app app.http.app run --host $BindHost --port $Port --debug
