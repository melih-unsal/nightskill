# The pipeline

Every run goes through the same stages, from an app nobody described to tested tools an agent can call. It first
understands the app (a web search and one look at its home screen), then learns it.
Click a stage to read what it does, or play one capability of LibreOffice Writer through all of them.

<div class="ns-pipe" data-ns-pipeline></div>

<noscript>
<p><img src="../pipeline.svg" alt="The nightskill pipeline: research, first look, explore, catalog, dedupe, tasks, codegen, test, ship" width="100%"></p>
</noscript>

## Why research first

Earlier versions learned an app by clicking: everything on the first screen, then everything on the screens that
opened. That finds the controls, but not what people use the app for, and it spends most of a run on screens nobody
needs. A person learning Photoshop reads about it first.

So a run starts with a small research subagent. It searches the web (Tavily, Brave or DuckDuckGo, see
[Web research](research.md)) for the app's main tasks and how to do them, and for the actions that would be harmful
in a real account: sending a message, posting, liking, deleting your data. Then one vision call reads the home
screen. The planner gets both, so its first task groups go straight to File > Export or Edit > Find and Replace
instead of to every toolbar button, and an action the research marked risky is never pressed.

With targets (`nightskill learn gimp -t "resize an image" -t "export as png"`) the run learns only those and stops
when every one is reached. Without targets it learns everything, as before, starting with the tasks the research
found.

## Why a catalog

Exploring wide is cheap: the accessibility tree is free, and the model is called only for screens nobody has seen.
The hard part is turning what was clicked into tools. Earlier versions built tools only from what the memory had
confirmed, so a run that clicked a few hundred controls shipped a handful of tools.

The catalog closes that gap. Every path of the app graph (the shortest route from the first screen, then one
action) is described once by a small model:

| Verdict | Meaning | Example in Writer |
| --- | --- | --- |
| capability | something a user can ask for, with its arguments | Replace all occurrences of a word (`search_text`, `replace_text`) |
| option | one field of a dialog whose capability takes it as an argument | the Match case check box in Find and Replace |
| navigation | it only opens a menu or moves the cursor | the Format menu |
| nothing | no user would ask for it | Tip of the Day |

A new capability is compared with the catalog by embedding similarity. A very close one is a copy. A fairly close
one goes to the model, which decides whether one tool would cover both: the Bold button, Format > Bold and ctrl+b
are one capability.

Capabilities nobody has done yet become task groups for the explorers ("Use: ..."), five at a time, so the run
does each one end to end with sample data. Codegen then builds one tool per capability.

## Why grounding

A generated tool fails its test for two common reasons: it names a control that does not exist, or its test passes
an argument value the screen does not offer. Before any test runs, every click, type and select step must name a
control the exploration saw with that role (a close match is suggested when it does not), and a test value of an
argument that picks a control must be the name of one. These tools go back to codegen with the reason, not to a
test that would fail.

Some failures say exactly what is missing, and are corrected without a model (`generation/mend.py`): an export that
stopped at the window that asks for a file name gets the path as an argument, a delete answers the app's question
about it, a switch that is on when the app starts gets an argument for on and off. Many new tools press the right
buttons and then read the wrong place for the proof. So a failed test also says where on the screen the effect shows
(a row, a text, a field, the window's title, only the picture), and the tool reads it there. A tool that stops at a
window with an OK presses it, and a test that names a row of an earlier session takes one that is there. A button that
only one view of the app has is reached by the switch the exploration used before it saw it (a tab, a view button, an
entry of the View menu). A setting is proven by opening its window again, a removed row by its absence. A test that misses its row in an app that
starts empty opens a sample file first, with a tool that passed its own test. The corrected
tool has to pass its test on the app like any other.

Each test starts from the same place. On a private desktop an app is opened again after the old one has closed, its
settings are put back as they were when it was opened first (a test that chose another language left every later one
with other menus), and its very first start, with its welcome windows, is ended once. A link the app opens is only written down
(`~/.local/share/nightskill/links.txt` of that desktop), so no browser comes up over the app.

Any other test that fails goes back to codegen with its output, and the fixed tool is tested again, up to two rounds. A
test that failed in its `setup`, because the tool it calls first failed (GIMP's open image, used by every edit),
never ran its own tool: it does not go to codegen, and it runs again, unchanged, once that tool is fixed.

## Stages and settings

| Stage | Where | Settings |
| --- | --- | --- |
| Research | `agents/research.py`, `search.py` | `TAVILY_API_KEY`, `BRAVE_API_KEY`, `NIGHTSKILL_SEARCH_PROVIDER`, `--no-research` |
| First look | `agents/orchestrator.py` (`look_at_home`) | model role `home_reader` in `config/models.yaml` |
| Explore | `agents/orchestrator.py`, `agents/subagent.py` | `NIGHTSKILL_MAX_PARALLEL_AGENTS`, budget, `-t/--target` |
| Catalog | `agents/catalog.py` | model role `cataloger` in `config/models.yaml` |
| Tasks | `agents/orchestrator.py` (`capability_groups`) | five capabilities per group |
| Memory | `memory/` | [Memory](memory.md) |
| Codegen | `generation/pipeline.py`, `generation/specs.py` | `NIGHTSKILL_GEN_MAX_TOOLS` (120), `NIGHTSKILL_GEN_UNTESTED_MIN_CONFIDENCE` (0.8) |
| Test | `generation/testing.py` | every free slot of the app's system |
| Ship | `generation/render.py` | [Outputs](outputs.md) |
