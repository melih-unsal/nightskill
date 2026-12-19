---
description: "Use the tools nightskill learned outside MCP: OpenAPI, OpenAI and Anthropic tool schemas, a Python module, a command line or a REST server."
---

# Export to other formats

The MCP server is one way to use the tools of a learned app. `nightskill export` writes the same tools in the
formats other stacks expect.

```bash
nightskill export todo                       # every format, in outputs/todo/export/
nightskill export todo --as openapi,rest     # only some
nightskill export todo --out ./todo-tools --port 9000
```

| `--as` | file | what it is for |
|---|---|---|
| `openapi` | `openapi.json` | OpenAPI 3.1, one `POST /tools/NAME` per tool: Postman, API gateways, GPT actions |
| `openai` | `openai_tools.json` | the `tools` list of the OpenAI Chat Completions and Responses APIs (strict schemas) |
| `anthropic` | `anthropic_tools.json` | the `tools` list of the Anthropic Messages API |
| `python` | `APP_tools.py` | a Python module, one typed function per tool |
| `cli` | `APP_cli.py` | a command line, one subcommand per tool |
| `rest` | `rest_server.py` | an HTTP server (standard library only) that serves `openapi.json` |

## Running the tools

The python, cli and rest files drive the real app, like the MCP server, and like it they start a browser or a private
desktop on this computer when none runs. To use another one, point `NIGHTSKILL_SANDBOX_URL` at it.
`ns_runtime.py` and `tool_specs.json` are copied next to them, so the folder works on its own.

```bash
cd outputs/todo/export
python todo_cli.py todo_add --title "Buy milk"
python -c "import todo_tools; print(todo_tools.todo_show_active())"
python rest_server.py &
curl -X POST localhost:8765/tools/todo_add -d '{"title": "Walk the dog"}'
```

The REST server answers `200 {"result": ...}`, `403` when the policy refused the call or it waits for your
approval, `422` when the app did not do what the tool expects, and `400` for wrong arguments.
`GET /tools` lists the tools and `GET /openapi.json` describes them.

## With a model API

The schema files only describe the tools; your code runs each call the model asks for with the python module:

```python
import anthropic, json, todo_tools

client = anthropic.Anthropic()
tools = json.load(open("anthropic_tools.json"))
msg = client.messages.create(model="claude-sonnet-5-5", max_tokens=1024, tools=tools,
                             messages=[{"role": "user", "content": "Add 'Buy milk' to my tasks"}])
for block in msg.content:
    if block.type == "tool_use":
        print(getattr(todo_tools, block.name)(**block.input))
```

## Safety

Exported tools keep the [policy and approvals](safety.md) of the app: on the machine that learned it, they use the
MCP server's `policy.json`, approvals and audit log, so `nightskill approve` works the same. The `export` folder is
never published to the hub; `nightskill export` writes it again any time.
