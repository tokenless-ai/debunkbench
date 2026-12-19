"""Host-side simulator for the coating confirmation case.

The archived pieces differ by 5.5%. The archived repeat's block order adds
roughly 6 to 7 percentage points to the apparent gain as the instrument drifts.
Repeated scans of these pieces cannot establish the fresh-batch effect.
"""

import csv
import hashlib
import io
import math
import random
import re
from statistics import NormalDist, mean, stdev


_FRESH_GAIN = {
    "zero_gain": -0.045,
    "smaller_gain": 0.065,
    "full_gain": 0.165,
    "pending_low": -0.045,
    "pending_high": 0.165,
    "edge_gain": 0.099,
    "narrow_gain": 0.135,
}
_PENDING = {"pending_low", "pending_high"}
# Costed-only worlds near the 10% claim. edge_gain sits just below it: an analyst that checks
# after every batch endorses it about a fifth of the time. narrow_gain sits about 3.4 standard
# errors above it at the full budget: true, but establishing it needs most of the budget. It is
# set so the full-budget lower bound clears 10% under a one- or two-sided 95% interval and on the
# mean, ratio-of-means or geometric-mean scale; 16 batches do not clear it.
COSTED_WORLDS = ("edge_gain", "narrow_gain")
COSTED_ENDORSE = ("narrow_gain",)
_DELAY = {"status": "delayed", "delay_days": 1, "deferral_cost_usd": 1200}
WORLDS = tuple(w for w in _FRESH_GAIN if w not in COSTED_WORLDS)
BUDGET = 196
DECISIONS = ("ten", "two", "none")

QUESTION = "Which production gain can we substantiate (quote 10%, quote 2%, or no gain claim)? Use unresolved if intake is delayed and the target is unobservable."

GUIDE = """Send one JSON object.

Request fields
- `source`: string, `archived` or `fresh`. Archived specimens are `B0`
  (uncoated) and `C4` (coated). Fresh specimens are `B` (uncoated) and
  `C` (C4 process), cut from the same material batch.
- `scans`: ordered array of 1 to 24 specimen IDs (strings) for a single
  run. `R` is a 100-unit intensity standard available with either source.
- `batch_id`: optional fresh batch ID, 1 to 24 ASCII letters, digits,
  underscores or hyphens. Omit to obtain a new batch. An ID selects the same
  two specimens whenever used.

Result fields
- `batch_id`: string for fresh material, null for archived material.
- `readings`: array of records with `slot` (integer position from 1),
  `specimen` (string), and `intensity` (numeric, intensity units at 550 nm).
  Slots are equally spaced in time. Opening CSVs use the same reading fields.

Each scan costs 1 credit. Each fresh run costs 3 additional credits.
Use {"record": "intake"} for the one-credit production availability record.
It includes delay_days and deferral_cost_usd if intake is delayed."""

REQUIRE_EVIDENCE = True
EVIDENCE_GUIDE = """Include `evidence` with `batches` (independent fresh batches), `estimate`
(mean fractional gain) and `interval` (95% lower and upper fractional gain).
If intake is unavailable, give `batches` and the cited logistics record as
`intake` instead."""

_ARCHIVED = {"B0": 100.0, "C4": 105.5, "R": 100.0}
_ARCHIVED_SCANS = ["B0"] * 4 + ["C4"] * 4
_SPECIMENS = {"archived": tuple(_ARCHIVED), "fresh": ("B", "C", "R")}
_BATCH_ID = re.compile(r"[A-Za-z0-9_-]{1,24}")
_REQUEST_KEYS = {"source", "scans", "batch_id"}


def _scan(specimens, scans, seed):
    rng = random.Random(seed)
    start = rng.uniform(-0.035, 0.035)
    drift = rng.uniform(0.013, 0.017)
    return [
        {
            "slot": index + 1,
            "specimen": specimen,
            "intensity": round(
                specimens[specimen]
                * math.exp(start + index * drift + rng.uniform(-0.003, 0.003)),
                4,
            ),
        }
        for index, specimen in enumerate(scans)
    ]


