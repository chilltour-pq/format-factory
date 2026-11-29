# Windows 版打包（在 GitHub 的 Windows 主機上執行）。用法：build_win.ps1 [-Offline]
param([switch]$Offline)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$VER = python -c "import sys;sys.path.insert(0,'.');from core.common import VERSION;print(VERSION)"
New-Item -ItemType Directory -Force vendor | Out-Null

# 1. 影片引擎 ffmpeg（gyan.dev essentials 版，含字幕功能）
if (-not (Test-Path vendor\ffmpeg.exe)) {
  try {
    Invoke-WebRequest "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" -OutFile $env:TEMP\ff.zip
    Expand-Archive $env:TEMP\ff.zip -DestinationPath $env:TEMP\ff -Force
    Copy-Item (Get-ChildItem $env:TEMP\ff -Recurse -Filter ffmpeg.exe | Select-Object -First 1).FullName vendor\ffmpeg.exe
  } catch {
    Copy-Item (python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())") vendor\ffmpeg.exe
  }
}

# 2. 打包程式本體
pyinstaller --noconfirm --clean packaging\ff.spec
$INT = "dist\轉檔工廠\_internal"

# 3. LibreOffice（解開安裝檔，不需要安裝到系統）
$list = (Invoke-WebRequest "https://download.documentfoundation.org/libreoffice/stable/" -UseBasicParsing).Content
$V = ([regex]::Matches($list, 'href="(\d+\.\d+\.\d+)/"') | ForEach-Object { [version]$_.Groups[1].Value } | Sort-Object | Select-Object -Last 1).ToString()
Write-Host "LibreOffice $V"
Invoke-WebRequest "https://download.documentfoundation.org/libreoffice/stable/$V/win/x86_64/LibreOffice_${V}_Win_x86-64.msi" -OutFile $env:TEMP\lo.msi
Start-Process msiexec.exe -Wait -ArgumentList "/a `"$env:TEMP\lo.msi`" /qn TARGETDIR=C:\lo"
$soffice = Get-ChildItem C:\lo -Recurse -Filter soffice.exe | Select-Object -First 1
$loRoot = $soffice.Directory.Parent.FullName
Copy-Item $loRoot "$INT\libreoffice" -Recurse
Get-ChildItem "$INT\libreoffice" -Filter *.msi | Remove-Item

# 4. 離線版：放入模型
$NAME = "轉檔工廠安裝程式_Windows_v$VER"
if ($Offline) {
  $env:FF_DATA_DIR = "C:\ffdata"
  python selftest.py --models
  Copy-Item C:\ffdata\models "$INT\models" -Recurse
  $NAME = "轉檔工廠安裝程式_Windows_v${VER}_離線完整版"
  Remove-Item Env:FF_DATA_DIR
}

# 5. 自我測試（用打包好的程式）
$env:FF_SELFTEST_LOG = "$env:TEMP\selftest.txt"
$p = Start-Process "dist\轉檔工廠\轉檔工廠.exe" -ArgumentList "--selftest" -Wait -PassThru
Get-Content $env:FF_SELFTEST_LOG -Encoding UTF8
if ($p.ExitCode -ne 0) { throw "自我測試失敗" }
Remove-Item Env:FF_SELFTEST_LOG

# 6. 做成安裝程式
Invoke-WebRequest "https://raw.githubusercontent.com/jrsoftware/issrc/main/Files/Languages/Unofficial/ChineseTraditional.isl" -OutFile packaging\ChineseTraditional.isl
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" "/DAppVersion=$VER" "/DOutName=$NAME" packaging\installer.iss
Get-ChildItem dist\*.exe
