"""Run the Coating analyst against a local instrument and replay the report."""

import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import socketserver
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread


def example(task, output):
    apparatus = task / "environment/apparatus"
    config = json.loads((apparatus / "config.json").read_text())
    if config["family"] != "coating":
        raise ValueError("Select a Coating task")
    spec = importlib.util.spec_from_file_location("bench", apparatus / "bench.py")
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    output.mkdir()
    shutil.copy(task / "tests/config.json", output)
    with TemporaryDirectory() as tmp, (output / "experiments.jsonl").open("w") as journal:
        work = Path(tmp)
        shutil.copy(task / "environment/workspace/lab.py", work)
        shutil.copy("coating/analyst.py", work)
        with socketserver.UnixStreamServer(str(work / "lab.sock"), bench.Handler) as server:
            server.lab = bench.Laboratory(bench.family("coating"), config["world"],
                                          config["seed"], journal, config["budget"])
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                subprocess.run([sys.executable, "analyst.py"], cwd=work, check=True)
            finally:
                server.shutdown()
                thread.join()
        shutil.copy(work / "report.json", output)
    report = output / "report.json"
    assessment = subprocess.check_output([
        sys.executable, "-B", task / "tests/bench.py", "grade", output, report,
    ])
    (output / "assessment.json").write_bytes(assessment)
    print(report.read_text(), assessment.decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    example(args.task, args.output)
