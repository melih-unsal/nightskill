# The pipeline

Every run goes through the same eight stages, from an app nobody described to tested tools an agent can call.
Click a stage to read what it does, or play one capability of LibreOffice Writer through all of them.

<div class="ns-pipe" data-ns-pipeline></div>

<noscript>
<p><img src="../pipeline.svg" alt="The nightskill pipeline: launch, explore, catalog, dedupe, tasks, codegen, test, ship" width="100%"></p>
</noscript>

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

## Stages and settings

| Stage | Where | Settings |
| --- | --- | --- |
| Explore | `agents/orchestrator.py`, `agents/subagent.py` | `NIGHTSKILL_MAX_PARALLEL_AGENTS`, budget |
| Catalog | `agents/catalog.py` | model role `cataloger` in `config/models.yaml` |
| Tasks | `agents/orchestrator.py` (`capability_groups`) | five capabilities per group |
| Memory | `memory/` | [Memory](memory.md) |
| Codegen | `generation/pipeline.py`, `generation/specs.py` | `NIGHTSKILL_GEN_MAX_TOOLS` (60) |
| Test | `generation/testing.py` | every free slot of the app's system |
| Ship | `generation/render.py` | [Outputs](outputs.md) |
