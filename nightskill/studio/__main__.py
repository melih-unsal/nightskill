"""python -m nightskill.studio serve: the engine of the app. mcp: the tools for an agent."""

from __future__ import annotations

import asyncio
import sys


def main(args: list[str] | None = None) -> None:
    if (args or sys.argv[1:2]) == ["copilot-hook"]:  # Claude Code waits for it: nothing else is loaded
        from nightskill.copilot_hook import run

        sys.argv.pop(1)
        run()
        return
    from nightskill.studio.home import settle

    settle()
    what = (args or sys.argv[1:] or [""])[0]
    if what == "serve":
        from nightskill.studio.engine import serve

        asyncio.run(serve())
    elif what == "copilot-learn":  # started by the hook of Claude Code (nightskill/copilot_hook.py)
        from nightskill.copilot import learn

        asyncio.run(learn())
    elif what == "mcp":
        from nightskill.studio.agent import serve as tools

        asyncio.run(tools())
    else:
        sys.exit("say serve or mcp")


if __name__ == "__main__":
    main()
