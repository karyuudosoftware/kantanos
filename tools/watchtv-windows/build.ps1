# Builds Watch TV for Windows (WatchTV.exe) from the KantanOS Watch TV code.
# Run on the Windows build PC:  powershell -ExecutionPolicy Bypass -File tools\watchtv-windows\build.ps1
# Needs: Python 3.13 (py launcher), and libmpv-2.dll + ffmpeg.exe (default C:\ffmpeg\bin).
# Output: output\watchtv-windows\dist\WatchTV\ (the app folder) and WatchTV-<version>-windows.zip
param(
    [string]$Bin = "C:\ffmpeg\bin",
    [string]$Python = "3.13"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$out = Join-Path $repo "output\watchtv-windows"
$src = Join-Path $out "src"
$venv = Join-Path $out "venv"
$version = (Get-Content (Join-Path $repo "VERSION") -Raw).Trim()

foreach ($f in "libmpv-2.dll", "ffmpeg.exe") {
    if (-not (Test-Path (Join-Path $Bin $f))) { throw "$f not found in $Bin (use -Bin <folder>)" }
}

New-Item -ItemType Directory -Force $out | Out-Null
if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
    & py "-$Python" -m venv $venv
    if (-not $?) { throw "could not make the Python $Python environment" }
}
$py = Join-Path $venv "Scripts\python.exe"
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet "PySide6-Essentials>=6.8" "pyinstaller>=6.10"
if (-not $?) { throw "pip install failed" }

# The KantanOS code, unchanged; only the main script gets a module name.
if (Test-Path $src) { Remove-Item -Recurse -Force $src }
New-Item -ItemType Directory -Force $src | Out-Null
$tv = Join-Path $repo "system_files\usr\share\kantanos\tv"
Copy-Item (Join-Path $repo "system_files\usr\libexec\kantanos\tv") (Join-Path $src "kantanos_tv.py")
Copy-Item (Join-Path $tv "*.py") $src
Copy-Item (Join-Path $PSScriptRoot "watchtv.py") $src

$ico = Join-Path $src "watchtv.ico"
& $py (Join-Path $PSScriptRoot "make_icon.py") (Join-Path $repo "system_files\usr\share\kantanos\looks\ocean\icons\tv.svg") $ico
if (-not $?) { throw "icon failed" }

$excludes = "QtNetwork", "QtQml", "QtQuick", "QtSql", "QtTest", "QtConcurrent", "QtDBus", "QtXml",
            "QtPrintSupport", "QtDesigner", "QtHelp", "QtUiTools", "QtSvgWidgets" |
            ForEach-Object { "--exclude-module", "PySide6.$_" }
Push-Location $out
try {
    & $py -m PyInstaller --noconfirm --clean --onedir --windowed --name WatchTV `
        --icon $ico --paths $src `
        --add-binary "$(Join-Path $Bin 'libmpv-2.dll');." `
        --add-binary "$(Join-Path $Bin 'ffmpeg.exe');." `
        --add-data "$ico;." `
        --hidden-import lineup --hidden-import guide --hidden-import recorder --hidden-import mpvwidget `
        @excludes `
        --distpath (Join-Path $out "dist") --workpath (Join-Path $out "build") --specpath $out `
        (Join-Path $src "watchtv.py")
    if (-not $?) { throw "PyInstaller failed" }
} finally { Pop-Location }

$zip = Join-Path $out "WatchTV-$version-windows.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path (Join-Path $out "dist\WatchTV") -DestinationPath $zip -CompressionLevel Optimal
Write-Host "Built: $(Join-Path $out 'dist\WatchTV\WatchTV.exe')"
Write-Host "Zip:   $zip"
