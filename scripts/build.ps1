# Build script for YingYinPlayer (Windows, PowerShell 5.1+)
# Outputs:
#   dist\YingYinPlayer\YingYinPlayer.exe  (PyInstaller onedir)
#   release\影音播放器-<version>-安装包.exe  (Inno Setup 6)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$mpvUrl = 'https://github.com/mpv-player/mpv/releases/download/v0.42.0/mpv-v0.42.0-x86_64-pc-windows-msvc.zip'
$mpvSha256 = '8dd69cbab079086765fa5d873c09513b2834b85d146c1301718a757e8c0595ef'
$bin = Join-Path $root 'bin'

if (-not (Test-Path (Join-Path $bin 'mpv.exe'))) {
    Write-Host '[1/4] Downloading mpv v0.42.0 ...'
    $third = Join-Path $root 'third_party'
    New-Item -ItemType Directory -Force -Path $third | Out-Null
    $zip = Join-Path $third 'mpv-v0.42.0-x86_64-pc-windows-msvc.zip'
    if (-not (Test-Path $zip)) {
        $oldProgress = $ProgressPreference
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -Uri $mpvUrl -OutFile $zip
        $ProgressPreference = $oldProgress
    }
    $hash = (Get-FileHash -Path $zip -Algorithm SHA256).Hash.ToLower()
    if ($hash -ne $mpvSha256) {
        throw "mpv archive SHA256 mismatch: $hash"
    }
    $extract = Join-Path $third 'mpv'
    if (Test-Path $extract) { Remove-Item -Recurse -Force $extract }
    Expand-Archive -Path $zip -DestinationPath $extract -Force
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    $mpvExe = Get-ChildItem -Path $extract -Recurse -Filter 'mpv.exe' | Select-Object -First 1
    if (-not $mpvExe) { throw 'mpv.exe not found in downloaded archive' }
    Copy-Item $mpvExe.FullName (Join-Path $bin 'mpv.exe') -Force
    $vk = Get-ChildItem -Path $extract -Recurse -Filter 'vulkan-1.dll' | Select-Object -First 1
    if ($vk) { Copy-Item $vk.FullName (Join-Path $bin 'vulkan-1.dll') -Force }
} else {
    Write-Host '[1/4] bin\mpv.exe already present, skipping download.'
}

Write-Host '[2/4] Installing Python dependencies ...'
python -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }

Write-Host '[3/4] Building app with PyInstaller ...'
python -m PyInstaller --noconfirm --clean --onedir --windowed --name YingYinPlayer `
    --icon 'assets\app.ico' `
    --exclude-module numpy --exclude-module scipy --exclude-module PIL --exclude-module colorthief `
    --add-binary 'bin\mpv.exe;.' `
    --add-binary 'bin\vulkan-1.dll;.' `
    --distpath dist --workpath build --specpath . src\app_qt.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }

Write-Host '[3b/4] Pruning unused Qt components (QML / Quick / OpenGL / network / PDF / translations) ...'
python scripts\prune_dist.py dist\YingYinPlayer
if ($LASTEXITCODE -ne 0) { throw 'prune_dist.py failed' }

Write-Host '[4/4] Building installer with Inno Setup 6 ...'
$isccCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    throw 'Inno Setup 6 (ISCC.exe) not found. Install it from https://jrsoftware.org/isdl.php'
}
& $iscc 'installer\YingYinPlayer.iss'
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup compile failed' }

Write-Host 'Done. Installer output: release\影音播放器-*-安装包.exe'