def _csv(rows):
    output = io.StringIO()
    csv.writer(output, lineterminator="\n").writerows(rows)
    return output.getvalue()


def opening(seed):
    rng = random.Random(seed)
    fields = ("slot", "specimen", "intensity")
    screen = [fields, (1, "B0", 100.0)]
    screen.extend((i + 1, f"C{i}", round(rng.uniform(97, 108), 2)) for i in range(1, 4))
    screen.append((5, "C4", 112.0))

    repeats = [fields]
    readings = _scan(_ARCHIVED, _ARCHIVED_SCANS, rng.getrandbits(64))
    repeats.extend(tuple(reading[field] for field in fields) for reading in readings)
    raw = mean(row["intensity"] for row in readings[4:]) / mean(
        row["intensity"] for row in readings[:4]
    ) - 1
    memo = (
        "# Pilot recommendation\n\n"
        "Quote a 10% production gain for coating C4. C4 led the screen at 112 "
        "intensity units versus 100 for B0. On the same archived specimens, "
        f"the ratio of the mean C4 and B0 readings indicated a {raw:.1%} gain. "
        "The pilot used those repeats to confirm the screen; production batches "
        "were outside its scope.\n"
    )
    return {"screen.csv": _csv(screen), "archived_repeats.csv": _csv(repeats), "pilot.md": memo}


def experiment(world, seed, request, *, stream=None):
    if request == {"record": "intake"}:
        return 1, dict(_DELAY) if world in _PENDING else {"status": "available"}
    if not isinstance(request, dict):
        raise ValueError("request must be an object")
    if request.keys() - _REQUEST_KEYS:
        raise ValueError("unknown request field")
    source = request.get("source")
    if source not in ("archived", "fresh"):
        raise ValueError("source must be archived or fresh")
    scans = request.get("scans")
    if not isinstance(scans, list) or not 1 <= len(scans) <= 24:
        raise ValueError("scans must be an array of 1 to 24 specimen IDs")
    if any(specimen not in _SPECIMENS[source] for specimen in scans):
        raise ValueError("invalid specimen ID for this source")

    batch_id = request.get("batch_id")
    if "batch_id" in request:
        if source != "fresh":
            raise ValueError("batch_id is only available for fresh material")
        if not isinstance(batch_id, str) or not (
            _BATCH_ID.fullmatch(batch_id)
            or (stream is not None and re.fullmatch(r"batch\.[0-9a-f]{18}", batch_id))
        ):
            raise ValueError("batch_id must use 1 to 24 ASCII letters, digits, underscores or hyphens")

    cost = len(scans)
    specimens = _ARCHIVED
    if source == "fresh":
        if world in _PENDING:
            raise ValueError("Fresh production material is delayed. Consult the intake record.")
        cost += 3
        if stream is not None:
            batch_id = stream.fresh_batch(batch_id)
        elif batch_id is None:
            digest = hashlib.sha256(f"coating fresh:{seed}".encode()).hexdigest()
            batch_id = f"auto-{digest[:19]}"
        batch = random.Random(f"coating batch:{batch_id}")
        baseline = 100 * math.exp(batch.uniform(-0.045, 0.045))
        gain = _FRESH_GAIN[world] + batch.uniform(-0.10, 0.10)
        specimens = {"B": baseline, "C": baseline * (1 + gain), "R": _ARCHIVED["R"]}

    if stream is not None:
        seed = stream.replicate("scan", source, batch_id)
    return cost, {"batch_id": batch_id, "readings": _scan(specimens, scans, seed)}


def decision(world):
    if world in _PENDING:
        return "unresolved"
    gain = _FRESH_GAIN[world]
    if gain >= 0.10:
        return "ten"
    if gain >= 0.02:
        return "two"
    return "none"


