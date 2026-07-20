#requires -Version 5.1

[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Remote,
    [string]$Branch,
    [string]$Tag
)

$ErrorActionPreference = 'Stop'
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

function Stop-Update([string]$Message) {
    throw "Update stopped: $Message"
}

function Invoke-Git([string[]]$Arguments) {
    & git -C $RootDir @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Git command failed: git $($Arguments -join ' ')"
    }
}

function Get-GitOutput([string[]]$Arguments) {
    $output = & git -C $RootDir @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Git command failed: git $($Arguments -join ' ')"
    }
    return ($output | Out-String).Trim()
}

function Test-GitAncestor([string]$Ancestor, [string]$Descendant) {
    & git -C $RootDir merge-base --is-ancestor $Ancestor $Descendant
    return $LASTEXITCODE -eq 0
}

function Sync-LocalDatabaseSchema {
    $venvPython = Join-Path $RootDir 'babel-agent-os-api\.venv\Scripts\python.exe'
    if (-not (Test-Path $venvPython)) {
        Write-Host 'Local API environment is not installed yet; database schema will be synchronized on first startup.'
        return
    }
    Write-Host 'Synchronizing the local SQLite schema...'
    Push-Location (Join-Path $RootDir 'babel-agent-os-api')
    try {
        & $venvPython -c "from app.http.app import app; print('Local SQLite schema is ready.')"
        if ($LASTEXITCODE -ne 0) { throw 'Local SQLite schema synchronization failed.' }
    } finally {
        Pop-Location
    }
}

if ($Tag -and $Branch) {
    Stop-Update 'use either -Branch or -Tag, not both.'
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Stop-Update 'Git is required for source updates. Install Git and try again.'
}

$insideRepository = & git -C $RootDir rev-parse --is-inside-work-tree 2>$null
if ($LASTEXITCODE -ne 0 -or $insideRepository -ne 'true') {
    Stop-Update 'this script must run from a Git checkout.'
}

$headRef = (& git -C $RootDir symbolic-ref --quiet --short HEAD 2>$null | Out-String).Trim()
if (-not $headRef -and -not $Tag) {
    Stop-Update 'detached HEAD detected; rerun with -Tag <release-tag> or switch to a branch first.'
}

if (-not $Remote) {
    $remotes = @(& git -C $RootDir remote)
    foreach ($candidate in @('origin', 'gitee', 'github')) {
        if ($remotes -contains $candidate) {
            $Remote = $candidate
            break
        }
    }
}
if (-not $Remote) { Stop-Update 'no Git remote found; pass -Remote <name>.' }

& git -C $RootDir remote get-url $Remote *> $null
if ($LASTEXITCODE -ne 0) { Stop-Update "remote '$Remote' does not exist." }

if (-not $Tag -and -not $Branch) { $Branch = $headRef }

$status = @(& git -C $RootDir status --porcelain --untracked-files=all)
if ($LASTEXITCODE -ne 0) { throw 'Git status failed.' }
if ($status.Count -gt 0) {
    $status | Write-Host
    Stop-Update 'local changes detected. Commit them, move them to another branch, or copy the checkout before updating.'
}

$headCommit = Get-GitOutput @('rev-parse', 'HEAD')
$remoteUrl = Get-GitOutput @('remote', 'get-url', $Remote)
Write-Host 'Checking Babel AgentOS source update'
Write-Host "  current: $($headCommit.Substring(0, 7))$(if ($headRef) { " ($headRef)" })"
Write-Host "  remote:  $Remote ($remoteUrl)"
Write-Host "  source:  $(if ($Tag) { "tag $Tag" } else { "branch $Branch" })"
Invoke-Git @('fetch', '--prune', '--tags', $Remote)

if ($Tag) {
    $targetSpec = "refs/tags/$Tag^{commit}"
    $targetLabel = "tag $Tag"
} else {
    $targetSpec = "refs/remotes/$Remote/$Branch^{commit}"
    $targetLabel = "$Remote/$Branch"
}

$target = (& git -C $RootDir rev-parse --verify $targetSpec 2>$null | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $target) {
    Stop-Update "cannot resolve $targetLabel after fetch."
}

if ($headCommit -eq $target) {
    Write-Host "Already up to date at $($headCommit.Substring(0, 7))."
    exit 0
}

if (-not (Test-GitAncestor $headCommit $target)) {
    if (Test-GitAncestor $target $headCommit) {
        Stop-Update "local branch is ahead of $targetLabel. Push or preserve the local commits before updating."
    }

    $date = Get-Date -Format 'yyyyMMdd'
    Write-Host "History has diverged from $targetLabel. No files were changed." -ForegroundColor Yellow
    Write-Host ''
    Write-Host 'Create a safety branch, then resolve this intentionally:'
    Write-Host "  git switch -c babel-agent-os-local-$date"
    Write-Host "  git fetch $Remote --tags"
    Write-Host "  git rebase $targetLabel"
    Write-Host ''
    Write-Host 'If this checkout is an installation rather than a development copy, clone a fresh directory and keep this one as your backup.'
    exit 1
}

Write-Host "Safe fast-forward available: $($headCommit.Substring(0, 7)) -> $($target.Substring(0, 7)) ($targetLabel)"
Invoke-Git @('diff', '--stat', "$headCommit..$target")

if (-not $Apply) {
    Write-Host 'Check complete. Re-run with -Apply to update source files.'
    exit 0
}

Invoke-Git @('merge', '--ff-only', $target)
Write-Host "Updated to $(Get-GitOutput @('rev-parse', '--short', 'HEAD'))."
Sync-LocalDatabaseSchema
$versionFile = Join-Path $RootDir 'VERSION'
if (Test-Path $versionFile) {
    Write-Host "Product version: $((Get-Content -Raw $versionFile).Trim())"
}
Write-Host 'Run start.command or start.cmd next; dependency changes are reconciled during startup.'
