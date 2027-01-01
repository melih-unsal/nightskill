"""What Claude Code runs when a session begins and when you send a request. It has to be quick: no import of nightskill, no model.

    python -I -S copilot_hook.py STATE_FILE        the event comes on stdin, as JSON

When a session begins it has the earlier ones looked at in the background, and says what nightskill knows about the project. When a request asks for a tool that was put away, that
tool is put back, and stays. A hook must never be in the way: whatever goes wrong here, it says nothing and ends well.
"""

import json
import os
import re
import sys
import time


def root_of(cwd):
    """The folder of the project: the one with .git, and for a worktree the one it was made from."""
    d = os.path.realpath(cwd or ".")
    while True:
        git = os.path.join(d, ".git")
        if os.path.isdir(git):
            return d
        if os.path.isfile(git):
            with open(git, encoding="utf-8") as f:
                at = f.read().partition("gitdir:")[2].strip()
            home = re.split(r"[/\\]\.git[/\\]worktrees[/\\]", os.path.join(d, at))
            return os.path.realpath(home[0]) if len(home) > 1 else d
        up = os.path.dirname(d)
        if up == d:
            return os.path.realpath(cwd or ".")
        d = up


def write(path, data):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def put_back(state_file, state, names):
    """Takes tools off the list of what is put away, in the state of nightskill and in the settings of Claude Code."""
    with open(state["settings"], encoding="utf-8") as f:
        settings = json.load(f)
    deny = settings.get("permissions", {}).get("deny", [])
    settings["permissions"]["deny"] = [x for x in deny if x not in names]
    write(state["settings"], settings)
    state["away"]["tools"] = [x for x in state["away"]["tools"] if x not in names]
    state["spans"] = [x if "to" in x else {**x, "to": time.time()} for x in state.get("spans", [])]  # from here on other tokens are sent
    state["kept"] = sorted({*state.get("kept", []), *names})
    write(state_file, state)


def learn(state_file, state):
    """Has the sessions that are over looked at, by a process of its own that nobody waits for. At most every ten minutes."""
    mark = os.path.join(os.path.dirname(state_file), "learned")
    if os.path.exists(mark) and time.time() - os.path.getmtime(mark) < 600:
        return
    with open(mark, "w", encoding="utf-8"):
        pass
    import subprocess

    apart = {"creationflags": 0x00000008 | 0x08000000} if os.name == "nt" else {"start_new_session": True}
    with open(os.path.join(os.path.dirname(state_file), "log.txt"), "a", encoding="utf-8") as out:
        subprocess.Popen(state["learn"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, cwd=os.path.dirname(state_file), **apart)


def main():
    state_file = sys.argv[1]
    with open(state_file, encoding="utf-8") as f:
        state = json.load(f)
    event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    what, text = event.get("hook_event_name"), ""
    if what == "SessionStart" and state.get("learn"):
        try:
            learn(state_file, state)
        except OSError:  # nightskill is gone or moved: what is known is still said
            pass
    if what == "SessionStart" and event.get("source") != "resume":  # a resumed session has it already
        text = state.get("projects", {}).get(root_of(event.get("cwd")), {}).get("told") or state.get("told", "")
    elif what == "UserPromptSubmit":
        asked = event.get("prompt", "")
        away = state.get("away", {}).get("tools", [])
        names = [n for n in away if re.search(state["words"].get(n, r"(?!)"), asked, re.I)]
        if names:
            put_back(state_file, state, names)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": what, "additionalContext": text}}))


def run():
    try:
        main()
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    run()
