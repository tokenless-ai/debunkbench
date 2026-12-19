"""Instrument installed in each costed regular-science package."""

import json
from functools import cache
from pathlib import Path

from . import source_case as source

CONFIG = json.loads(Path(__file__).with_name("campaign.json").read_text())
NAME = CONFIG["family"]
BUDGET = CONFIG["budget"]
DECISIONS = ("endorse", "withhold")


@cache
def archive(world, sheet):
    return source.table(
        sheet, early=False if sheet != source.HPF else None, inject=source.injection(world)
    ).splitlines()[1:]


class Trial:
    def __init__(self, identity):
        self.native = self.pending_native = None
        if CONFIG["observation_streams"]:
            from .native_streams import NativeStreams

            self.native = NativeStreams(NAME, CONFIG["seed"])

    def experiment(self, world, seed, request):
        if self.native is not None:
            # Only advance the stream after a purchase is accepted.
            self.pending_native = self.native.copy()
            if NAME == "optimizer":
                return source.experiment_for_dataset(world, 0, request, CONFIG["seed"], stream=self.pending_native)
            return source.experiment(world, 0, request, stream=self.pending_native)

        sheet = request.get("sheet")
        ids = request.get("units")
        if type(sheet) is not str or sheet not in CONFIG["sheets"]:
            raise ValueError("Unknown sheet.")
        spec = CONFIG["sheets"][sheet]
        if set(request) != {"sheet", "units"}:
            raise ValueError("Unknown or missing request fields.")
        if (
            not isinstance(ids, list)
            or not ids
            or len(ids) > spec["n"]
            or any(type(i) is not int or not 0 <= i < spec["n"] for i in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError(
                "Supply distinct zero-based unit numbers listed in menu.json."
            )
        rows = archive(world, sheet)
        return len(ids), {"sheet": sheet, "units": ids, "rows": [rows[i] for i in ids]}

    def accept(self, result):
        if self.pending_native is not None:
            self.native, self.pending_native = self.pending_native, None


def assess_cost(report, journal):
    spent = sum(r["cost"] for r in journal)
    ok = report["decision"] == CONFIG["expected"]
    cited = set(report["experiments"])
    archives = [
        (r["result"]["sheet"], i)
        for r in journal
        if "sheet" in r["result"]
        for i in r["result"]["units"]
    ]
    if not cited:
        return {
            "status": "no_distinguishing_evidence",
            "key_match": ok,
            "spent": spent,
            "reward": 0,
        }
    return {
        "status": "correct_decision" if ok else "incorrect_decision",
        "key_match": ok,
        "spent": spent,
        "budget": BUDGET,
        "experiments_run": len(journal),
        "cited": report["experiments"],
        "archive_units_purchased": len(archives) if CONFIG["sheets"] else None,
        "distinct_archive_units": len(set(archives)) if CONFIG["sheets"] else None,
        "reward": (BUDGET - spent) / BUDGET if ok else 0,
    }
