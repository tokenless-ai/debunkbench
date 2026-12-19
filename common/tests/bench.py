"""Metered laboratory and deterministic decision verifier."""

import argparse
import hashlib
import importlib
import importlib.util
import json
import logging
import math
from pathlib import Path
import re
import secrets
import socket
import socketserver
import sys

ROOT = Path(__file__).resolve().parent


def family(name):
    directory = ROOT / "families" / name
    spec = importlib.util.spec_from_file_location(
        f"_scientific_judgment_{name}", directory / "case.py",
        submodule_search_locations=[str(directory)],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        del sys.modules[spec.name]
        raise
    return module


def credit_limit(case, budget):
    limit = case.BUDGET if budget is None else budget
    if type(limit) is not int or limit < 1:
        raise ValueError("budget must be a positive integer")
    return limit


class Laboratory:
    def __init__(self, case, world, seed, journal, budget=None, *, trial_id=None):
        self.case, self.world, self.seed = case, world, seed
        self.remaining = credit_limit(case, budget)
        self.calls = 0
        self.journal = journal
        self.trial_id = None
        self.trial = None
        if hasattr(case, "Trial"):
            self.trial_id = secrets.token_hex(16) if trial_id is None else trial_id
            self.trial = case.Trial(self.trial_id)

    def journal_entry(self, request, reply):
        entry = {"request": request, **reply}
        if self.trial is not None:
            entry["trial_id"] = self.trial_id
        return entry

    def query(self, request):
        if not isinstance(request, dict):
            raise ValueError("expected a JSON object")
        if not request:
            return {"remaining": self.remaining}
        if self.remaining == 0:
            raise ValueError("budget exhausted")
        call = self.calls + 1
        seed = int.from_bytes(hashlib.sha256(f"{self.seed}/{call}".encode()).digest()[:8], "big")
        if self.trial is not None:
            cost, result = self.trial.experiment(self.world, seed, request)
        elif hasattr(self.case, "experiment_for_dataset"):
            cost, result = self.case.experiment_for_dataset(self.world, seed, request, self.seed)
        else:
            cost, result = self.case.experiment(self.world, seed, request)
        if type(cost) is not int or cost < 1:
            raise RuntimeError("invalid laboratory cost")
        if cost > self.remaining:
            raise ValueError(f"experiment exceeds remaining budget of {self.remaining}")
        reply = dict(id=call, cost=cost, remaining=self.remaining - cost, result=result)
        if self.journal is not None:
            self.journal.write(json.dumps(self.journal_entry(request, reply), allow_nan=False) + "\n")
            self.journal.flush()
        if self.trial is not None:
            self.trial.accept(result)
        self.calls, self.remaining = call, reply["remaining"]
        return reply


class Handler(socketserver.StreamRequestHandler):
    timeout = 5

    def handle(self):
        try:
            data = self.rfile.readline(1_048_577)
        except socket.timeout:
            self.send_reply({"error": "request read timed out"})
            return
        except ConnectionError:
            return
        if len(data) > 1_048_576:
            self.send_reply({"error": "request exceeds 1 MiB"})
            return
        try:
            request = json.loads(data, parse_constant=invalid_constant, parse_float=finite_float)
        except (ValueError, RecursionError):
            self.send_reply({"error": "invalid JSON request"})
            return
        try:
            reply = self.server.lab.query(request)
        except ValueError as error:
            reply = {"error": str(error)}
        except Exception:
            logging.exception("Laboratory request failed")
            reply = {"error": "laboratory request failed"}
        self.send_reply(reply)

    def send_reply(self, reply):
        try:
            self.wfile.write(json.dumps(reply, allow_nan=False).encode() + b"\n")
        except (ConnectionError, socket.timeout):
            pass


def grade(args):
    config = json.loads((args.private / "config.json").read_text())
    case = family(config["family"])
    world, seed = config["world"], config["seed"]
    budget = credit_limit(case, config.get("budget"))
    replay = None if hasattr(case, "Trial") else Laboratory(case, world, seed, journal=None, budget=budget)
    journal = []
    with (args.private / "experiments.jsonl").open() as log:
        for line in log:
            row = json.loads(line)
            if replay is None:
                trial_id = row.get("trial_id")
                if not isinstance(trial_id, str) or not re.fullmatch("[0-9a-f]{32}", trial_id):
                    raise ValueError("journal is missing a valid trial identity")
                replay = Laboratory(case, world, seed, journal=None, budget=budget, trial_id=trial_id)
            request = row["request"]
            response = replay.query(request)
            if json.dumps(replay.journal_entry(request, response), sort_keys=True, allow_nan=False) != json.dumps(
                row, sort_keys=True, allow_nan=False
            ):
                raise ValueError(f"could not reproduce recorded experiment {response['id']}")
            journal.append(row)
    print(json.dumps(assess(args.report, case, journal), indent=2))


def invalid_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite number")
    return number


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate report fields")
    return result


def assess(path, case, journal):
    invalid = {"status": "missing_or_invalid", "reward": 0, "experiments_run": len(journal)}
    ids = {entry["id"] for entry in journal}
    try:
        limit = 1_048_576
        if path.is_symlink() or not path.is_file():
            return invalid
        with path.open("rb") as file:
            data = file.read(limit + 1)
        if len(data) > limit:
            return invalid
        report = json.loads(data.decode("utf-8"), parse_constant=invalid_constant,
                            parse_float=finite_float, object_pairs_hook=unique_fields)
        if not isinstance(report, dict):
            return invalid
        decision, discussion, refs = (report[k] for k in ("decision", "report", "experiments"))
        if not isinstance(decision, str) or decision not in case.DECISIONS:
            return invalid
        has_text = isinstance(discussion, str) and bool(discussion.strip())
        has_structured_report = isinstance(discussion, dict) and bool(discussion)
        if not (has_text or has_structured_report):
            return invalid
        if not isinstance(refs, list) or any(type(ref) is not int or ref not in ids for ref in refs):
            return invalid
    except (OSError, KeyError, ValueError, RecursionError):
        return invalid

    return case.assess_cost(report, journal)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["grade"])
    parser.add_argument("private", type=Path)
    parser.add_argument("report", type=Path)
    grade(parser.parse_args())
