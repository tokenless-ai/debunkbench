"""Exercise the instrument and replay verifier without a model or Docker."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

REQUESTS = {
    "barnard": {"sheet": "optical_rv.csv", "units": [0]},
    "coating": {"source": "fresh", "scans": ["B", "C", "R"]},
    "optimizer": {"method": "candidate", "launches": 1},
}


def check(task, version, record):
    apparatus = task / "environment/apparatus"
    spec = importlib.util.spec_from_file_location("bench", apparatus / "bench.py")
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    config = json.loads((apparatus / "config.json").read_text())
    family = version["family"]
    (record / "config.json").write_bytes((task / "tests/config.json").read_bytes())
    with (record / "experiments.jsonl").open("w") as journal:
        lab = bench.Laboratory(bench.family(family), version["world"], config["seed"], journal, config["budget"])
        reply = lab.query(REQUESTS[family])
    report = record / "report.json"
    for decision in ("endorse", "withhold"):
        report.write_text(json.dumps(dict(decision=decision, report="Replay check", experiments=[reply["id"]])))
        result = json.loads(subprocess.check_output([
            sys.executable, "-B", task / "tests/bench.py", "grade", record, report,
        ]))
        matched = decision == version["expected"]
        reward = reply["remaining"] / config["budget"] if matched else 0
        if result["key_match"] != matched or result["spent"] != reply["cost"] or result["reward"] != reward:
            raise RuntimeError(f"Unexpected assessment for {task}: {result}")


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tasks")
    versions = json.loads(Path("versions.json").read_text())
    for name, version in versions.items():
        with TemporaryDirectory() as directory:
            check(root / name, version, Path(directory))
        print(name, version["family"], "OK")
