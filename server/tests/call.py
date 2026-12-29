"""Call tools of the vlogkit MCP server over stdio, exactly as an MCP client would.

usage: uv run --project server python server/tests/call.py list
       uv run --project server python server/tests/call.py <tool> '<json arguments>' [<tool> '<json>' ...]
"""
import sys, json, asyncio, os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


async def main():
    params = StdioServerParameters(command="uv", args=["run", "-q", "--project", SERVER, "vlogkit-mcp"], env=dict(os.environ))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            a = sys.argv[1:]
            if a == ["list"]:
                tools = (await s.list_tools()).tools
                for t in tools:
                    print(f"{t.name:<22} {(t.description or '').strip().splitlines()[0]}")
                print(len(tools), "tools"); return
            for name, arg in zip(a[0::2], a[1::2]):
                res = await s.call_tool(name, json.loads(arg))
                err = getattr(res, "isError", None) or getattr(res, "is_error", False)      # mcp 1.x / 2.x
                print(f"--- {name}{' [ERROR]' if err else ''}")
                for c in res.content:
                    print(getattr(c, "text", c))


asyncio.run(main())
