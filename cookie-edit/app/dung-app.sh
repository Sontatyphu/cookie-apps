#!/bin/bash
# Dựng /Applications/Cookie Edit.app từ mo-app.swift, trỏ về thư mục đang chứa mã nguồn này
set -e; cd "$(dirname "$0")"; A="/Applications/Cookie Edit.app"; P="$A/Contents/Info.plist"; G="$(cd .. && pwd)"
mkdir -p "$A/Contents/MacOS" "$A/Contents/Resources"; cp icon.icns "$A/Contents/Resources/icon.icns"
swiftc -O mo-app.swift -o "$A/Contents/MacOS/CookieEdit"
[ -f "$P" ] || plutil -create xml1 "$P"
dat(){ plutil -replace "$1" -string "$2" "$P"; }
dat CFBundleName "Cookie Edit"; dat CFBundleDisplayName "Cookie Edit"; dat CFBundleIdentifier vn.soha.edit
dat CFBundlePackageType APPL; dat CFBundleVersion 1; dat CFBundleIconFile icon; dat CFBundleExecutable CookieEdit
dat NSDocumentsFolderUsageDescription "Cookie Edit cần mở video trong thư mục Tài liệu."; dat ThuMucDuAn "$G"
plutil -replace NSHighResolutionCapable -bool true "$P"
plutil -replace CFBundleURLTypes -json '[{"CFBundleURLName":"vn.soha.edit","CFBundleURLSchemes":["cookieedit"]}]' "$P"
rm -f "$A/Contents/MacOS/mo"; codesign --force --sign - "$A"; codesign --verify "$A"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$A"; echo "Đã dựng $A"
