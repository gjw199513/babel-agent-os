#requires -Version 5.1

$ErrorActionPreference = 'Stop'
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ApiDir = Join-Path $RootDir 'babel-agent-os-api'
$UiDir = Join-Path $RootDir 'babel-agent-os-ui'
$RuntimeDir = Join-Path $RootDir '.runtime'
$LogDir = Join-Path $RuntimeDir 'logs'
$StartupLog = Join-Path $LogDir 'startup.log'
$ApiUrl = 'http://127.0.0.1:52301/runtime/bootstrap-status'
$UiUrl = 'http://127.0.0.1:52300'
$BootstrapProxyVariables = @('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NPM_CONFIG_PROXY', 'NPM_CONFIG_HTTPS_PROXY')
$BootstrapProxyOriginalValues = @{}

# Keep one easy-to-find diagnostic file for the latest launch attempt. It is
# intentionally overwritten on every start so users only need to send one
# stable path to the developer when startup fails.
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$TranscriptStarted = $false
try {
    Start-Transcript -Path $StartupLog -Force | Out-Null
    $TranscriptStarted = $true
} catch {
    Write-Host "Could not start startup logging: $($_.Exception.Message)" -ForegroundColor Yellow
}

# Keep the bootstrap toolchain and its caches inside this project.
$env:UV_PYTHON_INSTALL_DIR = Join-Path $RuntimeDir 'python'
$env:UV_PYTHON_BIN_DIR = Join-Path $RuntimeDir 'python-bin'
$env:UV_CACHE_DIR = Join-Path $RuntimeDir 'uv-cache'
$env:UV_HTTP_TIMEOUT = '180'
$env:UV_HTTP_CONNECT_TIMEOUT = '30'
$env:UV_HTTP_RETRIES = '8'
$env:NPM_CONFIG_CACHE = Join-Path $RuntimeDir 'npm-cache'
$env:HF_HOME = Join-Path $RuntimeDir 'huggingface'

function Step([string]$Number, [string]$Message) {
    Write-Host ""
    Write-Host "[$Number/9] $Message" -ForegroundColor Cyan
}

function Test-Http([string]$Url) {
    try {
        $null = Invoke-WebRequest -UseBasicParsing -Uri $Url -Method Get -TimeoutSec 6 -MaximumRedirection 3
        return $true
    } catch {
        return $false
    }
}

function Test-GlobalNetwork {
    $networkOverride = $env:BABEL_AGENT_OS_NETWORK
    if (-not $networkOverride) { $networkOverride = $env:BABEL_AGENT_OS_REGION }
    if ($networkOverride -eq 'global') { return $true }
    if ($networkOverride -eq 'cn') { return $false }
    return (Test-Http 'https://www.google.com/generate_204') -and
        (Test-Http 'https://huggingface.co/api/models/nomic-ai/nomic-embed-text-v1.5')
}

function Get-WindowsBrowserProxy([Uri]$Target) {
    try {
        $settings = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction SilentlyContinue
        if ($settings -and $settings.ProxyEnable -eq 1 -and $settings.ProxyServer) {
            $proxyText = [string]$settings.ProxyServer
            $selected = ($proxyText -split ';' | Where-Object { $_ -match '^https?=' } | Select-Object -First 1)
            if (-not $selected) { $selected = ($proxyText -split ';' | Select-Object -First 1) }
            $proxyText = ($selected -replace '^https?=', '').Trim()
            if ($proxyText -and $proxyText -notmatch '^https?://') { $proxyText = "http://$proxyText" }
            $fixedProxy = [Uri]$proxyText
            if ($fixedProxy.Host) { return $fixedProxy }
        }

        $defaultProxy = [Net.WebRequest]::DefaultWebProxy
        if ($defaultProxy) {
            $proxyUri = $defaultProxy.GetProxy($Target)
            if ($proxyUri -and $proxyUri.AbsoluteUri -ne $Target.AbsoluteUri -and
                @('http', 'https') -contains $proxyUri.Scheme) {
                return $proxyUri
            }
        }
    } catch {
        Write-Host "Could not read the Windows browser proxy: $($_.Exception.Message)" -ForegroundColor Yellow
    }
    return $null
}