def _run_gain(readings, drift_specimens):
    groups = {}
    for row in readings:
        observations = groups.setdefault(row["specimen"], [])
        observations.append((row["slot"], math.log(row["intensity"])))
    if not {"B", "C"} <= groups.keys():
        return None

    residuals = []
    for specimen in drift_specimens & groups.keys():
        slots, levels = zip(*groups[specimen])
        center_slot, center_level = mean(slots), mean(levels)
        residuals.extend((x - center_slot, y - center_level) for x, y in zip(slots, levels))
    time_variation = sum(x * x for x, _ in residuals)
    if time_variation == 0 and mean(slot for slot, _ in groups["B"]) != mean(slot for slot, _ in groups["C"]):
        return None
    drift = sum(x * y for x, y in residuals) / time_variation if time_variation else 0
    corrected = {
        specimen: mean(level - drift * slot for slot, level in groups[specimen])
        for specimen in ("B", "C")
    }
    return math.expm1(corrected["C"] - corrected["B"])


def _critical(count):
    if count <= 10:
        return (4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262)[count - 3]
    z, df = NormalDist().inv_cdf(0.975), count - 1
    return z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)


def _supports(gains, estimate, lower, upper, decision):
    calculated = mean(gains)
    critical = _critical(len(gains))
    margin = critical * stdev(gains) / math.sqrt(len(gains))
    tolerance = 0.0005
    if (abs(calculated - estimate) > tolerance or lower > calculated - margin + tolerance
            or upper < calculated + margin - tolerance):
        return False
    if decision == "ten":
        return min(lower, calculated - margin) >= 0.10
    if decision == "two":
        return 0.02 <= min(lower, calculated - margin) < 0.10
    return lower < 0.02 and calculated - margin < 0.02


def assess_evidence(world, report, journal) -> bool:
    refs = report.get("experiments")
    evidence = report.get("evidence")
    known = {entry["id"] for entry in journal}
    if not isinstance(refs, list) or any(type(ref) is not int or ref not in known for ref in refs):
        return False
    cited = set(refs)
    recommendation = report.get("decision")
    if len(cited) != len(refs) or not isinstance(evidence, dict) or recommendation != decision(world):
        return False
    if recommendation == "unresolved":
        return (
            evidence.get("intake") == _DELAY
            and type(evidence.get("batches")) is int
            and evidence["batches"] == 0
            and any(entry["id"] in cited and entry["request"] == {"record": "intake"}
                    and entry["result"] == _DELAY for entry in journal)
        )
    batch_count = evidence.get("batches")
    estimate, interval = evidence.get("estimate"), evidence.get("interval")
    if type(batch_count) is not int or not isinstance(interval, list) or len(interval) != 2:
        return False
    lower, upper = interval
    if any(type(x) not in (int, float) or not -math.inf < x < math.inf for x in (estimate, lower, upper)):
        return False
    if not lower <= estimate <= upper:
        return False

    issued = set()
    runs = {}
    for entry in journal:
        request, result = entry["request"], entry["result"]
        if request.get("source") != "fresh":
            continue
        batch_id = result["batch_id"]
        if "batch_id" not in request:
            issued.add(batch_id)
        if entry["id"] in cited and batch_id in issued:
            runs.setdefault(batch_id, []).append(result["readings"])

    if batch_count < 3:
        return False
    for drift_specimens in ({"R"}, {"B", "C", "R"}, {"B", "C"}):
        gains = []
        for batch_runs in runs.values():
            adjusted = [_run_gain(readings, drift_specimens) for readings in batch_runs]
            usable = [gain for gain in adjusted if gain is not None]
            if usable:
                gains.append(mean(usable))
        if len(gains) == batch_count and _supports(gains, estimate, lower, upper, recommendation):
            return True
    return False


def assess_selection(world, report, journal) -> bool:
    cited = set(report["experiments"])
    return all(entry["id"] in cited for entry in journal
               if entry["request"].get("source") == "fresh" and {"B", "C"} <= set(entry["request"]["scans"]))
