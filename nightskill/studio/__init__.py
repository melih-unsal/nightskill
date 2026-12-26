"""nightskill Studio: the part a person without a terminal uses.

A thing done once in a website becomes a flow of cards that anybody can read, change and run again without a model. The app
(studio/desktop) starts `python -m nightskill.studio serve` and talks to it over stdin and stdout (engine.py). An agent
teaches and runs flows over MCP (agent.py). A flow is a web job (web_job.py), so `nightskill run NAME` knows it, too.
"""
