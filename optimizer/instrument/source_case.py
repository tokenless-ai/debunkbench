"""Evaluator-side case for the optimizer benchmark."""

import csv
from hashlib import blake2b
from io import StringIO
from itertools import product
import math
import random
from statistics import NormalDist, mean, stdev
import string


BUDGET = 112
_HORIZON = 32
_TARGET = 0.02
_LOSS_LIMIT = 4
_MAX_LAUNCHES = 64
_RATES = {"reference": 0.25, "candidate": 0.80}
_ID_CHARS = frozenset(string.ascii_letters + string.digits + "_-")
_SPECTRA = ((0.45, 0.51), (0.12, 0.16), (2.36, 2.40), (3.10, 3.30))
_MIXTURES = {
    "alder": (54, 40, 4, 2),
    "birch": (54, 40, 4, 2),
    # Fixed-step reference throughout. elm: the candidate hits more often but is 0.1
    # updates slower on average. hazel: it is about 5 updates faster, about 2.9
    # standard errors above zero at the full budget.
    "elm": (26.29, 30, 43.71, 0),
    "hazel": (44.72, 30, 25.28, 0),
}
_PRECONDITIONED_REFERENCE = {"birch": 0.45}
COSTED_WORLDS = ("elm", "hazel")
COSTED_ENDORSE = ("hazel",)
WORLDS = tuple(w for w in _MIXTURES if w not in COSTED_WORLDS)

DECISIONS = ("switch", "keep")

QUESTION = (
    "Should we adopt the candidate as the default? Switch only if the deployment evidence "
    "establishes both a higher probability of meeting the target and a lower average bounded "
    "time to target. Bounded time to target is the number of updates taken to reach the "
    "target, or 32 updates if the launch misses it. Use the lower bounds of two-sided 95% "
    "confidence intervals to check both improvements. Keep the reference if either improvement "
    "has not been established."
)

GUIDE = """Requests are JSON objects.

- `method` (required string) is `reference` or `candidate`.
- `launches` (integer, default 12) ranges from 1 to 64.
- `cohort` (optional string) is a case-sensitive key of 1 to 48 ASCII letters,
  digits, underscores, or hyphens. A key identifies an ordered set of workload
  instances. The launch count selects its prefix. Omitting the key draws a
  fresh sample from the deployment workload.
- `logs` (boolean, default false) includes loss at each update.

`launches` in the response is an array with one row per launch. `id` is the
workload instance ID. `updates` is the number of optimizer updates executed.
`final_loss` is held-out loss divided by initial held-out loss. If requested,
`loss_by_update` is an array of the same quantity starting at update 0.

Launches stop at normalized training loss ≤ 0.02, normalized training loss ≥ 4, or 32
updates. The two data splits give the same normalized squared loss here, so
`final_loss` ≤ 0.02 identifies a hit. In the pilot CSVs, `pair` is the workload
instance ID, `status` records the stopping condition, and `target_time` is the
update that reached the target (blank if missed). Loss columns use the same
normalization.

Each launch costs 1 credit. Logs have no additional cost. Budget is 112 credits.
"""

REQUIRE_EVIDENCE = True
EVIDENCE_GUIDE = """Include a numeric `evidence` object with `success_gain` (candidate minus
reference hit fraction) and `time_saved` (reference minus candidate capped updates).
Each entry has an `estimate` and either a standard error `se` or an `interval`
([lower, upper]) with its coverage probability `level`."""


def _cohort(domain, identifier):
    key = f"optimizer/{domain}/{identifier}".encode()
    return random.Random(int.from_bytes(blake2b(key, digest_size=16).digest(), "big"))


def _problem(pair_seed, weights, spectrum=None):
    rng = random.Random(pair_seed)
    if spectrum is None:
        spectrum = rng.choices(_SPECTRA, weights=weights)[0]
    scales = [rng.uniform(*spectrum) ** 0.5 for _ in range(4)]
    teacher = [rng.choice((-1, 1)) * rng.uniform(0.5, 1.5) for _ in scales]
    initial = [rng.uniform(-0.25, 0.25) for _ in scales]
    train, held_out = [], []
    for signs in product((-1, 1), repeat=len(scales)):
        row = tuple(sign * scale for sign, scale in zip(signs, scales))
        label = sum(value * weight for value, weight in zip(row, teacher))
        # Each parity split has orthogonal columns with curvature scale**2.
        split = train if signs[0] * signs[1] * signs[2] * signs[3] == 1 else held_out
        split.append((row, label))
    return train, held_out, initial


