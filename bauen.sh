#!/bin/bash
# Baut "Jarvis.app". Aufruf: bauen.sh [echt]   (ohne "echt" zeigt die App nur, was sie tun wuerde)
set -e; cd "$(dirname "$0")"; A="Jarvis.app"; mkdir -p "$A/Contents/MacOS"
[ "$1" = echt ] && E=true || E=false
cat > "$A/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>de.holzhey.jarvis</string><key>CFBundleName</key><string>Jarvis</string><key>CFBundleExecutable</key><string>jarvis</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>0.2</string><key>LSUIElement</key><true/><key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSMicrophoneUsageDescription</key><string>Jarvis hört zu, solange Immer zuhören an ist oder du die Sprechtaste hältst. Der Ton bleibt auf diesem Mac.</string><key>NSSpeechRecognitionUsageDescription</key><string>Jarvis schreibt deinen Befehl lokal auf diesem Mac mit, während du sprichst.</string><key>SkydiveOrdner</key><string>$PWD</string><key>SkydiveEcht</key><$E/></dict></plist>
P
swiftc -O app/*.swift -o "$A/Contents/MacOS/jarvis"; codesign -s - -f "$A" 2>/dev/null; echo "gebaut (echt=$E)"
