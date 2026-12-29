#!/bin/bash
# Gỡ app khỏi Applications (giữ nguyên thư mục code, giọng và lịch sử)
LABEL="local.cookie.clonevoice.server"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
rm -rf "/Applications/Cookie Clone Voice.app"
echo "Đã gỡ Cookie Clone Voice"
