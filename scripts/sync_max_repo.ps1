<#
.SYNOPSIS
    Sync MAX AI Agent + AI Kingdom source files into a clean clone of
    https://github.com/sujan1358/MAX-AI-AGENT and push updates to main.
#>
param(
    [string] $RepoUrl = "https://github.com/sujan1358/MAX-AI-AGENT.git",
    [string] $Branch = "main",
    [string] $WorkDir = "D:\AI_KINGDOM\.max_repo_sync",
    [string] $CommitMessage = "chore(max): sync MAX AI Agent and AI Kingdom updates",
    [switch] $NoPush
)

$ErrorActionPreference = "Stop"
$Root = "D:\AI_KINGDOM"

if (-not (Test-Path (Join-Path $WorkDir ".git"))) {
    git clone --branch $Branch $RepoUrl $WorkDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to clone $RepoUrl" }
} else {
    git -C $WorkDir fetch origin $Branch
    git -C $WorkDir checkout $Branch
    git -C $WorkDir pull --ff-only origin $Branch
}

function Copy-Tree([string]$Src, [string]$Dst, [string[]]$ExcludeDirs = @(), [string[]]$ExcludeFiles = @()) {
    if (-not (Test-Path $Src)) { return }
    New-Item -ItemType Directory -Force -Path $Dst | Out-Null
    $args = @($Src, $Dst, "/MIR", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
    if ($ExcludeDirs.Count -gt 0) {
        $args += "/XD"
        $args += $ExcludeDirs
    }
    if ($ExcludeFiles.Count -gt 0) {
        $args += "/XF"
        $args += $ExcludeFiles
    }
    & robocopy @args | Out-Null
    if ($LASTEXITCODE -ge 8) {
        throw "robocopy failed ($LASTEXITCODE) copying $Src -> $Dst"
    }
}

$CommonExcludes = @(".git", ".venv", "node_modules", "target", "__pycache__", ".pytest_cache", ".ruff_cache")

# Core AI Kingdom files
Copy-Item (Join-Path $Root ".env.example") (Join-Path $WorkDir ".env.example") -Force
Copy-Item (Join-Path $Root ".gitignore") (Join-Path $WorkDir ".gitignore") -Force
Copy-Item (Join-Path $Root "README.md") (Join-Path $WorkDir "README.md") -Force
Copy-Tree (Join-Path $Root "backend") (Join-Path $WorkDir "backend") $CommonExcludes @("*.pyc")
Copy-Tree (Join-Path $Root "docs") (Join-Path $WorkDir "docs") $CommonExcludes
Copy-Tree (Join-Path $Root "scripts") (Join-Path $WorkDir "scripts") $CommonExcludes

# Unreal C++ source and config (exclude heavy Content/Intermediate/DerivedDataCache/Saved)
New-Item -ItemType Directory -Force -Path (Join-Path $WorkDir "game\AIKingdom") | Out-Null
Copy-Item (Join-Path $Root "game\AIKingdom\AIKingdom.uproject") (Join-Path $WorkDir "game\AIKingdom\AIKingdom.uproject") -Force
Copy-Item (Join-Path $Root "game\AIKingdom\.vsconfig") (Join-Path $WorkDir "game\AIKingdom\.vsconfig") -Force
Copy-Tree (Join-Path $Root "game\AIKingdom\Config") (Join-Path $WorkDir "game\AIKingdom\Config") $CommonExcludes
Copy-Tree (Join-Path $Root "game\AIKingdom\Source") (Join-Path $WorkDir "game\AIKingdom\Source") $CommonExcludes

# OpenJarvis + MAX core runtime
$OjSrc = Join-Path $Root "JARVIS\openjarvis"
$OjDst = Join-Path $WorkDir "JARVIS\openjarvis"
New-Item -ItemType Directory -Force -Path $OjDst | Out-Null
foreach ($f in @("pyproject.toml", "uv.lock", "Makefile", "README.md", "LICENSE")) {
    $fp = Join-Path $OjSrc $f
    if (Test-Path $fp) { Copy-Item $fp (Join-Path $OjDst $f) -Force }
}
Copy-Tree (Join-Path $OjSrc "src") (Join-Path $OjDst "src") $CommonExcludes @("*.pyc")
Copy-Tree (Join-Path $OjSrc "tests") (Join-Path $OjDst "tests") $CommonExcludes @("*.pyc")
Copy-Tree (Join-Path $OjSrc "configs") (Join-Path $OjDst "configs") $CommonExcludes
Copy-Tree (Join-Path $OjSrc "deploy") (Join-Path $OjDst "deploy") $CommonExcludes
Copy-Tree (Join-Path $OjSrc "scripts") (Join-Path $OjDst "scripts") $CommonExcludes
New-Item -ItemType Directory -Force -Path (Join-Path $OjDst "rust") | Out-Null
if (Test-Path (Join-Path $OjSrc "rust\Cargo.toml")) {
    Copy-Item (Join-Path $OjSrc "rust\Cargo.toml") (Join-Path $OjDst "rust\Cargo.toml") -Force
}
if (Test-Path (Join-Path $OjSrc "rust\Cargo.lock")) {
    Copy-Item (Join-Path $OjSrc "rust\Cargo.lock") (Join-Path $OjDst "rust\Cargo.lock") -Force
}
Copy-Tree (Join-Path $OjSrc "rust\crates") (Join-Path $OjDst "rust\crates") $CommonExcludes

git -C $WorkDir add -A
git -C $WorkDir add -f JARVIS/openjarvis
$tracked = git -C $WorkDir ls-files
foreach ($line in $tracked) {
    if ($line -match '(^|/)\.env($|\.)' -and $line -notmatch '\.env\.example$') {
        throw "Refusing to commit sensitive env file: $line"
    }
}

$status = git -C $WorkDir status --porcelain
if (-not $status) {
    Write-Output "No changes to push."
    exit 0
}

git -C $WorkDir -c user.name="sujan1358" -c user.email="sujanartsa1@gmail.com" commit -m $CommitMessage
if (-not $NoPush) {
    git -C $WorkDir push origin $Branch
    if ($LASTEXITCODE -ne 0) { throw "git push failed" }
}
Write-Output "Synced MAX-AI-AGENT successfully."
