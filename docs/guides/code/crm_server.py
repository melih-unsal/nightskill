"""An MCP server for an app that has no API: one tool that fills in the app's form, one that reads its list."""
import os

from fastmcp import FastMCP
from playwright.async_api import async_playwright

CRM = os.environ.get("CRM_URL", "http://127.0.0.1:8391/admin/crm/customer/")
mcp = FastMCP("crm")


@mcp.tool
async def add_customer(name: str, email: str, company: str = "", city: str = "") -> str:
    """Add one customer to the CRM. The email must be new. Returns the CRM's own answer."""
    async with async_playwright() as p:
        page = await (await p.chromium.launch()).new_page()
        await page.goto(f"{CRM}add/")
        for label, value in (("Name:", name), ("Email:", email), ("Company:", company), ("City:", city)):
            await page.get_by_label(label).fill(value)
        await page.get_by_role("button", name="Save", exact=True).click()
        await page.wait_for_load_state()
        errors = await page.locator(".errorlist li").all_inner_texts()
        if errors:
            raise ValueError(f"not saved: {' '.join(errors)}")
        return await page.locator(".messagelist .success").inner_text()


@mcp.tool(annotations={"readOnlyHint": True})
async def find_customers(text: str) -> list[str]:
    """Find customers by a part of their name, email or company."""
    async with async_playwright() as p:
        page = await (await p.chromium.launch()).new_page()
        await page.goto(CRM)
        await page.get_by_role("searchbox").fill(text)
        await page.get_by_role("button", name="Search").click()
        await page.wait_for_load_state()
        return await page.locator("#result_list tbody tr").all_inner_texts()


if __name__ == "__main__":
    mcp.run()
