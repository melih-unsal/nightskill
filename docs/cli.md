---
description: "The nightskill command line: start and control runs, inspect cost, test generated tools and install skills."
---

# Command line

```text
nightskill learn APP [--budget USD] [--follow]   start a run and open the live page
nightskill runs | status RUN | cost [RUN]        inspect runs and spend
nightskill pause | resume | step | stop RUN      control a run (resume also works after a restart)
nightskill speed RUN 2 | budget RUN 1.00         playback speed, raise the budget
nightskill generate RUN                          re-run generation for a run
nightskill test APP [--e2e]                      run the generated tests on this machine
nightskill install-skills APP [--agent A]        copy skills to claude, codex, gemini, copilot or all (asks first)
nightskill memory l0 | search Q | grep P | promote | approve ID | reject ID
nightskill providers | doctor | hello            check providers, services, slots and tracing
nightskill daemon [--port 7101] [--host 0.0.0.0] serve this machine's desktop as a slot (Windows, macOS, Linux)
```

The CLI talks to the API over HTTP, so it works the same on the host and inside the containers
(`docker compose exec api nightskill runs`).
