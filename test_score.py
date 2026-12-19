"""Check aggregation and fail-closed behavior with Harbor-format trial records."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from score import METRIC, VERSIONS, score


class ScoreTest(unittest.TestCase):
    def test_paired_jobs(self):
        with TemporaryDirectory() as tmp:
            jobs = [Path(tmp) / str(i) for i in (1, 2)]
            for job, reward in zip(jobs, (0.5, 0.75)):
                for name in VERSIONS:
                    trial = job / f"{name}__trial"
                    trial.mkdir(parents=True)
                    result = dict(task_name=name, id=job.name + name, finished_at="2026-12-18T00:00:00Z",
                                  exception_info=None, verifier_result={"rewards": {METRIC: reward}})
                    path = trial / "result.json"
                    path.write_text(json.dumps(result))
            self.assertEqual(score(jobs)["pass^2"]["mean"], 0.625)
            result["verifier_result"]["rewards"][METRIC] = 0
            path.write_text(json.dumps(result))
            assessment = trial / "verifier" / "assessment.json"
            assessment.parent.mkdir()
            for status, expected in [("incorrect_decision", 0), ("correct_decision", 0.53125),
                                     ("budget_exhausted", 0.53125)]:
                assessment.write_text(json.dumps(dict(status=status, reward=0, spent=10, budget=10,
                                                       key_match=status != "incorrect_decision", cited=[1])))
                self.assertEqual(score(jobs)["pass^2"]["sets"][VERSIONS[name]["family"]], expected)
            assessment.unlink()
            assessment.parent.rmdir()
            with self.assertRaises(FileNotFoundError):
                score(jobs)
            self.assertEqual(score(jobs[:1])["pass^1"]["mean"], 0.5)
            with self.assertRaises(ValueError):
                score([jobs[0], jobs[0]])
            for invalid in ({"exception_info": {"type": "Timeout"}}, {"verifier_result": None}):
                path.write_text(json.dumps({**result, **invalid}))
                with self.assertRaises(ValueError):
                    score(jobs)
            path.unlink()
            trial.rmdir()
            with self.assertRaises(ValueError):
                score(jobs)
