#!/bin/bash
# Cài Cookie Clone Voice vào /Applications (chạy lại để cập nhật)
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP="/Applications/Cookie Clone Voice.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$DIR/installer/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Cookie Clone Voice</string>
  <key>CFBundleDisplayName</key><string>Cookie Clone Voice</string>
  <key>CFBundleIdentifier</key><string>local.cookie.clonevoice</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launcher</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST

# Dịch vụ launchd chạy máy chủ (không tự bật khi khởi động máy, chỉ bật khi mở app)
LABEL="local.cookie.clonevoice.server"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$DIR/data"
cat > "$PLIST" <<AGENT
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$DIR/run.sh</string><string>--no-browser</string></array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><false/>
  <key>KeepAlive</key><false/>
  <key>StandardOutPath</key><string>$DIR/data/server.log</string>
  <key>StandardErrorPath</key><string>$DIR/data/server.log</string>
</dict></plist>
AGENT
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

cat > "$APP/Contents/MacOS/launcher" <<LAUNCH
#!/bin/bash
# Bật máy chủ (qua launchd) nếu chưa chạy, rồi mở giao diện trong trình duyệt
DIR="$DIR"
LABEL="$LABEL"
PLIST="$PLIST"
URL="http://127.0.0.1:8765"
alive() { /usr/bin/curl -s -m 1 "\$URL/api/status" >/dev/null 2>&1; }
if ! alive; then
  if [ ! -x "\$DIR/run.sh" ]; then
    /usr/bin/osascript -e 'display alert "Cookie Clone Voice" message "Không tìm thấy thư mục app. Chạy lại installer/install.sh."'
    exit 1
  fi
  LOG="\$DIR/data/server.log"
  [ -f "\$LOG" ] && [ \$(stat -f%z "\$LOG") -gt 5000000 ] && mv "\$LOG" "\$DIR/data/server.old.log"
  /bin/launchctl print "gui/\$(id -u)/\$LABEL" >/dev/null 2>&1 || /bin/launchctl bootstrap "gui/\$(id -u)" "\$PLIST"
  /bin/launchctl kickstart "gui/\$(id -u)/\$LABEL"
  for i in \$(seq 1 60); do alive && break; sleep 0.5; done
fi
/usr/bin/open "\$URL"
LAUNCH
chmod +x "$APP/Contents/MacOS/launcher"
touch "$APP"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" >/dev/null 2>&1 || true
echo "✅ Đã cài: $APP"
