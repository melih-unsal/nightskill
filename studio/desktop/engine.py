"""Packs the engine (nightskill/studio) as one program: python studio/desktop/engine.py. It lands in studio/desktop/engine/.

It holds Python and the driver of the browser, but no browser: Chrome, Edge or Chromium of the computer is used."""

from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).resolve().parent

PyInstaller.__main__.run([
    str(HERE / "start_engine.py"), "--name", "nightskill-engine", "--onedir", "--console", "--noconfirm", "--clean",
    "--distpath", str(HERE / "engine"), "--workpath", str(HERE / "engine" / "work"), "--specpath", str(HERE / "engine" / "work"),
    "--collect-submodules", "nightskill.studio", "--collect-data", "nightskill.studio", "--collect-data", "playwright",
    # What the learning side of nightskill uses, and the engine does not.
    *[a for name in ("langchain", "langgraph", "fastembed", "onnxruntime", "sqlalchemy", "psycopg", "tkinter", "matplotlib", "numpy", "pandas", "pytest", "IPython") for a in ("--exclude-module", name)],
])
