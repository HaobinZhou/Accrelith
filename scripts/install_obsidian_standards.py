"""Install the desktop editor in the explicitly bound Council Obsidian vault."""

import argparse
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def install(vault):
    vault = vault.expanduser().resolve(strict=True)
    config = ROOT / "Standards/vault.local.json"
    if (not config.exists()
            or Path(json.loads(config.read_text(encoding="utf-8"))["vault"]).resolve() != vault):
        raise SystemExit("Expected the existing bound Council vault")
    obsidian = vault / ".obsidian"
    if not obsidian.is_dir():
        raise SystemExit("Vault has no Obsidian settings folder")
    dest = obsidian / "plugins" / "council-standards"
    if any(p.is_symlink() for p in [obsidian, dest.parent, dest]):
        raise SystemExit("Expected regular vault directories")
    dest.mkdir(parents=True, exist_ok=True)
    assets = ROOT / "obsidian" / "council-standards"
    # Obsidian Sync distributes these plugin files to other desktops.
    for name in ("main.js", "styles.css", "manifest.json"):
        target = dest / name
        if target.is_symlink():
            raise SystemExit("Refusing to replace a linked plugin file")
        incoming = (assets / name).read_bytes()
        if target.exists() and target.read_bytes() == incoming:
            continue
        descriptor, tmp = tempfile.mkstemp(dir=dest)
        try:
            with os.fdopen(descriptor, "wb") as out:
                out.write(incoming)
            os.replace(tmp, target)
        finally:
            Path(tmp).unlink(missing_ok=True)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    print(install(parser.parse_args().vault))
