"""Forward the former project's helper path to Accrelith."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    helper = Path(__file__).resolve().parents[2] / "accrelith/scripts/accrelith.py"
    runpy.run_path(str(helper), run_name="__main__")
