#!/bin/sh
set -eu
cp /tests/config.json /record/config.json
python /tests/bench.py grade /record /work/report.json > /logs/verifier/assessment.json
python - <<'PYREWARD'
import json
from pathlib import Path
out = Path("/logs/verifier")
assessment = json.loads((out / "assessment.json").read_text())
(out / "reward.json").write_text(json.dumps({"science_with_observation_cost": assessment["reward"]}))
PYREWARD