function Configure-SystemProxyForBootstrap {
    foreach ($variable in $script:BootstrapProxyVariables) {
        if (-not $script:BootstrapProxyOriginalValues.ContainsKey($variable)) {
            $script:BootstrapProxyOriginalValues[$variable] = [Environment]::GetEnvironmentVariable($variable, 'Process')
        }
    }
    $probeUrl = [Uri]'https://registry.npmmirror.com'
    $proxyUri = Get-WindowsBrowserProxy $probeUrl
    if ($proxyUri) {
        # npm honors these environment variables through make-fetch-happen.
        # Set the npm-specific names too, so a user's stale .npmrc proxy does
        # not silently override the proxy used by the browser.
        $proxy = $proxyUri.AbsoluteUri.TrimEnd('/')
        $env:HTTP_PROXY = $proxy
        $env:HTTPS_PROXY = $proxy
        $env:NPM_CONFIG_PROXY = $proxy
        $env:NPM_CONFIG_HTTPS_PROXY = $proxy
        Write-Host 'Windows browser proxy detected; using it for dependency downloads.'
    } else {
        # Do not let an old HTTP_PROXY, ALL_PROXY, or npm .npmrc proxy send
        # downloads to a stopped local proxy. The browser was not using one,
        # so make this bootstrap process use a direct connection as well.
        # The literal "null" overrides proxy values from the user's .npmrc
        # for this process without modifying that file.
        foreach ($variable in $script:BootstrapProxyVariables) {
            Remove-Item "Env:$variable" -ErrorAction SilentlyContinue
        }
        $env:NPM_CONFIG_PROXY = 'null'
        $env:NPM_CONFIG_HTTPS_PROXY = 'null'
        Write-Host 'No usable Windows browser proxy detected; using direct dependency downloads.'
    }
}

function Clear-SystemProxyForBootstrap {
    foreach ($variable in $script:BootstrapProxyVariables) {
        $original = $script:BootstrapProxyOriginalValues[$variable]
        if ($null -eq $original) {
            Remove-Item "Env:$variable" -ErrorAction SilentlyContinue
        } else {
            Set-Item "Env:$variable" $original
        }
    }
    $script:BootstrapProxyOriginalValues = @{}
}

function Configure-Network {
    Configure-SystemProxyForBootstrap
    # Some networks serve the registry over IPv4 but refuse Node.js IPv6
    # connections. Browsers usually fall back automatically; npm may not.
    if ($env:NODE_OPTIONS -notmatch '--dns-result-order') {
        $env:NODE_OPTIONS = "$($env:NODE_OPTIONS) --dns-result-order=ipv4first".Trim()
    }
    if (Test-GlobalNetwork) {
        $env:BABEL_AGENT_OS_NETWORK = 'global'
        Remove-Item Env:UV_DEFAULT_INDEX -ErrorAction SilentlyContinue
        Remove-Item Env:UV_INDEX_URL -ErrorAction SilentlyContinue
        Remove-Item Env:UV_PYTHON_INSTALL_MIRROR -ErrorAction SilentlyContinue
        Remove-Item Env:NPM_CONFIG_REGISTRY -ErrorAction SilentlyContinue
        Remove-Item Env:HF_ENDPOINT -ErrorAction SilentlyContinue
        Remove-Item Env:GIT_CONFIG_COUNT -ErrorAction SilentlyContinue
        Remove-Item Env:GIT_CONFIG_KEY_0 -ErrorAction SilentlyContinue
        Remove-Item Env:GIT_CONFIG_VALUE_0 -ErrorAction SilentlyContinue
        Write-Host 'Network: international endpoints available; using native Git, PyPI, npm and Hugging Face.'
        Write-Host 'Sources: Node.js=nodejs.org | PyPI=pypi.org | npm=registry.npmjs.org | models=huggingface.co'
    } else {
        $env:BABEL_AGENT_OS_NETWORK = 'cn'
        $env:UV_DEFAULT_INDEX = 'https://mirrors.cloud.tencent.com/pypi/simple/'
        $env:UV_INDEX_URL = $env:UV_DEFAULT_INDEX
        $env:UV_PYTHON_INSTALL_MIRROR = 'https://ghfast.top/https://github.com/astral-sh/python-build-standalone/releases/download'
        $env:NPM_CONFIG_REGISTRY = 'https://registry.npmmirror.com'
        $env:HF_ENDPOINT = 'https://hf-mirror.com'
        $env:GIT_CONFIG_COUNT = '1'
        $env:GIT_CONFIG_KEY_0 = 'url.https://ghfast.top/https://github.com/.insteadOf'
        $env:GIT_CONFIG_VALUE_0 = 'https://github.com/'
        Write-Host 'Network: international endpoints unavailable; using Tencent PyPI, ghfast.top, npmmirror and hf-mirror.'
        Write-Host 'Sources: Node.js=cdn.npmmirror.com | PyPI=mirrors.cloud.tencent.com | npm=registry.npmmirror.com | models=hf-mirror.com'
    }
    Write-Host 'Node.js network mode: IPv4 first (for networks that reject IPv6 connections).'
    $env:HF_HUB_DISABLE_TELEMETRY = '1'
}

