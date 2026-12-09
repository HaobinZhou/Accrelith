from oppenproject.capabilities import inspect
from oppenproject.config import Settings


def test_vault_mcp_is_independent_of_project_governance_migrations(tmp_path):
    info = inspect(Settings(), tmp_path)
    assert info["source"] == "obsidian_vault" and not info["required"]
