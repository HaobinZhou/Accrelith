"""A vault-only MCP connection is independent of project governance migrations."""


def inspect(settings, project):
    return {"required": False, "source": "obsidian_vault", "transport": settings.transport,
            "governance_versions": []}
