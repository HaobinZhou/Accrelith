#!/usr/bin/env python3
"""Use the Accrelith project helper from a source checkout or an installed package."""

import importlib.util
import os
import sys
from pathlib import Path

# A standalone skill uses the installed package. Python otherwise finds this
# same-named entry script first and tries to import it as the package.
if sys.path and Path(sys.path[0]).resolve() == Path(__file__).resolve().parent:
    sys.path.pop(0)

source = Path(__file__).resolve().parents[3] / "council"
needs_vault_parser = (
    sys.argv[1:2] in (["standards"], ["protocol"], ["discussion"], ["results"], ["migrate-v1"])
    and importlib.util.find_spec("yaml") is None
)
if (sys.version_info < (3, 10) or needs_vault_parser) and __name__ == "__main__":
    runtime = source / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if runtime.is_file() and Path(sys.executable).absolute() != runtime.absolute():
        os.execv(str(runtime), [str(runtime), str(Path(__file__).resolve()), *sys.argv[1:]])
    raise SystemExit("Use the installed Accrelith interpreter with its project dependencies.")
if (source / "accrelith" / "governance.py").is_file():
    sys.path.insert(0, str(source))

try:
    from accrelith.helper_router import main
except ImportError as exc:
    raise SystemExit(
        "Install the matching Accrelith package before using the v5 helper: " + str(exc)
    ) from exc

if __name__ == "__main__":
    raise SystemExit(main(entry_path=Path(__file__)))
