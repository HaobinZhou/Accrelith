import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from oppenproject.config import ROOT


async def test_stdio_reads_only_the_bound_vault(tmp_path):
    vault = tmp_path / "Council"
    (vault / ".obsidian").mkdir(parents=True)
    (vault / "Demo.md").write_text("可见笔记", encoding="utf-8")
    binding = tmp_path / "vault.local.json"
    binding.write_text(json.dumps({"vault": str(vault)}))
    config = tmp_path / "config.local.json"
    config.write_text(
        json.dumps(
            {
                "transport": "stdio",
                "vault_binding": str(binding),
                "freeze_mode": "write",
                "discussion_mode": "write",
                "state_dir": str(tmp_path / "state"),
            }
        )
    )
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "run.py"), "--config", str(config), "serve"],
        env={k: v for k, v in os.environ.items() if not k.startswith("OPPEN_")},
    )
    async with (
        asyncio.timeout(30),
        stdio_client(server) as (read, write),
        ClientSession(read, write) as client,
    ):
        await client.initialize()
        names = {t.name for t in (await client.list_tools()).tools}
        assert names == {"list_files", "read_file", "search", "fetch"}
        (hit,) = (await client.call_tool("search", {"query": "笔记"})).structuredContent["results"]
        assert (await client.call_tool("fetch", {"id": hit["id"]})).structuredContent["text"] == "可见笔记"
        for name in ("create_discussion", "council_comment", "list_projects", "get_skill_guide"):
            assert (await client.call_tool(name, {})).isError
        binding.unlink()
        assert (await client.call_tool("list_files", {})).isError
    assert not (tmp_path / "state").exists()
