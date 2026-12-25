#!/bin/bash
# Runs a desktop app on a screen that nobody sees, and takes a picture of it.
# usage: private_desktop.sh PICTURE.png APP [ARGUMENTS]
picture=$1; shift
export DISPLAY=:77 GTK_MODULES=gail:atk-bridge QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 GTK_A11Y=atspi
unset WAYLAND_DISPLAY
Xvfb $DISPLAY -screen 0 1280x800x24 -nolisten tcp & screen=$!
trap 'kill $screen' EXIT
sleep 1
dbus-run-session -- bash -c '
  "$@" & app=$!
  sleep "${WAIT:-6}"
  import -window root "$0"                                    # ImageMagick
  [ -n "$READ" ] && python3 "$READ" > "${0%.png}.txt"         # the controls as text
  kill $app
' "$picture" "$@"