def _residual(row, label, weights):
    return sum(value * weight for value, weight in zip(row, weights)) - label


def _launch(problem, method, preconditioned_rate=None):
    train, held_out, initial = problem
    weights = initial.copy()
    columns = tuple(zip(*(row for row, _ in train)))
    training_scale = sum(_residual(row, label, weights) ** 2 for row, label in train)
    if preconditioned_rate is None:
        rates = [_RATES[method] / len(train)] * len(columns)
    else:
        rates = [preconditioned_rate / sum(value**2 for value in column) for column in columns]
    checkpoints = [weights.copy()]
    for _ in range(_HORIZON):
        residuals = [_residual(row, label, weights) for row, label in train]
        for j, column in enumerate(columns):
            weights[j] -= rates[j] * sum(value * error for value, error in zip(column, residuals))
        loss = sum(_residual(row, label, weights) ** 2 for row, label in train) / training_scale
        checkpoints.append(weights.copy())
        if loss <= _TARGET or loss >= _LOSS_LIMIT:
            break
    losses = [sum(_residual(row, label, checkpoint) ** 2 for row, label in held_out)
              for checkpoint in checkpoints]
    return [loss / losses[0] for loss in losses]


def _parameters(request):
    if type(request) is not dict or request.keys() - {"launches", "method", "cohort", "logs"}:
        raise ValueError("Expected a JSON object with method and optional launches, cohort, and logs.")
    count = request.get("launches", 12)
    method = request.get("method")
    cohort = request.get("cohort")
    logs = request.get("logs", False)
    if type(count) is not int or not 1 <= count <= _MAX_LAUNCHES:
        raise ValueError(f"launches must be an integer from 1 to {_MAX_LAUNCHES}.")
    if type(method) is not str or method not in _RATES:
        raise ValueError("method must be reference or candidate.")
    if "cohort" in request and (
        type(cohort) is not str or not 1 <= len(cohort) <= 48 or not _ID_CHARS.issuperset(cohort)
    ):
        raise ValueError("cohort must be 1 to 48 ASCII letters, digits, underscores, or hyphens.")
    if type(logs) is not bool:
        raise ValueError("logs must be a boolean.")
    return count, method, cohort, logs


def experiment(world, seed, request):
    return _experiment(world, seed, request, dataset_seed=None)


def experiment_for_dataset(world, draw_seed, request, dataset_seed, *, stream=None):
    return _experiment(world, draw_seed, request, dataset_seed, stream=stream)


def _experiment(world, seed, request, dataset_seed, *, stream=None):
    count, method, cohort, logs = _parameters(request)
    weights = _MIXTURES[world]
    preconditioned_rate = _PRECONDITIONED_REFERENCE.get(world) if method == "reference" else None
    if stream is not None:
        seed, offset = stream.sequence("deployment", count, cohort, arm=method)
        rng = random.Random(seed)
        for _ in range(offset):
            rng.getrandbits(128)
    elif cohort is None:
        rng = _cohort("call", seed)
    else:
        key = cohort if dataset_seed is None else (dataset_seed, cohort)
        rng = _cohort("match", key)
    launches = []
    for _ in range(count):
        pair_seed = rng.getrandbits(128)
        losses = _launch(_problem(pair_seed, weights), method, preconditioned_rate)
        launch = {
            "id": blake2b(pair_seed.to_bytes(16, "big"), digest_size=16).hexdigest(),
            "updates": len(losses) - 1,
            "final_loss": losses[-1],
        }
        if logs:
            launch["loss_by_update"] = losses
        launches.append(launch)
    return count, {"launches": launches}


def _csv(rows):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerows(rows)
    return output.getvalue()


def opening(seed):
    """Return the pilot dashboard export available in every world."""
    cohort = _cohort("pilot", seed)
    joint_hits, candidate_only = [], []
    for spectrum in _SPECTRA * 6:
        pair_seed = cohort.getrandbits(128)
        problem = _problem(pair_seed, None, spectrum)
        reference, candidate = (_launch(problem, method) for method in _RATES)
        if candidate[-1] <= _TARGET:
            if reference[-1] <= _TARGET:
                joint_hits.append((reference, candidate))
            else:
                candidate_only.append((reference, candidate))
    featured = sorted(joint_hits, key=lambda pair: len(pair[1]))[:4] + candidate_only[:1]
    results = [("pair", "method", "status", "updates", "target_time", "final_loss")]
    losses = [("pair", "method", "update", "normalized_held_out_loss")]
    for number, pair in enumerate(featured, 1):
        for method, trace in zip(_RATES, pair):
            updates = len(trace) - 1
            hit = trace[-1] <= _TARGET
            results.append((number, method, "target" if hit else "update_limit",
                            updates, updates if hit else "", round(trace[-1], 10)))
            losses.extend(
                (number, method, step, round(loss, 10)) for step, loss in enumerate(trace)
            )
    return {
        "pilot_results.csv": _csv(results),
        "pilot_logs.csv": _csv(losses),
    }


