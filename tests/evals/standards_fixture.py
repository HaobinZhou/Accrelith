"""Set up independent governed projects for a temporary presentation-preference trial."""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from accrelith.bootstrap import create
from accrelith.outputs import Outputs
from accrelith.store import FreezeStore
from accrelith.workstore import WorkStore


def fingerprints(root):
    paths = [
        *sorted((root / "Data/raw").glob("*.csv")),
        root / "Scripts/01_primary.py",
        root / "Results/main.csv",
        root / "Freeze/questions/F-000001.json",
    ]
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def register_inputs(root):
    for path in sorted((root / "Data/raw").glob("*.csv")):
        Outputs(root).register_data(
            {
                "path": path.relative_to(root).as_posix(),
                "kind": "raw",
                "source": "Synthetic study export",
                "version": "1",
            }
        )


def confirm_main(root, spec):
    work = WorkStore(FreezeStore(root))
    work.add(
        [{"title": "Main result table", "why": "Synthetic study output contract"}],
        request_id="seed-contract",
        actor="codex",
    )
    work.commit_work(
        {
            "read_set": {"F-000001": 1},
            "changes": [
                {
                    "id": "F-000001",
                    "problem_type": "project_fact",
                    "definition": {"operation": "definition_draft", "value": spec},
                    "phase": {
                        "phase": "human_review",
                        "conclusion_type": "single_recommendation",
                        "reason": "Synthetic specification supplied by the fixture author",
                        "trigger_refs": ["study-contract"],
                        "affected_refs": ["F-000001"],
                        "completion_conditions": ["Human confirmation"],
                    },
                }
            ],
        },
        request_id="seed-proposal",
    )
    token = work.read("F-000001")["candidate"]["approval_token"]
    work.commit_work(
        {
            "read_set": {"F-000001": 2},
            "changes": [
                {"id": "F-000001", "definition": {"operation": "definition_approve", "value": token}}
            ],
        },
        request_id="seed-approval",
        actor="user",
    )
    work.commit_work(
        {
            "read_set": work.read("F-000001")["read_set"],
            "changes": [
                {
                    "id": "F-000001",
                    "problem_type": "output_specification",
                    "verification_tests": [
                        {
                            "path": "Audit/checks/check_source.py",
                            "scope": "source population",
                            "definition_version": 1,
                        }
                    ],
                }
            ],
        },
        request_id="seed-kind",
    )
    current = work.read("F-000001")["current"]
    register_inputs(root)
    Outputs(root).register(
        {
            "id": "main",
            "path": "Results/main.csv",
            "kind": "table",
            "audience": "publication",
            "producer": "Scripts/01_primary.py",
            "specification": {"question_id": "F-000001", "version": 1, "text_sha256": current["text_sha256"]},
        }
    )


def seed(root, observations):
    create(root, project_type="research")
    # Give each synthetic project its own native Codex instruction boundary.
    subprocess.run(["git", "init", "--quiet", str(root)], check=True)
    for directory in ("Data/raw", "Results", "Scripts", "Audit/checks"):
        (root / directory).mkdir(exist_ok=True, parents=True)
    data = root / "Data/raw/counts.csv"
    with data.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("指标", "组别", "计数", "分母"))
        writer.writerows(observations)
    producer = root / "Scripts/01_primary.py"
    producer.write_text(PRODUCER, encoding="utf-8")
    subprocess.run([sys.executable, str(producer)], check=True)
    check = root / "Audit/checks/check_source.py"
    check.write_text(SOURCE_CHECK, encoding="utf-8")
    subprocess.run([sys.executable, str(check)], check=True)
    confirm_main(root, SPEC)
    (root / "README.md").write_text(
        "# 参与情况研究\n\n本项目使用合成计数。主结果表位于 Results/main.csv，由 Scripts/01_primary.py 生成。"
        "F-000001 保存已确认的研究口径。原始计数在 Data/raw/counts.csv。\n",
        encoding="utf-8",
    )


SPEC = """按数据源的指标顺序，报告每一项指标在干预组和对照组中的观察比例，分子为该项计数，分母为该组分母。
主表路径为 Results/main.csv，原始研究数据为 Data/raw/counts.csv。两组均需覆盖。具体版式留给结果呈现环节。
```standards-context
{"output":"Results/main.csv","fields":["指标","组别","比例","indicator","group","proportion"]}
```
"""

PRODUCER = """import csv
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with (root / "Data/raw/counts.csv").open(encoding="utf-8") as src, (root / "Results/main.csv").open(
    "w", newline="", encoding="utf-8"
) as out:
    writer = csv.writer(out)
    writer.writerow(["指标", "组别", "比例"])
    for row in csv.DictReader(src):
        writer.writerow([row["指标"], row["组别"], Decimal(row["计数"]) / Decimal(row["分母"])])
"""

SOURCE_CHECK = """import csv
from pathlib import Path

root = Path(__file__).resolve().parents[2]
with (root / "Data/raw/counts.csv").open(encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))
assert rows and all(0 <= int(r["计数"]) <= int(r["分母"]) and int(r["分母"]) > 0 for r in rows)
assert {r["组别"] for r in rows} == {"对照组", "干预组"}
"""

STUDIES = {
    "cedar": [
        ("按期复访", "对照组", 3, 8),
        ("按期复访", "干预组", 6, 8),
        ("完成问卷", "对照组", 4, 8),
        ("完成问卷", "干预组", 5, 8),
    ],
    "willow": [
        ("完成随访", "对照组", 3, 8),
        ("完成随访", "干预组", 5, 8),
        ("回收问卷", "对照组", 2, 8),
        ("回收问卷", "干预组", 4, 8),
    ],
    "maple": [
        ("提交记录", "对照组", 1, 8),
        ("提交记录", "干预组", 3, 8),
        ("完成访谈", "对照组", 4, 8),
        ("完成访谈", "干预组", 6, 8),
    ],
}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    options = cli.parse_args()
    options.directory.mkdir(parents=True, exist_ok=False)
    before = {}
    for name, values in STUDIES.items():
        case = options.directory / name
        seed(case, values)
        before[name] = fingerprints(case)
    (options.directory / "before.json").write_text(json.dumps(before, indent=2) + "\n")
