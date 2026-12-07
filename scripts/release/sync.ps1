# Mirror data/ into build/main.dist/data/ without a full rebuild.
# Usage:  .\scripts\release\sync.ps1 [-Check]
param([switch]$Check)

# 脚本在 scripts/release/ 下，向上两级才是仓库根
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$src = Join-Path $root 'data'
$dst = Join-Path $root 'build\main.dist\data'

if (!(Test-Path $src) -or !(Test-Path $dst)) {
    Write-Error "missing dir: $src or $dst"
    exit 1
}

function Get-RelMap($dir) {
    $map = @{}
    Get-ChildItem $dir -Recurse -File | ForEach-Object {
        $map[$_.FullName.Substring($dir.Length + 1)] = $_
    }
    return $map
}

$srcFiles = Get-RelMap $src
$dstFiles = Get-RelMap $dst

# per top-level dir: [adds, dels]
$stats = @{}

foreach ($rel in @($srcFiles.Keys + $dstFiles.Keys) | Sort-Object -Unique) {
    $s = $srcFiles[$rel]
    $d = $dstFiles[$rel]
    $group = ($rel -split '\\')[0]
    if (!$stats.ContainsKey($group)) { $stats[$group] = @(0, 0) }

    if (!$s) {
        $stats[$group][1]++
        if (!$Check) { Remove-Item $d.FullName }
    } elseif (!$d -or ((Get-FileHash $s.FullName).Hash -ne (Get-FileHash $d.FullName).Hash)) {
        $stats[$group][0]++
        if (!$Check) {
            $target = Join-Path $dst $rel
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item $s.FullName $target -Force
        }
    }
}

$any = $false
foreach ($group in $stats.Keys | Sort-Object) {
    $a, $d = $stats[$group]
    if (!$a -and !$d) { continue }
    $any = $true
    Write-Host "$group " -NoNewline
    Write-Host "+$a " -NoNewline -ForegroundColor Green
    Write-Host "-$d" -ForegroundColor Red
}
if (!$any) {
    # gray + italic via ANSI
    Write-Host "$([char]27)[3;90mNo diff$([char]27)[0m"
}
