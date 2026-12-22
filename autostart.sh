#!/bin/bash
# Autostart an/aus: autostart.sh an | aus
L=de.holzhey.jarvis; P=~/Library/LaunchAgents/$L.plist; A="$(cd "$(dirname "$0")" && pwd)/Jarvis.app"
launchctl bootout gui/$(id -u)/$L 2>/dev/null; pkill -x jarvis; sleep 1
[ "$1" = aus ] && { [ -f "$P" ] && mv "$P" "$P.AUS"; pkill -f "Jarvis.app/Contents/MacOS/jarvis"; echo "Autostart aus"; exit; }
[ "$1" = an ] || { echo "Aufruf: autostart.sh an | aus"; exit 1; }
# Vorgaenger "Skydive lokal" entladen, beenden und seinen LaunchAgent entfernen (die App selbst bleibt liegen)
launchctl bootout gui/$(id -u)/de.holzhey.skydive-lokal 2>/dev/null
pkill -f "Skydive lokal.app/Contents/MacOS/skydive"
[ -f ~/Library/LaunchAgents/de.holzhey.skydive-lokal.plist ] && mv ~/Library/LaunchAgents/de.holzhey.skydive-lokal.plist ~/Library/LaunchAgents/de.holzhey.skydive-lokal.plist.AUS
cat > "$P" <<X
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>Label</key><string>$L</string><key>ProgramArguments</key><array><string>$A/Contents/MacOS/jarvis</string></array><key>RunAtLoad</key><true/><key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict><key>ThrottleInterval</key><integer>5</integer><key>ProcessType</key><string>Interactive</string><key>StandardErrorPath</key><string>$HOME/Library/Logs/jarvis-fehler.log</string><key>StandardOutPath</key><string>$HOME/Library/Logs/jarvis-fehler.log</string></dict></plist>
X
plutil -lint "$P" >/dev/null && launchctl bootstrap gui/$(id -u) "$P" && echo "Autostart an"
