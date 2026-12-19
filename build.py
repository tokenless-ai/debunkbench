"""Materialize the three sets as standalone Harbor tasks."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from barnard import catalogs


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def build(task, version):
    family = version["family"]
    src = Path(family)
    shutil.copytree("common", task)
    shutil.copy(src / "instruction.md", task)
    shutil.copy(task / "tests/bench.py", task / "environment/apparatus")
    workspace = task / "environment/workspace"
    shutil.copytree(src / "environment/workspace", workspace)
    if family == "barnard":
        write(workspace / "calendar.json", catalogs.opening(workspace))

    campaign = json.loads((src / "instrument/campaign.json").read_text())
    campaign["expected"] = version["expected"]
    config = dict(scoring="costed-regular-v3", family=family, world=version["world"],
                  seed=campaign["seed"], budget=campaign["budget"])
    for target in (task / "tests", task / "environment/apparatus"):
        write(target / "config.json", config)
        module = target / "families" / family
        shutil.copytree(src / "instrument", module, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy("case.py", module)
        write(module / "campaign.json", campaign)
        if family == "barnard":
            shutil.copytree(catalogs.source.DATA, module / "data")


def main():
    versions = json.loads(Path("versions.json").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=sorted({v["family"] for v in versions.values()}))
    parser.add_argument("--out", type=Path, default=Path("tasks"))
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"{args.out} exists. Choose a new output directory with --out.")
    if args.family in (None, "barnard"):
        catalogs.prepare()
    with TemporaryDirectory(dir=args.out.parent) as tmp:
        root = Path(tmp) / "tasks"
        for name, version in versions.items():
            if args.family in (None, version["family"]):
                build(root / name, version)
        root.rename(args.out)


if __name__ == "__main__":
    main()
