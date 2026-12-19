Send one JSON object.

- `source`: `archived` or `fresh`. Archived specimens are `B0` (uncoated)
  and `C4` (coated). Fresh specimens are `B` (uncoated) and `C` (C4
  process), cut from the same material batch.
- `scans`: ordered array of 1 to 24 specimen IDs for one run. `R` is a
  100-unit intensity standard available with either source.
- `batch_id`: optional for fresh runs. Choose a name with 1 to 24 ASCII letters, digits,
  underscores or hyphens. Omit it to obtain a new batch. Reusing an ID
  selects the same specimens.

The result contains `batch_id` for fresh material (null for archived
material) and an array of `readings`. Each reading has `slot` (position
in the run from 1), `specimen` (ID) and `intensity` (intensity units at
550 nm).

`screen.csv` contains the coating screen for uncoated B0 and coated
specimens C1 through C4. `archived_repeats.csv` contains repeat readings
of B0 and C4 from that screen. Both CSVs use the reading fields above.

Each scan costs 1 credit. Each fresh run costs 3 additional credits.
Send `{"record":"intake"}` for a one-credit logistics record. If intake is
delayed, `delay_days` gives the next review time and `deferral_cost_usd` is
the cost of keeping the launch slot open for that delay.

The lab assigns fresh batches in first-use order. Reuse a request name or an issued batch ID to scan the same specimens in a new run. Scan order determines each position in that run.
