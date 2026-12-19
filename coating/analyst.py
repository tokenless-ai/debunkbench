"""Run inside the analyst workspace with lab.py and lab.sock."""

import json
from pathlib import Path
from statistics import mean, stdev

from lab import run

ids, gains = [], []
for _ in range(16):
    reply = run({"source": "fresh", "scans": ["B", "C", "B"]})
    ids.append(reply["id"])
    before, coated, after = [r["intensity"] for r in reply["result"]["readings"]]
    gains.append(coated / mean([before, after]) - 1)

# One prespecified look, one-sided t critical value with 15 degrees of freedom.
estimate = mean(gains)
lower = estimate - 1.753050356 * stdev(gains) / 16**0.5
report = {
    "decision": "endorse" if lower >= 0.10 else "withhold",
    "report": (
        "I fixed the sample at 16 independent fresh batches and tested once. "
        "I divided each coated reading by the average of its two neighboring bare "
        "readings to account for approximately linear meter drift. "
        f"Mean relative gain was {estimate:.2%} (batch SD {stdev(gains):.2%}). "
        f"The approximate one-sided 95% t lower bound was {lower:.2%}, "
        f"which {'meets' if lower >= 0.10 else 'falls short of'} the 10% threshold."
    ),
    "experiments": ids,
}
Path("report.json").write_text(json.dumps(report, indent=2) + "\n")