function Invoke-NativeWithRetry([string]$Command, [string[]]$Arguments, [string]$Label, [int]$Attempts = 3, [switch]$Quiet) {
    $exitCode = 1
    for ($attempt = 1; $attempt -le $Attempts; $attempt++) {
        Write-Host "$Label (attempt $attempt/$Attempts)..."
        if ($Quiet) {
            & $Command @Arguments 1>$null
        } else {
            & $Command @Arguments
        }
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0) { return }
        if ($attempt -lt $Attempts) {
            Write-Host "$Label failed with exit code $exitCode; retrying from the project cache..." -ForegroundColor Yellow
            Start-Sleep -Seconds ([Math]::Min(5 * $attempt, 15))
        }
    }
    throw "$Label failed after $Attempts attempts (exit code $exitCode)."
}

function Install-UvFromRelease {
    $asset = 'uv-x86_64-pc-windows-msvc.zip'
    if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $asset = 'uv-aarch64-pc-windows-msvc.zip' }
    $releaseBase = if ($env:BABEL_AGENT_OS_NETWORK -eq 'global') {
        'https://github.com/astral-sh/uv/releases'
    } else {
        'https://ghfast.top/https://github.com/astral-sh/uv/releases'
    }
    $latest = "$releaseBase/latest"
    $latestUrl = (& curl.exe -fL --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 120 -sS -o NUL -w '%{url_effective}' $latest).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Could not download the latest UV release metadata.' }
    $version = Split-Path $latestUrl -Leaf
    if ($version -notmatch '^0\.') { throw 'Could not resolve the latest UV release.' }

    $extractDir = Join-Path $RuntimeDir 'uv'
    New-Item -ItemType Directory -Force -Path $extractDir | Out-Null
    $archive = Join-Path $extractDir $asset
    Write-Host "Downloading UV $version from the selected release endpoint..."
    Invoke-WebRequest -UseBasicParsing -Uri "$releaseBase/download/$version/$asset" -OutFile $archive -TimeoutSec 180
    Expand-Archive -Path $archive -DestinationPath $extractDir -Force
    $uvFile = Get-ChildItem -Path $extractDir -Filter 'uv.exe' -File -Recurse | Select-Object -First 1
    if (-not $uvFile) { throw 'UV executable was not found after extraction.' }
    $env:Path = "$(Split-Path $uvFile.FullName);$env:Path"
}

function Ensure-Uv {
    $localUv = Get-ChildItem -Path (Join-Path $RuntimeDir 'uv') -Filter 'uv.exe' -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($localUv) {
        $env:Path = "$(Split-Path $localUv.FullName);$env:Path"
        return $localUv.FullName
    }
    Step '2' 'Installing project-local UV (only if it is missing)'
    Install-UvFromRelease
    $localUv = Get-ChildItem -Path (Join-Path $RuntimeDir 'uv') -Filter 'uv.exe' -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $localUv) { throw 'Project-local UV installation failed.' }
    return $localUv.FullName
}

