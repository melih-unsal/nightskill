#!/bin/bash
# The quickstart of README.md on a machine that has never seen nightskill: what works, how long it takes, what it downloads.
#   scripts/quickstart.sh ["nightskill[demo]" or a wheel with [demo]]
set -u
WHAT=${1:-nightskill[demo]}
net=$(awk '$2 == "00000000" {print $1; exit}' /proc/net/route)
rx() { cat "/sys/class/net/$net/statistics/rx_bytes"; }
began=$(date +%s); bytes=$(rx)
step() { echo "== $1: $(($(date +%s) - began)) s, $((($(rx) - bytes) / 1000000)) MB downloaded so far"; }

command -v uv >/dev/null || { curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1; }
export PATH="$HOME/.local/bin:$PATH"
step "uv is there"
uv tool install --quiet "$WHAT" || exit 1
step "installed"
answer=""
# A bare container lacks system libraries. nightskill names the command that installs them: that one is run, as a person would.
for try in 1 2 3; do
  nightskill demo > demo.log 2>&1 &
  demo=$!
  for _ in $(seq 300); do
    kill -0 $demo 2>/dev/null || break
    if grep -q "^Ready" demo.log; then
      answer=$(nightskill run admin_panel_filter_customers_by_status status=Lead 2>&1) && break
    fi
    sleep 1
  done
  [ -n "$answer" ] && break
  step "try $try of the demo stopped"
  grep "^error\|^fix" demo.log
  tail -n 5 "$HOME/.nightskill/demo/crm.log" 2>/dev/null
  fix=$(sed -n 's/^fix.*`\(.*\)`.*/\1/p' demo.log)
  [ -n "$fix" ] || break
  bash -c "$fix" >/dev/null 2>&1
  step "its fix was run"
done
step "the first tool call"
echo "--- what nightskill demo said"; grep -v "% of" demo.log
echo "--- what the tool answered"; echo "$answer"
kill $demo 2>/dev/null
du -shc "$HOME/.local/share/uv" "$HOME/.cache/ms-playwright" "$HOME/.cache/uv" 2>/dev/null
echo "$answer" | grep -q "Lead"
