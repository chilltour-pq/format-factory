#!/bin/bash
# Mac 版打包（在 GitHub 的 Mac 主機上執行）。用法：build_mac.sh [offline]
set -euo pipefail
cd "$(dirname "$0")/.."
VER=$(python -c "import sys;sys.path.insert(0,'.');from core.common import VERSION;print(VERSION)")
export MACOSX_DEPLOYMENT_TARGET=14.0
mkdir -p vendor

# 1. 影片引擎 ffmpeg（要有字幕功能 libass）
if [ ! -f vendor/ffmpeg ]; then
  curl -L --fail -o /tmp/ffmpeg.zip "https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/release/ffmpeg.zip" \
    && unzip -o -q /tmp/ffmpeg.zip -d vendor || true
  if [ ! -f vendor/ffmpeg ]; then cp "$(python -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')" vendor/ffmpeg; fi
  chmod +x vendor/ffmpeg
fi
vendor/ffmpeg -hide_banner -filters | grep -q " subtitles " || echo "::warning::ffmpeg 沒有字幕濾鏡"

# 2. 打包程式本體
pyinstaller --noconfirm --clean packaging/ff.spec
APP="dist/轉檔工廠.app"
RES="$APP/Contents/Resources"

# 3. LibreOffice（Office 轉換用）
V=$(curl -s https://download.documentfoundation.org/libreoffice/stable/ | grep -oE 'href="[0-9]+\.[0-9]+\.[0-9]+/' | grep -oE '[0-9.]+[0-9]' | sort -V | tail -1)
echo "LibreOffice $V"
curl -L --fail -o /tmp/lo.dmg "https://download.documentfoundation.org/libreoffice/stable/$V/mac/aarch64/LibreOffice_${V}_MacOS_aarch64.dmg"
MNT=$(hdiutil attach -nobrowse -readonly /tmp/lo.dmg | grep -oE '/Volumes/.*$' | head -1)
mkdir -p "$RES/libreoffice"
cp -R "$MNT/LibreOffice.app" "$RES/libreoffice/"
hdiutil detach "$MNT" -quiet

# 4. 離線版：放入模型
NAME="FormatFactory_Mac_v$VER"  # GitHub 下載檔名不能有中文
if [ "${1:-}" = "offline" ]; then
  FF_DATA_DIR=/tmp/ffdata python selftest.py --download-only
  cp -R /tmp/ffdata/models "$RES/models"
  NAME="FormatFactory_Mac_v${VER}_Offline"
fi

# 5. 重新簽章（沒有付費簽章，用本機簽章，第一次打開要到設定裡按「強制打開」）
codesign --force --deep -s - "$APP"

# 6. 檢查最低支援的 macOS 版本（寫進記錄給維護的人看）
echo "各元件最低 macOS 版本："
( set +o pipefail; find "$APP/Contents/Frameworks" \( -name "*.so" -o -name "*.dylib" \) -print0 | xargs -0 -n 50 otool -l 2>/dev/null | awk '/minos/{print $2}' | sort -V | uniq -c ) || true

# 7. 自我測試（用打包好的程式）
"$APP/Contents/MacOS/轉檔工廠" --selftest

# 8. 做成 .dmg
STAGE=/tmp/dmg_stage; rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/應用程式"
cp packaging/安裝說明_Mac.txt "$STAGE/"
for try in 1 2 3 4 5; do  # GitHub 的 Mac 主機偶爾會「Resource busy」，等一下再試
  hdiutil create -volname "轉檔工廠" -srcfolder "$STAGE" -ov -format UDZO "dist/$NAME.dmg" && break
  echo "hdiutil 第 $try 次失敗，20 秒後重試"; sleep 20
done
[ -f "dist/$NAME.dmg" ]
ls -la dist/*.dmg