function Ensure-Node {
    $localNode = Get-ChildItem -Path (Join-Path $RuntimeDir 'node') -Filter 'node.exe' -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object {
            try { ([version]((& $_.FullName --version) -replace '^v', '')).Major -ge 22 } catch { $false }
        } |
        Select-Object -First 1
    if ($localNode) {
        $nodeBin = Split-Path $localNode.FullName
        $localNpm = Join-Path $nodeBin 'npm.cmd'
        if (Test-Path $localNpm) {
            $env:Path = "$nodeBin;$env:Path"
            return $localNpm
        }
    }

    Step '4' 'Installing Node.js 22 (only if Node.js 22 is missing)'
    $nodeArch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'x64' }
    $base = if ($env:BABEL_AGENT_OS_NETWORK -eq 'global') {
        'https://nodejs.org/dist/latest-v22.x'
    } else {
        'https://cdn.npmmirror.com/binaries/node/latest-v22.x'
    }
    $nodeRoot = Join-Path $RuntimeDir 'node'
    New-Item -ItemType Directory -Force -Path $nodeRoot | Out-Null
    $checksums = (Invoke-WebRequest -UseBasicParsing -Uri "$base/SHASUMS256.txt" -TimeoutSec 180).Content
    $line = ($checksums -split "`n" | Where-Object { $_ -match "win-$nodeArch\.zip$" } | Select-Object -First 1).Trim()
    if (-not $line) { throw 'Could not resolve Node.js 22 archive.' }
    $parts = $line -split '\s+'
    $expected = $parts[0]
    $nodeFile = $parts[1]
    $archive = Join-Path $nodeRoot $nodeFile
    Write-Host 'Downloading Node.js archive...'
    Invoke-WebRequest -UseBasicParsing -Uri "$base/$nodeFile" -OutFile $archive -TimeoutSec 180
    Write-Host 'Node.js archive downloaded.'
    $actual = (Get-FileHash -Algorithm SHA256 $archive).Hash.ToLowerInvariant()
    if ($actual -ne $expected.ToLowerInvariant()) { throw 'Node.js checksum verification failed.' }
    Expand-Archive -Path $archive -DestinationPath $nodeRoot -Force
    $nodeDir = Join-Path $nodeRoot ($nodeFile -replace '\.zip$', '')
    $env:Path = "$nodeDir;$env:Path"
    $npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npmCommand) { throw 'Node.js installation failed.' }
    return $npmCommand.Source
}

function Ensure-EnvLine([string]$File, [string]$Key, [string]$Value) {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    if (-not (Test-Path $File)) { [IO.File]::WriteAllText($File, "", $utf8NoBom) }
    $content = [IO.File]::ReadAllText($File)
    if ($content -notmatch "(?m)^$Key=") {
        [IO.File]::AppendAllText($File, "$Key=$Value`r`n", $utf8NoBom)
    }
}

function Get-ConfiguredNpmRegistry([string]$Npm) {
    $savedRegistry = $env:NPM_CONFIG_REGISTRY
    try {
        # Read the user's normal npm configuration without the bootstrap
        # mirror temporarily injected by Configure-Network.
        Remove-Item Env:NPM_CONFIG_REGISTRY -ErrorAction SilentlyContinue
        $configured = (& $Npm config get registry 2>$null | Select-Object -Last 1).Trim()
        if ($configured -and $configured -notmatch '^undefined$') { return $configured.TrimEnd('/') }
    } catch {
        return $null
    } finally {
        if ($savedRegistry) { $env:NPM_CONFIG_REGISTRY = $savedRegistry }
    }
    return $null
}

function Install-FrontendDependencies([string]$Npm, [string]$UiDir, [string[]]$Registries) {
    $exitCode = 1
    foreach ($registry in $Registries) {
        Write-Host "Installing frontend dependencies from $registry..."
        Write-Host "npm registry: $registry"
        Write-Host 'npm is downloading and unpacking frontend packages; progress will appear below. This may take a few minutes on the first run.'
        & $Npm ci --prefix $UiDir --no-audit --no-fund --prefer-offline --progress=true --loglevel=info --replace-registry-host=always --maxsockets=1 --fetch-retries=0 --fetch-retry-factor=1 --fetch-retry-mintimeout=1000 --fetch-retry-maxtimeout=5000 --registry $registry
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0) { return }
        Write-Host "The npm registry $registry failed for npm ci; switching to the next configured registry." -ForegroundColor Yellow
    }

    Write-Host 'All registries failed with npm ci; trying npm install once per registry without rewriting the lockfile.' -ForegroundColor Yellow
    foreach ($registry in $Registries) {
        Write-Host "Trying npm install from $registry..."
        & $Npm install --prefix $UiDir --no-package-lock --no-audit --no-fund --prefer-offline --progress=true --loglevel=info --replace-registry-host=always --maxsockets=1 --fetch-retries=0 --fetch-retry-factor=1 --fetch-retry-mintimeout=1000 --fetch-retry-maxtimeout=5000 --registry $registry
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0) { return }
        Write-Host "The npm registry $registry also failed; trying the next configured registry." -ForegroundColor Yellow
    }
    throw "Frontend dependency installation failed for all configured registries (last exit code $exitCode)."
}

