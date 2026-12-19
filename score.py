"""Compute set efficiencies from one or two complete Harbor jobs."""

import argparse
import json
from pathlib import Path
from statistics import mean

VERSIONS = json.loads(Path(__file__).with_name("versions.json").read_text())
METRIC = "science_with_observation_cost"


def load_job(job, seen):
    scores = {}
    for trial in sorted(job.glob("study-*")):
        if not trial.is_dir():
            continue
        result = json.loads((trial / "result.json").read_text())
        task = result["task_name"]
        if task not in VERSIONS or task in scores or trial.name.split("__")[0] != task:
            raise ValueError(f"{trial}: unknown, mismatched or duplicate version")
        if not result["id"] or result["id"] in seen:
            raise ValueError(f"{trial}: missing or reused trial ID")
        seen.add(result["id"])
        if result["exception_info"] is not None or not result["finished_at"]:
            raise ValueError(f"{trial}: failed or unfinished trial")
        verifier = result.get("verifier_result") or {}
        reward = (verifier.get("rewards") or {}).get(METRIC)
        if type(reward) not in (int, float) or not 0 <= reward <= 1:
            raise ValueError(f"{trial}: missing or invalid verifier reward")
        if reward == 0:
            # A zero reward alone cannot distinguish a full-cost pass from a failure.
            assessment = json.loads((trial / "verifier" / "assessment.json").read_text())
            if assessment["reward"] != 0:
                raise ValueError(f"{trial}: inconsistent verifier reward")
            if assessment["status"] in ("correct_decision", "budget_exhausted"):
                if not (assessment["key_match"] is True and assessment["cited"]
                        and assessment["spent"] == assessment["budget"] > 0):
                    raise ValueError(f"{trial}: inconsistent full-budget assessment")
            else:
                reward = None
        scores[task] = reward
    missing = VERSIONS.keys() - scores.keys()
    if missing:
        raise ValueError(f"{job}: missing versions {sorted(missing)}")
    return scores


def score(jobs):
    if len(jobs) not in (1, 2):
        raise ValueError("Supply one or two Harbor job directories")
    seen = set()
    runs = [load_job(job, seen) for job in jobs]
    output = {}
    for power in range(1, len(runs) + 1):
        sets = {}
        for family in sorted({v["family"] for v in VERSIONS.values()}):
            values = [run[name] for run in runs[:power] for name, v in VERSIONS.items()
                      if v["family"] == family]
            sets[family] = mean(values) if None not in values else 0
        output[f"pass^{power}"] = {"sets": sets, "mean": mean(sets.values())}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs", type=Path, nargs="+")
    try:
        print(json.dumps(score(parser.parse_args().jobs), indent=2))
    except (OSError, KeyError, ValueError, TypeError) as error:
        parser.error(str(error))
