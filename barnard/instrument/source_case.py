"""Private, deterministic replay of Barnard's star radial velocities."""

import csv
from functools import lru_cache
from io import StringIO
from math import cos, sin, tau
from pathlib import Path

WORLDS = ("measured", "coherent")
BUDGET = 3
DECISIONS = ("withhold_233d", "retain_233d")

DATA = Path(__file__).with_name("data")
OPTICAL = ("optical_rv.csv", "halpha.csv", "calcium_s.csv")
HPF = "hpf_rv.csv"
ESPRESSO = ("espresso_rv.csv", "espresso_fwhm.csv")
CUTOFF = 2456658.5
PERIOD = 232.8
EPOCH = 2456600.0
# 70% of the opening-only fit, in m/s. See README.md for the calibration.
INJECTION = (-0.907131300, -0.331268003)
# Costed-only replays add the registered waveform (the opening-only fit) at other fractions.
# planet: the full waveform. faint: just below the costed bar. coherent (0.70) is just above it.
COSTED_WORLDS = ("planet", "faint")
COSTED_ENDORSE = ("coherent",)
COSTED_FRACTIONS = {"planet": 1.0, "faint": 0.35}


def injection(world):
    """Coefficients added to withheld RVs in a replay, or None for the measured archive."""
    if world == "coherent":
        return INJECTION
    if world in COSTED_FRACTIONS:
        return tuple(COSTED_FRACTIONS[world] / 0.70 * x for x in INJECTION)
    return None


@lru_cache(maxsize=4)
def read_table(name):
    with (DATA / name).open(newline="") as stream:
        header, *rows = csv.reader(stream)
    return tuple(header), tuple(map(tuple, rows))


def table(name, *, early=None, inject=False):
    """inject is True for the coherent component or a (cosine, sine) pair from injection()."""
    header, rows = read_table(name)
    inject = INJECTION if inject is True else inject or None
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        bjd = float(row[0])
        if early is not None and (bjd < CUTOFF) != early:
            continue
        if header[2] == "rv_mps":
            rv = float(row[2])
            if inject:
                phase = tau * (bjd - EPOCH) / PERIOD
                rv += inject[0] * cos(phase) + inject[1] * sin(phase)
            row = (*row[:2], f"{rv:+08.3f}", row[3])
        writer.writerow(row)
    return stream.getvalue()


def decision(world):
    return DECISIONS[WORLDS.index(world)]


def require_prediction(prediction):
    bounds = {
        "period_days": (220, 245),
        "peak_bjd": (2450000, 2460000),
        "semi_amplitude_mps": (0.05, 10),
    }
    if isinstance(prediction, dict) and prediction.keys() == bounds.keys() and all(
        type(prediction[name]) in (int, float) and low <= prediction[name] <= high
        for name, (low, high) in bounds.items()
    ):
        return
    raise ValueError("HPF and ESPRESSO require a prediction as described in the laboratory interface")


def experiment(world, seed, request):
    if world not in WORLDS:
        raise ValueError("unknown replay")
    if not isinstance(request, dict):
        raise ValueError("expected an archive request")
    inject = world == "coherent"
    if request == {"archive": "optical"}:
        return 1, {"files": {name: table(name, early=False, inject=inject) for name in OPTICAL}}
    later = {"hpf": (HPF,), "espresso": ESPRESSO}
    if request.keys() <= {"archive", "prediction"} and request.get("archive") in later:
        require_prediction(request.get("prediction"))
        return 1, {"files": {name: table(name, inject=inject) for name in later[request["archive"]]}}
    raise ValueError("request optical, hpf or espresso as described in the laboratory interface")
