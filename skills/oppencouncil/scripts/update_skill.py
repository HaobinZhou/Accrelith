"""Run the Accrelith updater from a pre-rename installation."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    updater = Path(__file__).resolve().parents[2] / "accrelith/scripts/update_skill.py"
    runpy.run_path(str(updater), run_name="__main__")
