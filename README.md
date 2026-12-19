# DebunkBench

Three sets from Appendix B, each with four hidden versions. An analyst receives a claim, a limited number of credits, and a virtual instrument. The analyst buys measurements and submits a decision with supporting evidence.

| Set | Question | Credits per version |
| --- | --- | ---: |
| [Coating](coating/instruction.md) | Does C4 raise mean intensity by at least 10% on new batches? | 196 |
| [Barnard’s Star](barnard/instruction.md) | Do later observations confirm the predicted planet signal? | 1,209 |
| [Optimizer](optimizer/instruction.md) | Does the candidate succeed more often and need fewer updates? | 112 |

## Build and check

Download the source archive from GitHub and extract it, or clone this repository. Run these commands from the repository root with Python 3.9 or later.

```sh
python3 build.py
python3 -B smoke.py
```

The first command creates 12 standalone Harbor tasks in `tasks/`. Barnard’s Star downloads public measurements from VizieR and IOP into `.catalogs/` and checks all six reconstructed tables against their frozen SHA-256 hashes. See [data sources and transformations](barnard/DATA.md). For an offline build of a synthetic set, run `python3 build.py --family coating --out coating-tasks` or substitute `optimizer`. Choose a new output directory for each build.

The smoke check buys one observation or batch per version and tests both decisions against the replay verifier. It needs no API key, model, or Docker.

## Run an analyst

Use Docker with Compose, a compatible Buildx plugin, and Harbor 0.25. For example, to exercise one task with Harbor’s no-op agent, run

```sh
uvx --from harbor==0.25.0 harbor run -p tasks/study-06359c74c8b0b24f -a nop
```

The no-op agent submits no report. For a real evaluation, select your analyst and model in Harbor. Give the analyst only the task instructions and the main container. Keep the checkout, version manifest, verifier and instrument internals outside its workspace. Start a fresh environment for each rollout. Replay archived journals in the pinned Harbor verifier image with the same Python runtime as the instrument. For example, Python 3.9 can produce different Optimizer measurements from Python 3.14.

## Run a complete Coating submission

After building the tasks, run the [example analyst](coating/analyst.py) locally on Linux or macOS. Choose a fresh output directory.

```sh
python3 example.py tasks/study-06359c74c8b0b24f example-output
```

The launcher connects the analyst to the instrument over a Unix socket and runs the verifier against the purchase journal. No model or Docker is needed. This local demonstration has no sandbox. Use Harbor for untrusted analysts.

The analyst buys 16 batches, scanning bare, coated, then bare on each. It tests once after all 16 batches. On this version the observed mean gain is 15.44% and the approximate one-sided 95% lower bound is 12.82%, above the required 10%. The analyst endorses the claim and cites all 16 purchases. Inspect `example-output/report.json`, `experiments.jsonl` and `assessment.json` to compare the submission, measurements and grade. The 96 credits spent leave a score of 100/196.

## Score complete Harbor jobs

Run each of the 12 versions once per job. Supply the Harbor job directories in rollout order. Each must contain one `study-…__…/result.json` per version. Use a second independent job with the same analyst for pass².

```sh
python3 score.py jobs/first
python3 score.py jobs/first jobs/second
```

The first command prints pass¹. The second prints pass¹ for the first job and pass² for the pair. Results include each set and the equally weighted mean on a 0–1 scale. The scorer requires the current verifier’s rewards. Regrade legacy runs with empty rewards before aggregation. It reads Harbor’s `science_with_observation_cost` reward. It rejects missing versions, repeated trials, unfinished trials, logged exceptions and missing rewards. For a zero reward, the scorer also reads the trial’s `verifier/assessment.json` to distinguish a correct decision from a failed submission. Run `python3 -m unittest test_score` to check the aggregation rules.

## Interpret results

The instrument records purchases in `/record/experiments.jsonl`. The verifier replays the purchases, checks the decision and cited experiment IDs in `/work/report.json`, and writes `assessment.json`. A correct decision with a nonempty report and valid citations earns (budget − credits spent) / budget. A correct submission that spends the last credit passes and contributes zero efficiency to the average. An incorrect decision or invalid submission fails the set. Scoring is deterministic. The verifier does not evaluate the statistical argument in the report.

For pass¹, average the four efficiencies only if all four versions pass. Otherwise the set scores zero. For pass², require all eight decisions across two independent runs to pass and average all eight efficiencies. Rerun infrastructure failures before scoring. These three sets are a subset of the full benchmark.

## License

The code and original task materials are available under the [MIT License](LICENSE). The third-party astronomy observations are downloaded separately and retain their original terms. Cite the [source publications](barnard/DATA.md) when using those measurements.
