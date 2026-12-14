"""What tools cost: every tool definition is sent to the model on every call. Count it.

Run from the repo root:  uv run mcp-modern-agents/06_tool_cost.py
Counting uses tiktoken locally and does not require an API key or model call.
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from lumora import HERE, MODEL
import tiktoken

model = MODEL.split(":")[-1]  # "anthropic:claude-sonnet-5-5" → "claude-sonnet-5-5"


def tokens(tools: list[dict]) -> int:
    """Estimate how many input tokens OpenAI tool definitions add to a request."""
    try:
        encoding = tiktoken.encoding_for_model(model)
    except KeyError:
        encoding = tiktoken.get_encoding("o200k_base")

    tool_text = json.dumps(
        {"tools": tools},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return len(encoding.encode(tool_text))


async def our_tools() -> list[dict]:
    server = StdioServerParameters(command=sys.executable, args=[str(HERE / "04_handbook_server.py")])
    async with Client(server) as mcp:
        return [{"name": t.name, "description": t.description, "parameters": t.input_schema}
                for t in (await mcp.list_tools()).tools]


github = json.loads((HERE / "github_tools.json").read_text())["tools"]
as_openai = lambda ts: [
    {
        "type": "function",
        "function": {
            "name": t["name"],
            "description": t["description"],
            "parameters": t["input_schema"],
        },
    }
    for t in ts
]
rows = {
    "Our handbook server": [
        {"type": "function", "function": tool}
        for tool in asyncio.run(our_tools())
    ],
    "GitHub MCP server, everything": as_openai(github),
    "GitHub, 3 tools allowed (fix 1)": as_openai(
        [t for t in github if t["name"] in ("search_issues", "issue_read", "list_issues")]
    ),
}

print(f"{'':34}{'tools':>6}{'tokens':>9}   (sent on EVERY call)")
for label, tools in rows.items():
    print(f"{label:34}{len(tools):>6}{tokens(tools):>9,}")
print(f"\nGitHub tools that can change things: {sum(not t['read_only'] for t in github)} of {len(github)}")