"""What Claude Code runs when a session begins and when you send a request. It has to be quick: no import of nightskill, no model.

    python -I -S copilot_hook.py STATE_FILE [AGENT]        the event comes on stdin, as JSON. AGENT: codex, gemini, cursor or openclaw

When a session begins it has the earlier ones looked at in the background, and says what nightskill knows about the project. When a request asks for a tool that was put away, that
tool is put back, and stays. With a request about the code it also says where in the project that probably is (copilot_find.py). A hook must never be in the way: whatever goes wrong here, it says nothing and ends well.
"""

import json
import os
import re
import sys
import time

AHEAD = 50  # seconds that the small model has. The hook itself has 60
BEGINS, ASKED = ("SessionStart", "sessionStart"), ("UserPromptSubmit", "BeforeAgent", "beforeSubmitPrompt")  # one thing, by the names that the agents have for it
# The small model of each agent: how it is called, a part of its name, and dollars for a million tokens (input, output, from the cache)
SMALL = {"claude": ("haiku", "haiku", (0.10, 0.50, 0.01)), "codex": ("gpt-6-luna", "luna", (0.10, 0.50, 0.01)), "gemini": ("gemini-3.5-flash-lite", "flash-lite", (0.30, 2.50, 0.03))}

ALONE = "opus"  # a larger model that the small one does not go ahead of: it was cheaper without (docs/copilot.md)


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


def heard(state_file, agent):
    """Leaves a mark that this agent did run the hook: Codex asks you first, and until then nothing of nightskill works there."""
    with open(os.path.join(os.path.dirname(state_file), f"heard-{agent}"), "w", encoding="utf-8"):
        pass


def learn(state_file, state):
    """Has the sessions that are over looked at, by a process of its own that nobody waits for. At most every ten minutes."""
    mark = os.path.join(os.path.dirname(state_file), "learned")
    if os.path.exists(mark) and time.time() - os.path.getmtime(mark) < 600:
        return
    with open(mark, "w", encoding="utf-8"):
        pass
    apart(state_file, state["learn"])


def apart(state_file, command):
    """Starts a process that nobody waits for."""
    import subprocess

    alone = {"creationflags": 0x00000008 | 0x08000000} if os.name == "nt" else {"start_new_session": True}
    with open(os.path.join(os.path.dirname(state_file), "log.txt"), "a", encoding="utf-8") as out:
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=out, cwd=os.path.dirname(state_file), **alone)


