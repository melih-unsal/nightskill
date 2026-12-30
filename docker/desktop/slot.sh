#!/bin/bash
# One sandbox slot: X display :N, its own HOME, D-Bus session and AT-SPI bus,
# a window manager and panel, VNC + noVNC for the control room, and the
# nightskill slot daemon that drives apps through accessibility APIs.
set -u
i=$1
export DISPLAY=":$i"
export HOME="/home/sandbox/slot$i"
mkdir -p "$HOME/Documents" "$HOME/.config"
SCREEN=${SCREEN:-1280x800}

# A restarted container keeps /tmp: a lock left by the previous Xvfb can name a PID that now belongs
# to another process, and Xvfb then refuses to start ("Server is already active").
rm -f "/tmp/.X$i-lock" "/tmp/.X11-unix/X$i"
Xvfb "$DISPLAY" -screen 0 "${SCREEN}x24" -nolisten tcp -ac +extension RANDR >/tmp/xvfb$i.log 2>&1 &
for _ in $(seq 1 50); do xdpyinfo -display "$DISPLAY" >/dev/null 2>&1 && break; sleep 0.2; done
if ! xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then
  echo "slot $i: display $DISPLAY did not start, see /tmp/xvfb$i.log" >&2
  exit 1
fi

eval "$(dbus-launch --sh-syntax)"
export DBUS_SESSION_BUS_ADDRESS
export NO_AT_BRIDGE=0 GTK_MODULES=gail:atk-bridge QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 \
       ACCESSIBILITY_ENABLED=1 GNOME_ACCESSIBILITY=1 GTK_A11Y=atspi NO_AT_BRIDGE=0 \
       XDG_CONFIG_HOME="$HOME/.config" XDG_RUNTIME_DIR="/tmp/runtime-slot$i"
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
gsettings set org.gnome.desktop.interface toolkit-accessibility true 2>/dev/null || true
/usr/libexec/at-spi-bus-launcher --launch-immediately >/tmp/atspi$i.log 2>&1 &
sleep 0.5

# Desktop look: dark gradient wallpaper, openbox, a slim panel with a clock.
hsetroot -add "#141026" -add "#2b2150" -gradient 160 >/dev/null 2>&1 || xsetroot -solid "#1b1535"
openbox >/tmp/openbox$i.log 2>&1 &
tint2 >/tmp/tint2$i.log 2>&1 &

x11vnc -display "$DISPLAY" -rfbport $((5900 + i)) -shared -forever -nopw -quiet -noxdamage -noxrecord \
       -cursor arrow >/tmp/x11vnc$i.log 2>&1 &
websockify --web /usr/share/novnc $((6080 + i)) "localhost:$((5900 + i))" >/tmp/novnc$i.log 2>&1 &

cd /opt/nightskill
exec /opt/venv/bin/python -m nightskill.sandbox.daemon --slot "$i" --host 0.0.0.0 --port $((7000 + i))
