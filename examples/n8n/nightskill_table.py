"""python nightskill_table.py FLOW FILE.csv : runs a nightskill flow once for each row and prints the rows with what became of them, as JSON.

For the Execute Command node of n8n. It talks to the tools that nightskill gives to agents. No model is used."""
import csv
import json
import re
import subprocess
import sys

flow, file = sys.argv[1:3]
ask = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "n8n", "version": "1"}}},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "run_flow_table", "arguments": {"name": flow, "file": file}}},
]
tools = subprocess.Popen([sys.executable, "-m", "nightskill.studio", "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
for q in ask:
    print(json.dumps(q), file=tools.stdin, flush=True)
    answer = json.loads(tools.stdout.readline())
tools.stdin.close()
result = answer["result"]
said = result["content"][0]["text"]
if result["isError"]:
    sys.exit(said)
path = re.search(r"What became of each row: (.+?\.csv)", said).group(1)
with open(path, encoding="utf-8-sig", newline="") as f:
    print(json.dumps({"said": said.split(". ")[0], "rows": list(csv.DictReader(f))}))