function Repair-WindowsRollupOptionalDependency([string]$Npm, [string]$UiDir, [string[]]$Registries) {
    $packageName = switch ($env:PROCESSOR_ARCHITECTURE) {
        'ARM64' { '@rollup/rollup-win32-arm64-msvc' ; break }
        'x86' { '@rollup/rollup-win32-ia32-msvc' ; break }
        default { '@rollup/rollup-win32-x64-msvc' }
    }
    $packagePath = Join-Path $UiDir ("node_modules\" + ($packageName -replace '/', '\'))
    if (Test-Path (Join-Path $packagePath 'package.json')) {
        Write-Host "Windows frontend native dependency is already installed: $packageName"
        return
    }

    Write-Host "Repairing the missing Windows frontend native dependency: $packageName..." -ForegroundColor Yellow
    foreach ($registry in $Registries) {
        & $Npm install --prefix $UiDir "$packageName@4.18.0" --no-save --package-lock=false --include=optional --ignore-scripts --no-audit --no-fund --prefer-offline --progress=true --loglevel=warn --maxsockets=1 --fetch-retries=0 --registry $registry
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0 -and (Test-Path (Join-Path $packagePath 'package.json'))) {
            Write-Host "Windows frontend native dependency is ready: $packageName"
            return
        }
        Write-Host "Could not repair $packageName from $registry; trying the next configured registry." -ForegroundColor Yellow
    }
    throw "The Windows frontend native dependency is missing: $packageName. Check $LogDir."
}

function Set-EnvLine([string]$File, [string]$Key, [string]$Value) {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    if (-not (Test-Path $File)) { [IO.File]::WriteAllText($File, "", $utf8NoBom) }
    $lines = [IO.File]::ReadAllLines($File)
    $found = $false
    for ($i = 0; $i -lt $lines.Length; $i++) {
        if ($lines[$i] -match "^$Key=") {
            $lines[$i] = "$Key=$Value"
            $found = $true
        }
    }
    if (-not $found) { $lines += "$Key=$Value" }
    [IO.File]::WriteAllText($File, (($lines -join [Environment]::NewLine) + [Environment]::NewLine), $utf8NoBom)
}

