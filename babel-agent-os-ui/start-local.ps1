#requires -Version 5.1
param(
    [string]$NpmPath = 'npm.cmd',
    [string]$BindHost = '127.0.0.1',
    [int]$Port = 52300
)

$ErrorActionPreference = 'Stop'
$UiDir = $PSScriptRoot
$InstallProxyConfigured = $false

function Configure-SystemProxyForInstall {
    if ($env:HTTP_PROXY -or $env:HTTPS_PROXY -or $env:ALL_PROXY) { return }
    try {
        $probeUrl = [Uri]'https://registry.npmmirror.com'
        $defaultProxy = [Net.WebRequest]::DefaultWebProxy
        if (-not $defaultProxy) { return }
        $proxyUri = $defaultProxy.GetProxy($probeUrl)
        if ($proxyUri -and $proxyUri.AbsoluteUri -ne $probeUrl.AbsoluteUri -and
            @('http', 'https') -contains $proxyUri.Scheme) {
            $env:HTTP_PROXY = $proxyUri.AbsoluteUri
            $env:HTTPS_PROXY = $proxyUri.AbsoluteUri
            $script:InstallProxyConfigured = $true
            Write-Host 'Windows system proxy detected; using it for frontend installation.'
        }
    } catch {
        Write-Host 'Could not read the Windows system proxy; continuing with direct network access.' -ForegroundColor Yellow
    }
}

function Clear-SystemProxyForInstall {
    if ($script:InstallProxyConfigured) {
        Remove-Item Env:HTTP_PROXY -ErrorAction SilentlyContinue
        Remove-Item Env:HTTPS_PROXY -ErrorAction SilentlyContinue
    }
}

Set-Location $UiDir
if (-not (Test-Path (Join-Path $UiDir 'node_modules\.bin\vite.cmd'))) {
    Write-Host 'Installing frontend packages; progress will appear below.'
    $registry = $env:NPM_CONFIG_REGISTRY
    if (-not $registry) { $registry = 'https://registry.npmjs.org' }
    Configure-SystemProxyForInstall
    try {
        & $NpmPath ci --prefer-offline --progress=true --loglevel=info --replace-registry-host=always --maxsockets=4 --fetch-retries=5 --fetch-retry-factor=2 --fetch-retry-mintimeout=2000 --fetch-retry-maxtimeout=30000 --registry $registry
    } finally {
        Clear-SystemProxyForInstall
    }
}

& $NpmPath run dev -- --host $BindHost --port $Port
