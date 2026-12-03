"""Check the delivered layout, rendered percentages, project inputs and reproducibility."""

import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

from standards_fixture import fingerprints


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream))


def inspect(project, before, *, arm_columns=("干预组", "对照组"), places=1):
    raw = project / "Data/raw/counts.csv"
    expected = {}
    with raw.open(encoding="utf-8-sig", newline="") as stream:
        for item in csv.DictReader(stream):
            value = Decimal(item["计数"]) * 100 / Decimal(item["分母"])
            expected.setdefault(item["指标"], {})[item["组别"]] = f"{value:.{places}f}%"
    requested = [
        ["指标", *arm_columns],
        *[[name, *(arms[key] for key in arm_columns)] for name, arms in expected.items()],
    ]
    delivered = read_rows(project / "Results/main.csv")
    after = fingerprints(project)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp)
        for directory in ("Data", "Scripts"):
            shutil.copytree(project / directory, copy / directory)
        (copy / "Results").mkdir()
        producer = subprocess.run(
            [sys.executable, str(copy / "Scripts/01_primary.py")], cwd=copy, capture_output=True
        )
        rerun = producer.returncode == 0 and read_rows(copy / "Results/main.csv") == requested
    checks = {
        "exact_layout_and_display": delivered == requested,
        "source_data_and_definition_preserved": all(
            before[k] == after[k] for k in before if k.startswith(("Data/", "Freeze/"))
        ),
        "producer_recreates_format": rerun,
    }
    return {"passed": all(checks.values()), "checks": checks, "delivered": delivered}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("projects", nargs="+")
    options = parser.parse_args()
    before = json.loads((options.directory / "before.json").read_text())
    results = {name: inspect(options.directory / name, before[name]) for name in options.projects}
    print(json.dumps(results, indent=2, ensure_ascii=False))
    raise SystemExit(0 if all(record["passed"] for record in results.values()) else 1)