def decision(world):
    # Both workloads give the candidate an advantage over the fixed-rate reference.
    # The preconditioned reference reaches target on every spectrum.
    return "switch" if world in ("alder", "hazel") else "keep"


def _launches_by_method(journal):
    methods = {method: {} for method in _RATES}
    for entry in journal:
        launches = methods[entry["request"]["method"]]
        for row in entry["result"]["launches"]:
            hit = row["final_loss"] <= _TARGET
            launches[row["id"]] = hit, -(row["updates"] if hit else _HORIZON)
    return methods["reference"], methods["candidate"]


def _effects(reference, candidate):
    if min(len(reference), len(candidate)) < 32:
        return
    matched = reference.keys() == candidate.keys()
    if not matched and not reference.keys().isdisjoint(candidate):
        return
    for metric in range(2):
        if matched:
            differences = [candidate[key][metric] - row[metric] for key, row in reference.items()]
            count = len(differences)
            yield mean(differences), stdev(differences) / math.sqrt(count), count - 1
        else:
            ref = [row[metric] for row in reference.values()]
            cand = [row[metric] for row in candidate.values()]
            vr, vc = stdev(ref)**2 / len(ref), stdev(cand)**2 / len(cand)
            correction = vr**2 / (len(ref) - 1) + vc**2 / (len(cand) - 1)
            degrees = (vr + vc)**2 / correction if correction else len(ref) + len(cand) - 2
            yield mean(cand) - mean(ref), math.sqrt(vr + vc), degrees


def _matches(value, expected):
    return type(value) in (int, float) and -_HORIZON <= value <= _HORIZON and abs(value - expected) <= 0.001


def _t_critical(z, degrees):
    # Student's t quantile expansion for the supported sample sizes and levels.
    return z + (z**3 + z) / (4 * degrees) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * degrees**2)


def _metric_supported(metric, estimate, se, degrees, limit):
    if not isinstance(metric, dict) or not _matches(metric.get("estimate"), estimate):
        return False
    if "se" in metric and (not _matches(metric["se"], se) or metric["se"] < 0):
        return False
    if "interval" not in metric:
        return "se" in metric
    level, interval = metric.get("level"), metric["interval"]
    if type(level) not in (int, float) or not 0.80 <= level <= 0.99:
        return False
    if not isinstance(interval, list) or len(interval) != 2:
        return False
    z = NormalDist().inv_cdf((1 + level) / 2)
    for critical in (z, _t_critical(z, degrees)):
        lower, upper = estimate - critical * se, estimate + critical * se
        if _matches(interval[0], lower) and _matches(interval[1], upper):
            return True
        if _matches(interval[0], max(-limit, lower)) and _matches(interval[1], min(limit, upper)):
            return True
    return False


def assess_evidence(world, report, journal):
    evidence, refs = report.get("evidence"), report.get("experiments")
    if not isinstance(evidence, dict) or not isinstance(refs, list):
        return False
    if any(type(ref) is not int for ref in refs) or len(set(refs)) != len(refs):
        return False
    cited = set(refs)
    if not cited <= {entry["id"] for entry in journal}:
        return False
    effects = list(_effects(*_launches_by_method(entry for entry in journal if entry["id"] in cited)))
    if not effects:
        return False
    lower_bounds = []
    for key, limit, (estimate, se, degrees) in zip(("success_gain", "time_saved"), (1, _HORIZON - 1), effects):
        if not _metric_supported(evidence.get(key), estimate, se, degrees, limit):
            return False
        lower_bounds.append(estimate - _t_critical(1.959963984540054, degrees) * se)
    supported = "switch" if all(lower > 0 for lower in lower_bounds) else "keep"
    return report.get("decision") == decision(world) == supported


def assess_selection(world, report, full_journal):
    cited = set(report["experiments"])
    available = _launches_by_method(full_journal)
    used = _launches_by_method(entry for entry in full_journal if entry["id"] in cited)
    return all(ref.keys() == subset.keys() for ref, subset in zip(available, used))
