#!/bin/zsh
# Build Cookie Voice, sign with the stable local cert (so macOS keeps the
# Accessibility/Microphone grants across rebuilds), install to /Applications.
set -e
cd "$(dirname "$0")/.."
XG="${XCODEGEN:-xcodegen}"
SIGN="${SIGN_ID:--}"   # "-" = ad-hoc; dùng chứng chỉ riêng để macOS giữ quyền sau mỗi lần build
APP="/Applications/Cookie Voice.app"
$XG generate -q
xcodebuild -project Haynoi.xcodeproj -scheme Haynoi -configuration Release \
  -derivedDataPath build CODE_SIGN_IDENTITY=- CODE_SIGNING_REQUIRED=NO build | grep -E "error:|BUILD"
pkill -f "$APP/" || true; sleep 1
rm -rf "$APP"; cp -R build/Build/Products/Release/Haynoi.app "$APP"
codesign --force --deep --sign "$SIGN" --entitlements Resources/Haynoi.entitlements "$APP"
open "$APP"
