Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# 脚本在 scripts/release/ 下，向上两级才是仓库根
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\.."))
Set-Location $projectRoot

# 清理占用打包输出目录的残留进程（如上次打包产物拉起的 adb.exe），避免 Nuitka 覆盖文件时报 WinError 32
$buildDir = Join-Path $projectRoot "build"
if (Test-Path $buildDir) {
    $buildPrefix = (Get-Item $buildDir).FullName + "\"
    $strayProcesses = Get-CimInstance Win32_Process |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($buildPrefix, [System.StringComparison]::OrdinalIgnoreCase) }
    foreach ($process in $strayProcesses) {
        Write-Host "结束残留进程: $($process.ExecutablePath) (PID $($process.ProcessId))"
        Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

$nuitkaArguments = @(
    "-m", "nuitka",
    "--standalone",
    "--windows-console-mode=disable",
    "--windows-icon-from-ico=assets/logo/NFFHotline.ico",
    "--enable-plugins=pyside6",
    # QML 运行时（qmldir、QtQuick/Layouts/Effects 插件 DLL）：插件对
    # QtQml/QtQuick 的静态检测不可靠，必须显式声明
    "--include-qt-plugins=qml",
    "--include-data-dir=assets=assets",
    # logo 源图仅 README 展示用，运行时只读 .ico，排除 png 减包
    "--noinclude-data-files=assets/logo/*.png",
    "--include-data-dir=data=data",
    # QML 源文件随包目录打包（引擎按 paths.QML_DIR 从包内加载）
    "--include-data-dir=src/nffhotline/ui/qml=nffhotline/ui/qml",
    "--include-data-files=assets/platform-tools/adb.exe=assets/platform-tools/adb.exe",
    "--include-data-files=assets/platform-tools/AdbWinApi.dll=assets/platform-tools/AdbWinApi.dll",
    "--include-data-files=assets/platform-tools/AdbWinUsbApi.dll=assets/platform-tools/AdbWinUsbApi.dll",
    "--python-flag=-O",
    "--lto=yes",
    "--output-dir=build",
    "--output-filename=NFFHotline.exe",
    "main.py"
)

& uv run python @nuitkaArguments
if ($LASTEXITCODE -ne 0) {
    throw "Nuitka 打包失败，退出码: $LASTEXITCODE"
}
