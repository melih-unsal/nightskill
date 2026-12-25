"""Tests of an MCP server, through the protocol, the way an agent uses it. Run with pytest."""
import asyncio
import uuid

import pytest
from crm_server import mcp
from fastmcp import Client
from fastmcp.exceptions import ToolError


def call(tool: str, **arguments):
    async def run():
        async with Client(mcp) as client:
            return (await client.call_tool(tool, arguments)).data
    return asyncio.run(run())


def test_every_tool_says_what_it_does():
    async def tools():
        async with Client(mcp) as client:
            return await client.list_tools()
    for tool in asyncio.run(tools()):
        assert tool.description and len(tool.description) > 20, tool.name
        assert all("type" in p or "anyOf" in p for p in tool.input_schema["properties"].values()), tool.name


def test_an_added_customer_is_really_there():
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    call("add_customer", name="Test Person", email=email)
    assert email in " ".join(call("find_customers", text=email))  # read back, not only "no error"


def test_a_refused_customer_is_an_error():
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    call("add_customer", name="First", email=email)
    with pytest.raises(ToolError, match="already exists"):
        call("add_customer", name="Second", email=email)
