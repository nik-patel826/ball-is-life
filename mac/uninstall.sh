#!/bin/zsh
# Stops the scheduled refreshes on this Mac.
LABEL="com.numberswithnik.clinik"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null && echo "Stopped." || echo "Wasn't running."
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
