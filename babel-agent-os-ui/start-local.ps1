#requires -Version 5.1
param(
    [string]$NpmPath = 'npm.cmd',
    [string]$BindHost = '127.0.0.1',
    [int]$Port = 52300
)

$ErrorActionPreference = 'Stop'
$UiDir = $PSScriptRoot

Set-Location $UiDir
if (-not (Test-Path (Join-Path $UiDir 'node_modules\.bin\vite.cmd'))) {
    Write-Host 'Installing frontend packages; progress will appear below.'
    $registry = $env:NPM_CONFIG_REGISTRY
    if (-not $registry) { $registry = 'https://registry.npmjs.org' }
    & $NpmPath ci --prefer-offline --progress=true --loglevel=info --replace-registry-host=always --maxsockets=4 --fetch-retries=5 --fetch-retry-factor=2 --fetch-retry-mintimeout=2000 --fetch-retry-maxtimeout=30000 --registry $registry
}

& $NpmPath run dev -- --host $BindHost --port $Port
