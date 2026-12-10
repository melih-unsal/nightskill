#!/bin/bash
# Start DESKTOP_SLOTS independent desktops. Exit (and let docker restart us) if one dies.
set -u
N=${DESKTOP_SLOTS:-2}
echo "nightskill desktop: starting $N slot(s) at ${SCREEN:-1280x800}"
for i in $(seq 1 "$N"); do
  /opt/desktop/slot.sh "$i" &
done
wait -n
echo "nightskill desktop: a slot exited, stopping container" >&2
exit 1