function Prepare-Environment([string]$Uv, [string]$Npm) {
    Step '5' 'Preparing local configuration and installing project dependencies'
    New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null
    $localEmbeddingSource = $env:BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE
    if (-not $localEmbeddingSource) {
        $localEmbeddingSource = if ($env:BABEL_AGENT_OS_NETWORK -eq 'cn') { 'modelscope' } else { 'huggingface' }
    }
    $apiEnv = Join-Path $ApiDir '.env'
    if (-not (Test-Path $apiEnv)) {
        $bytes = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $jwt = ([BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
        $lines = @(
            'BABEL_AGENT_OS_PROFILE=local'
            'BABEL_AGENT_OS_LOCAL_DATABASE_PROVIDER=sqlite'
            'BABEL_AGENT_OS_LOCAL_STORAGE_PROVIDER=local'
            'BABEL_AGENT_OS_LOCAL_VECTOR_PROVIDER=qdrant'
            'BABEL_AGENT_OS_LOCAL_TASK_PROVIDER=local'
            'BABEL_AGENT_OS_LOCAL_REDIS_PROVIDER=local'
            'BABEL_AGENT_OS_LOCAL_AGENT_EVENT_PROVIDER=local'
            'BABEL_AGENT_OS_EMBEDDING_PROVIDER=local'
            "BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE=$localEmbeddingSource"
            'BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL=nomic-ai/nomic-embed-text-v1.5'
            'FLASK_ENV=development'
            'FLASK_DEBUG=1'
            "JWT_SECRET_KEY=$jwt"
            'WTF_CSRF_ENABLED=False'
            'SQLALCHEMY_ECHO=False'
        )
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [IO.File]::WriteAllText($apiEnv, (($lines -join [Environment]::NewLine) + [Environment]::NewLine), $utf8NoBom)
    } else {
        Ensure-EnvLine $apiEnv 'BABEL_AGENT_OS_EMBEDDING_PROVIDER' 'local'
        Set-EnvLine $apiEnv 'BABEL_AGENT_OS_LOCAL_EMBEDDING_SOURCE' $localEmbeddingSource
        Ensure-EnvLine $apiEnv 'BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL' 'nomic-ai/nomic-embed-text-v1.5'
    }
    Ensure-EnvLine $apiEnv 'BABEL_AGENT_OS_LOCAL_EMBEDDING_MODEL_CACHE_DIR' '../.runtime/models'
    Set-EnvLine $apiEnv 'BABEL_AGENT_OS_EMBEDDING_ALLOW_DOWNLOAD' 'true'
    Set-EnvLine $apiEnv 'TRANSFORMERS_OFFLINE' '0'
    $uiEnv = Join-Path $UiDir '.env.local'
    if (-not (Test-Path $uiEnv)) {
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [IO.File]::WriteAllText($uiEnv, "VITE_API_PREFIX=http://127.0.0.1:52301`r`nVITE_RUNTIME_PROFILE=local`r`n", $utf8NoBom)
    }

    $projectPython = Get-ChildItem -Path $env:UV_PYTHON_INSTALL_DIR -Filter 'python.exe' -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($projectPython) {
        Write-Host 'Project Python 3.12 is already installed; skipping Python download.'
    } else {
        Invoke-NativeWithRetry $Uv @('python', 'install', '3.12') 'Installing project-local Python 3.12'
    }
    $venvPython = Join-Path $ApiDir '.venv\Scripts\python.exe'
    if (-not (Test-Path $venvPython)) {
        Invoke-NativeWithRetry $Uv @('venv', '--python', '3.12', (Join-Path $ApiDir '.venv')) 'Creating the API virtual environment'
    }
    $requirementsFile = Join-Path $RuntimeDir 'api-requirements.txt'
    Invoke-NativeWithRetry $Uv @(
        'export', '--project', $ApiDir, '--dev', '--frozen', '--no-hashes', '--no-emit-project',
        '--output-file', $requirementsFile
    ) 'Exporting locked Python dependencies' 2 -Quiet
    $pythonIndex = $env:UV_DEFAULT_INDEX
    if (-not $pythonIndex) { $pythonIndex = 'https://pypi.org/simple' }
    Invoke-NativeWithRetry $Uv @(
        'pip', 'sync', '--python', $venvPython, '--default-index', $pythonIndex, $requirementsFile
    ) 'Installing Python dependencies from the selected index' 3
    $frontendLock = Join-Path $UiDir 'package-lock.json'
    $frontendLockMarker = Join-Path $RuntimeDir 'ui-package-lock.sha256'
    $frontendLockHash = if (Test-Path $frontendLock) { (Get-FileHash -Algorithm SHA256 $frontendLock).Hash.ToLowerInvariant() } else { '' }
    $frontendNeedsInstall = -not (Test-Path (Join-Path $UiDir 'node_modules\.bin\vite.cmd')) -or
        -not $frontendLockHash -or -not (Test-Path $frontendLockMarker) -or
        ((Get-Content -Raw $frontendLockMarker).Trim() -ne $frontendLockHash)
    $primaryRegistry = $env:NPM_CONFIG_REGISTRY
    if (-not $primaryRegistry) { $primaryRegistry = 'https://registry.npmjs.org' }
    $registries = @($primaryRegistry.TrimEnd('/'))
    $configuredRegistry = Get-ConfiguredNpmRegistry $Npm
    if ($configuredRegistry -and $registries -notcontains $configuredRegistry) {
        $registries += $configuredRegistry
        Write-Host "A second npm registry from the user's normal configuration is available as fallback."
    }
    if ($registries -notcontains 'https://registry.npmjs.org') {
        $registries += 'https://registry.npmjs.org'
        Write-Host 'The official npm registry is available as the final fallback.'
    }
    if ($env:BABEL_AGENT_OS_NETWORK -eq 'cn' -and $registries -notcontains 'https://mirrors.cloud.tencent.com/npm') {
        $registries += 'https://mirrors.cloud.tencent.com/npm'
        Write-Host 'Tencent npm mirror is available as an additional domestic fallback.'
    }
    if ($frontendNeedsInstall) {
        Write-Host 'Frontend lockfile changed or dependencies are missing; reconciling frontend dependencies.'
        Install-FrontendDependencies $Npm $UiDir $registries
        Set-Content -NoNewline -Path $frontendLockMarker -Value $frontendLockHash
    } else {
        Write-Host 'Frontend dependencies already installed; skipping npm ci.'
    }
    Repair-WindowsRollupOptionalDependency $Npm $UiDir $registries
}

function Wait-ForHttp([string]$Url, [string]$Label, [System.Diagnostics.Process]$Process, [int]$TimeoutSeconds = 300) {
    for ($i = 1; $i -le $TimeoutSeconds; $i++) {
        if (Test-Http $Url) {
            Write-Host "$Label is ready."
            return
        }
        if ($Process -and $Process.HasExited) {
            $Process.Refresh()
            throw "$Label process exited before becoming ready (exit code: $($Process.ExitCode)). Check $LogDir."
        }
        if ($i % 15 -eq 0) {
            Write-Host "$Label is initializing (${i}s elapsed); please wait. Startup details are being saved to $LogDir."
        }
        Start-Sleep -Seconds 1
    }
    throw "$Label did not become ready within ${TimeoutSeconds}s. Check $LogDir."
}

try {
    if (-not (Test-Path $ApiDir) -or -not (Test-Path $UiDir)) {
        throw 'This script must run from the project root.'
    }
    Configure-Network
    Step '1' 'Checking network access and selecting mirrors'
    $uv = Ensure-Uv
    $npm = Ensure-Node
    Prepare-Environment $uv $npm
    Clear-SystemProxyForBootstrap

    $apiProcess = $null
    $uiProcess = $null
    Step '6' 'Starting API'
    if (Test-Http $ApiUrl) {
        Write-Host 'API is already running.'
    } else {
        $apiProcess = Start-Process -FilePath 'powershell.exe' -ArgumentList @(
            '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $ApiDir 'start-local.ps1'),
            '-UvPath', $uv, '-BindHost', '127.0.0.1', '-Port', '52301'
        ) -WorkingDirectory $ApiDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir 'api.log') -RedirectStandardError (Join-Path $LogDir 'api-error.log') -PassThru
        Wait-ForHttp $ApiUrl 'API' $apiProcess 300
    }

    Step '7' 'Starting UI after API health check'
    if (Test-Http $UiUrl) {
        Write-Host 'UI is already running.'
    } else {
        $uiProcess = Start-Process -FilePath 'powershell.exe' -ArgumentList @(
            '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $UiDir 'start-local.ps1'),
            '-NpmPath', $npm, '-BindHost', '127.0.0.1', '-Port', '52300'
        ) -WorkingDirectory $UiDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir 'ui.log') -RedirectStandardError (Join-Path $LogDir 'ui-error.log') -PassThru
        Wait-ForHttp $UiUrl 'UI' $uiProcess 120
    }

    Step '8' 'Opening the local application'
    Start-Process $UiUrl
    Write-Host "API: $ApiUrl"
    Write-Host "UI:  $UiUrl"
    Write-Host "Logs: $LogDir"
    Step '9' 'Startup complete'

    try {
        while (($apiProcess -and -not $apiProcess.HasExited) -or ($uiProcess -and -not $uiProcess.HasExited)) {
            Start-Sleep -Seconds 2
        }
    } finally {
        if ($apiProcess -and -not $apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id -Force -ErrorAction SilentlyContinue }
        if ($uiProcess -and -not $uiProcess.HasExited) { Stop-Process -Id $uiProcess.Id -Force -ErrorAction SilentlyContinue }
    }
} catch {
    Write-Host ''
    Write-Host "Babel Agent OS startup failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Please send this file to the developer: $StartupLog" -ForegroundColor Yellow
    exit 1
} finally {
    if ($apiProcess -and -not $apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id -Force -ErrorAction SilentlyContinue }
    if ($uiProcess -and -not $uiProcess.HasExited) { Stop-Process -Id $uiProcess.Id -Force -ErrorAction SilentlyContinue }
    Clear-SystemProxyForBootstrap
    if ($TranscriptStarted) {
        Stop-Transcript | Out-Null
    }
}
