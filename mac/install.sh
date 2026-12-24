#!/bin/zsh
# Run once on the spare Mac, from the project folder:  zsh mac/install.sh
# Sets up Python, then schedules mac/run_update.sh with launchd (macOS's built-in scheduler).
set -e
cd "${0:A:h}/.."
DIR="$PWD"
LABEL="com.numberswithnik.clinik"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

echo "Project folder: $DIR"
# Prefer Homebrew's Python 3.12 (same version GitHub uses); fall back to the Mac's python3
PY=$(command -v /opt/homebrew/bin/python3.12 || command -v python3.12 || command -v python3)
echo "Using $PY ($($PY --version))"
"$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
chmod +x mac/run_update.sh
mkdir -p logs "$HOME/Library/LaunchAgents"

# Times are the Mac's local time: set the Mac's time zone to Eastern.
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/zsh</string><string>$DIR/mac/run_update.sh</string></array>
  <key>StartCalendarInterval</key>
  <array>
    <dict><key>Hour</key><integer>6</integer><key>Minute</key><integer>17</integer></dict>
    <dict><key>Hour</key><integer>14</integer><key>Minute</key><integer>17</integer></dict>
    <dict><key>Hour</key><integer>17</integer><key>Minute</key><integer>47</integer></dict>
  </array>
  <key>StandardOutPath</key><string>$DIR/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$DIR/logs/launchd.log</string>
</dict>
</plist>
PL

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Scheduled: 6:17am, 2:17pm, 5:47pm (Mac's local time)."
echo "Test it now with:  launchctl kickstart gui/$(id -u)/$LABEL   then check logs/"
