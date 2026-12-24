"""An office app writes what an agent typed: LibreOffice starts with its AutoCorrect off in nightskill's own desktop."""

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest
import yaml

APPS = yaml.safe_load((Path(__file__).parents[1] / "config/apps.yaml").read_text())["apps"]
OFFICE = ("libreoffice-calc", "libreoffice-writer", "libreoffice-impress")
linux = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the command runs where the desktop apps do")


@linux
def test_the_settings_are_added_once_and_keep_yours(tmp_path: Path) -> None:
    prepare = {APPS[a]["prepare"] for a in OFFICE}
    assert len(prepare) == 1
    file = tmp_path / ".config/libreoffice/4/user/registrymodifications.xcu"

    def start() -> str:
        subprocess.run(["bash", "-c", *prepare], env={**os.environ, "HOME": str(tmp_path)}, check=True)
        return file.read_text()

    fresh = start()
    assert fresh.count('<value>false</value>') == 13 and fresh.count("<item") == 13 and '"ChangeDash"' in fresh
    import xml.etree.ElementTree as ET

    assert len(ET.fromstring(fresh)) == 13
    assert start() == fresh
    file.write_text('<?xml version="1.0"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/mine"/></oor:items>\n')
    kept = start()
    assert '"/mine"' in kept and len(ET.fromstring(kept)) == 14


def test_the_tools_carry_it_and_your_own_home_is_left_alone(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from nightskill.generation.render import app_runtime_spec

    assert app_runtime_spec({"name": "x", **APPS["libreoffice-calc"]})["prepare"]
    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(DESKTOP_COORDS=0, STATE_SHOWING="showing"))
    from nightskill.drivers import atspi

    monkeypatch.delenv("DESKTOP_SLOTS", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert not atspi.own_home()
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "private-desktop" / "slot101")
    assert atspi.own_home()
    writer = APPS["libreoffice-writer"]
    old = {"name": "libreoffice-writer", "launch": writer["launch"]}  # a server of an older nightskill
    assert atspi.settings_of(old) == writer["prepare"] == atspi.settings_of({"name": "x", **writer})
    assert atspi.settings_of({**old, "launch": "my-office"}) == "" == atspi.settings_of({"name": "gedit", "launch": "gedit"})
