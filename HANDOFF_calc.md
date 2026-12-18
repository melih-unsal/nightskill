# Devir: LibreOffice Calc'ı üç düzeltmeyle yeniden çalıştır

Bu talimatı yeni bir Claude Code oturumuna yapıştır (melih-unsal/nightskill reposu), ya da yeni oturuma
"claude/pensive-newton-aahdxn branch'indeki HANDOFF_calc.md dosyasını oku ve uygula" de.
Bu dosya sadece devir içindir: PR açmadan önce sil ve silmeyi ayrı bir commit olarak yap.

## Görev
`claude/pensive-newton-aahdxn` branch'inde üç düzeltme var (son üç commit):
1. Yeni açılan pencerede fareyi bir kez gezdirip LibreOffice araç çubuğu koordinatlarını oturtmak (atspi driver).
2. Sheet hücrelerini sonuç yeri olarak okumak (snapshot, statehash, result_targets, runtime read).
3. Katalog path'lerini temizlemek ve her yeteneği LLM ile tekrar kontrol etmek (catalog.recheck).

Branch'i checkout et, LibreOffice Calc'ı boş bir veritabanında $3 bütçeyle, iki masaüstü slotuyla çalıştır.
Keşif yaklaşık 4 tura gelince wrap_up gönder:
`curl -s -X POST localhost:8112/api/runs/<run_id>/control -H 'content-type: application/json' -d '{"action":"wrap_up"}'`

Karşılaştırma (ilk gece, düzeltmelerden önce): 32 araç üretildi, 7'si statik kontrolde elendi, 25'i test edildi,
5'i ilk denemede, 12'si düzeltmelerden sonra doğrulandı, maliyet $1.12.
Sonuç belirgin şekilde iyiyse: PR aç (main'e), CI geçince rebase ile merge et. Commit ve PR yazarı:
"Melih Unsal <melihunsal.ai@gmail.com>", Claude co-author yok. Kullanıcıya Türkçe, em dash olmadan cevap ver.

## Kurulum (bu container'da çalışan adımlar)
- Paketler: `docker/desktop/Dockerfile` içindeki apt listesi (xvfb, openbox, hsetroot, dbus-x11, at-spi2-core,
  python3-pyatspi, gir1.2-atspi-2.0, xdotool, x11-utils, libreoffice-calc, libreoffice-writer, libreoffice-gtk3, imagemagick).
- Python: `python3 -m venv --system-site-packages /opt/venv && /opt/venv/bin/pip install -e /home/user/nightskill`
  (pyatspi sistemden gelir).
- Docker: `dockerd` arka planda, sonra
  `docker run -d --name pg -p 5439:5432 -e POSTGRES_PASSWORD=postgres pgvector/pgvector:pg17`,
  `PGPASSWORD=postgres psql -h localhost -p 5439 -U postgres -f docker/postgres/init.sql`,
  `docker run -d --name redis -p 6380:6379 redis:7-alpine redis-server --requirepass nightskill`,
  `docker exec pg psql -U postgres -c "create database calc_v2 owner nightskill"` ve
  `docker exec pg psql -U postgres -d calc_v2 -c "create extension if not exists vector"`.
- Slotlar: aşağıdaki slot.sh ile `bash slot.sh 1` ve `bash slot.sh 2` (arka planda); `curl localhost:7001/health`.
- Çalıştırma:
  `RUN_DB_URL=postgresql+psycopg://nightskill:nightskill@localhost:5439/calc_v2 RUN_SLOTS="d1=http://127.0.0.1:7001,d2=http://127.0.0.1:7002" RUN_PARALLEL=2 RUN_API_PORT=8112 python writer_run.py libreoffice-calc 3.0 <data_dir> <out_dir> > calc2.log 2>&1 &`
- Rapor: `<out_dir>/libreoffice-calc/report.md`.

## slot.sh
```bash
#!/bin/bash
set -u
i=$1
export DISPLAY=":$i"
export HOME="/home/sandbox/slot$i"
mkdir -p "$HOME/Documents" "$HOME/.config"
rm -f "/tmp/.X$i-lock" "/tmp/.X11-unix/X$i"
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp -ac +extension RANDR >/tmp/xvfb$i.log 2>&1 &
for _ in $(seq 1 50); do xdpyinfo -display "$DISPLAY" >/dev/null 2>&1 && break; sleep 0.2; done
eval "$(dbus-launch --sh-syntax)"
export DBUS_SESSION_BUS_ADDRESS
export NO_AT_BRIDGE=0 GTK_MODULES=gail:atk-bridge QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 \
       ACCESSIBILITY_ENABLED=1 GNOME_ACCESSIBILITY=1 GTK_A11Y=atspi SAL_USE_VCLPLUGIN=gtk3 \
       XDG_CONFIG_HOME="$HOME/.config" XDG_RUNTIME_DIR="/tmp/runtime-slot$i"
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
gsettings set org.gnome.desktop.interface toolkit-accessibility true 2>/dev/null || true
/usr/libexec/at-spi-bus-launcher --launch-immediately >/tmp/atspi$i.log 2>&1 &
sleep 0.5
hsetroot -solid "#1b1535" >/dev/null 2>&1
openbox >/tmp/openbox$i.log 2>&1 &
cd /home/user/nightskill
exec env PYTHONPATH=/home/user/nightskill /opt/venv/bin/python -m nightskill.sandbox.daemon --slot "$i" --port $((7000 + i))
```

## writer_run.py
```python
"""Run nightskill on a desktop app against the native desktop slots of this container, lite style."""
import asyncio, os, sys
from pathlib import Path
from rich.console import Console
import nightskill.lite as L

app = sys.argv[1]
budget = float(sys.argv[2])
data = Path(sys.argv[3]).resolve()
outputs = Path(sys.argv[4]).resolve()
os.environ["NIGHTSKILL_DATA_DIR"] = str(data)
os.environ["NIGHTSKILL_OUTPUTS_DIR"] = str(outputs)
os.environ.setdefault("ANTHROPIC_API_KEY", os.environ.get("ANTHROPIC_APP_API_KEY", ""))
from nightskill.config import _base_settings
_base_settings.cache_clear()
opts = L.LiteOptions(budget_usd=budget, open_browser=False, data_dir=data, api_port=int(os.environ.get("RUN_API_PORT", "8100")),
                     extra_env={"NIGHTSKILL_EXTRA_SLOTS": os.environ.get("RUN_SLOTS", "d1=http://127.0.0.1:7001,d2=http://127.0.0.1:7002"),
                                "NIGHTSKILL_MAX_PARALLEL_AGENTS": os.environ.get("RUN_PARALLEL", "2"),
                                "NIGHTSKILL_MAX_RUN_USD": str(budget), "NIGHTSKILL_GLOBAL_MAX_USD": "100"})
async def register(target):
    return target
L.register_app = register
console = Console(width=140)
folder = L.lite_dir(data); folder.mkdir(parents=True, exist_ok=True)
db_url = os.environ["RUN_DB_URL"]
class _NoPg:
    def cleanup(self): pass
pg = _NoPg()
try:
    L.apply_env(*L.lite_env(opts, db_url, data, False))
    out = asyncio.run(L._run(app, opts, console, None))
    print("RESULT", out)
finally:
    pg.cleanup()
```