def finder():
    """copilot_find.py beside this file. Python looks for nothing there by itself, since it was started with -I."""
    if getattr(sys, "frozen", False):
        from nightskill import copilot_find

        return copilot_find
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location("copilot_find", os.path.join(os.path.dirname(os.path.abspath(__file__)), "copilot_find.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checkout_of(cwd):
    """The folder whose files are worked on: for a worktree the worktree. None outside of git."""
    d = os.path.realpath(cwd or ".")
    while not os.path.exists(os.path.join(d, ".git")):
        if d == (d := os.path.dirname(d)):
            return None
    return d


def place(state_file, state, event, agent="claude"):
    """Where in the project this request belongs. Once for a place in a session, since Claude has read it by then."""
    root, folder = checkout_of(event.get("cwd")), os.path.dirname(state_file)
    if not root or event.get("prompt", "").lstrip()[:1] in "/!#":
        return ""
    text = finder().hint(event.get("prompt", ""), root, folder, home=root_of(root))
    first = text.split("\n")[1:2]
    told_file = os.path.join(folder, "told.json")
    try:
        with open(told_file, encoding="utf-8") as f:
            told = json.load(f)
    except (OSError, ValueError):
        told = {}
    session = str(event.get("session_id", ""))
    if not text or first[0] in told.get(session, []):
        return ""
    told[session] = [*told.pop(session, []), first[0]]
    write(told_file, dict(list(told.items())[-50:]))
    if agent in SMALL and (state.get("ahead") or {}).get(agent) and not any(x in model_of(state, event, agent) for x in (SMALL[agent][1], ALONE)):
        text = ahead(state_file, state, event, root, text, agent) or text
    return text


def openclaw(state_file, state, event):
    """OpenClaw asks with a plugin (copilot_openclaw.js). It runs the searches of the small model itself, so they come back with an event of their own."""
    root, main_model = checkout_of(event.get("cwd")), str(event.get("model") or "")
    if event.get("hook_event_name") == "searched":
        return {"place": weigh(state_file, state, event, root, [{"text": "", "tokens": 0, "usd": 0, **x} for x in event["answers"]], time.time() - event.get("seconds", 0))}
    out = {"notes": state.get("projects", {}).get(root_of(event.get("cwd")), {}).get("told") or ""} if event.get("first") else {}
    if found := place(state_file, state, event, "openclaw") if state.get("find") else "":
        out["place"] = found
        if (state.get("ahead") or {}).get("openclaw") and event.get("small") and event["small"] != main_model and not any(x in main_model for x in (*(s[1] for s in SMALL.values()), ALONE)):
            out["asks"] = questions(state_file, state, event, root, found)
    return out


def model_of(state, event, agent="claude"):
    """The model of this session as far as it can be known: what answered last, what the settings say, or what answered in the session before. Empty when nothing says it."""
    if event.get("model"):
        return str(event["model"])
    past = str(event.get("transcript_path") or "")
    if (last := answered(past, agent)) or agent != "claude":
        return last
    if os.environ.get("ANTHROPIC_MODEL"):
        return os.environ["ANTHROPIC_MODEL"]
    try:
        with open(state["settings"], encoding="utf-8") as f:
            if (model := str(json.load(f).get("model") or "default")) != "default":
                return model
    except (OSError, ValueError, KeyError):
        pass
    try:  # the default depends on the plan, and the first request of a session does not say it
        with os.scandir(os.path.dirname(past)) as rows:
            before = max((x.stat().st_mtime, x.path) for x in rows if x.name.endswith(".jsonl") and x.name != os.path.basename(past))
        return answered(before[1], agent)
    except (OSError, ValueError):
        return ""


def answered(path, agent):
    """The model of the last answer in the file of a session."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 400_000))
            last = re.findall(rb'"model":\s?"(claude-[\w.-]+)"' if agent == "claude" else rb'"model":\s?"([\w.-]+)"', f.read())
    except OSError:
        return ""
    return last[-1].decode() if last else ""


def agent_command(agent, program):
    """How its small model is asked something on stdin. It can read and search, and nothing else."""
    model = SMALL[agent][0]
    if agent == "codex":
        home = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
        try:
            with open(os.path.join(home, "config.toml"), encoding="utf-8") as f:
                own = re.search(r"^\s*model_provider\s*=", f.read(), re.M)  # then the login is in there
        except OSError:
            own = None
        return [program, "exec", "--json", "--ephemeral", "--skip-git-repo-check", "-s", "read-only", "-m", model, *([] if own else ["--ignore-user-config"]),
                "-c", "model_reasoning_effort=low", "-c", "web_search=disabled", "--disable", "hooks", "--disable", "apps", "--disable", "plugins", "-"]
    if agent == "gemini":
        return [program, "-m", model, "--approval-mode", "plan", "-o", "json"]
    return [program, "-p", "--model", model, "--tools", "Read,Grep,Glob", "--allowedTools", "Read", "Grep", "Glob", "--max-turns", "12", "--strict-mcp-config",
            "--no-session-persistence", "--output-format", "json", "--settings", '{"disableAllHooks": true}']


def agent_answer(agent, out):
    """What it said, with its tokens and their price, from what the command wrote."""
    got = {"text": "", "tokens": 0, "usd": 0.0}
    if agent == "claude":
        said = json.loads(out)
        said = said[-1] if isinstance(said, list) else said  # "verbose" is on in Claude Code: every message, the result last
        tokens = sum(u.get(k, 0) for u in (said.get("modelUsage") or {}).values() for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"))
        return {"text": "" if said.get("is_error") else str(said.get("result") or ""), "tokens": tokens, "usd": said.get("total_cost_usd", 0)}
    new = cached = wrote = 0
    if agent == "codex":
        for line in out.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") == "item.completed" and e.get("item", {}).get("type") == "agent_message":
                got["text"] = e["item"].get("text", "")
            elif e.get("type") == "turn.completed":
                u = e.get("usage") or {}
                new, cached, wrote = new + u.get("input_tokens", 0), cached + u.get("cached_input_tokens", 0), wrote + u.get("output_tokens", 0)
    else:
        said = json.loads(out[out.index("{"):])
        got["text"] = str(said.get("response") or "")
        for m in ((said.get("stats") or {}).get("models") or {}).values():
            u = m.get("tokens") or {}
            new, cached, wrote = new + u.get("prompt", 0), cached + u.get("cached", 0), wrote + u.get("candidates", 0) + u.get("thoughts", 0)
    p = SMALL[agent][2]
    got["tokens"], got["usd"] = new + wrote, round(((new - cached) * p[0] + cached * p[2] + wrote * p[1]) / 1e6, 6)
    return got


def ahead(state_file, state, event, root, found, agent="claude"):
    """Sends the small model ahead twice at the same time, with the login of the agent: what both find is mostly right."""
    import subprocess
    from concurrent.futures import ThreadPoolExecutor as ThreadPool

    command, asks, started = agent_command(agent, state["ahead"][agent]), questions(state_file, state, event, root, found), time.time()
    with ThreadPool(len(asks)) as pool:
        answers = list(pool.map(lambda ask: answer(subprocess, agent, command, ask, root), asks))
    return weigh(state_file, state, event, root, answers, started)


def questions(state_file, state, event, root, found):
    """What the small model is asked: the same twice, and the second time with other places to begin from."""
    asks = [[state["ahead"]["ask"], event["prompt"], found]]
    if state["ahead"].get("twin"):
        asks.append([state["ahead"]["twin"], event["prompt"], found, finder().inside(found, root, os.path.dirname(state_file))])
    return ["\n\n".join(x for x in ask if x) for ask in asks]


def weigh(state_file, state, event, root, answers, started):
    """What both answers name goes along with its code, what only one names as a name."""
    row = {"usd": sum(x["usd"] for x in answers), "tokens": sum(x["tokens"] for x in answers)}
    sure, unsure = finder().agreed([x["text"] for x in answers], root)
    row["named"] = list(dict.fromkeys(x[0] for x in sure))  # compared with what is changed later (copilot.outcomes)
    with open(os.path.join(os.path.dirname(state_file), "ahead.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": started, "session": event.get("session_id"), "seconds": round(time.time() - started, 1), **row}) + "\n")
    return finder().brief([], sure + unsure, root) if root_of(root) in state.get("quiet", []) else finder().brief(sure, unsure, root)


def answer(subprocess, agent, command, ask, root):
    """What the small model said. Nothing when it did not come to an end in time."""
    try:
        return agent_answer(agent, subprocess.run(command, input=ask.encode(), capture_output=True, cwd=root, timeout=AHEAD).stdout.decode("utf-8", "replace"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"text": "", "tokens": 0, "usd": 0}


def same(event):
    """The event of any agent in the words of Claude Code."""
    event = dict(event)
    if not event.get("cwd") and event.get("workspace_roots"):  # Cursor
        event["cwd"] = event["workspace_roots"][0]
    event["prompt"] = re.sub(r"^(\s*<hook_context>.*?</hook_context>)+\s*", "", str(event.get("prompt") or ""), flags=re.S)  # Gemini CLI puts there what the session was told
    return event


def main():
    state_file = sys.argv[1]
    with open(state_file, encoding="utf-8") as f:
        state = json.load(f)
    if sys.argv[2:3] == ["index"]:
        finder().index(sys.argv[3], os.path.dirname(state_file), 120)
        finder().remember(sys.argv[3], os.path.dirname(state_file))
        return
    event = same(json.loads(sys.stdin.buffer.read().decode("utf-8", "replace")))
    agent = sys.argv[2] if sys.argv[2:] else "claude"
    what, text = event.get("hook_event_name"), ""
    begins = what in BEGINS or event.get("first")
    if agent != "claude":
        heard(state_file, agent)
        if any(x and event["prompt"].startswith(x[:200]) for k, x in (state.get("ahead") or {}).items() if k in ("ask", "twin")):  # the question of the small model itself
            return
    if begins and state.get("learn"):
        try:
            learn(state_file, state)
        except OSError:  # nightskill is gone or moved: what is known is still said
            pass
    if begins and (root := checkout_of(event.get("cwd"))):  # so that the first request does not wait for it
        command = [sys.executable, "copilot-hook"] if getattr(sys, "frozen", False) else [sys.executable, "-I", "-S", os.path.abspath(__file__)]
        try:
            apart(state_file, [*command, os.path.abspath(state_file), "index", root])
        except OSError:
            pass
    if agent == "openclaw":
        print(json.dumps(openclaw(state_file, state, event)))
        return
    if begins and event.get("source") != "resume":  # a resumed session has it already
        text = state.get("projects", {}).get(root_of(event.get("cwd")), {}).get("told") or ""
    elif what in ASKED:
        asked = event["prompt"]
        away = state.get("away", {}).get("tools", []) if agent == "claude" else []
        names = [n for n in away if re.search(state["words"].get(n, r"(?!)"), asked, re.I)]
        if names:
            put_back(state_file, state, names)
        text = place(state_file, state, event, agent) if state.get("find") else ""
    if text:
        print(json.dumps({"additional_context": text} if agent == "cursor" else {"hookSpecificOutput": {"hookEventName": what, "additionalContext": text}}))


def run():
    try:
        main()
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    run()
