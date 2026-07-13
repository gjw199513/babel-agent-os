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
    Write-Host 'Installing frontend dependencies...'
    $registry = $env:NPM_CONFIG_REGISTRY
    if (-not $registry) { $registry = 'https://registry.npmjs.org' }
    & $NpmPath ci --registry $registry
}

& $NpmPath run dev -- --host $BindHost --port $Port
