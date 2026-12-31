"""Two private desktops started in the same moment never take the same screen."""

import subprocess
import sys

from nightskill import private_desktop as pd


def test_a_display_number_is_held_from_the_moment_it_is_chosen(tmp_path, monkeypatch):
    monkeypatch.setattr(pd, "DISPLAYS", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path / "of-this-run"))
    monkeypatch.setattr(pd, "free_display", lambda start=70: start)  # nothing has started yet: every number looks free
    desk = pd.PrivateDesktop()  # it holds its number for as long as it lives
    first = desk._claim_display()
    other = subprocess.run([sys.executable, "-c", (
        "import sys, tempfile\nfrom nightskill import private_desktop as pd\n"
        f"pd.DISPLAYS = {str(tmp_path)!r}\npd.free_display = lambda start=70: start\n"
        "print(pd.PrivateDesktop()._claim_display())")], capture_output=True, text=True)
    assert first == 70 and other.stdout.strip() == "71", other.stderr
