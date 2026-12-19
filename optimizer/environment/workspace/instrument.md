Requests are JSON objects.

- `method` (required string) is `reference` or `candidate`.
- `launches` (integer, default 12) ranges from 1 to 64.
- `cohort` (optional string) is a case-sensitive key of 1 to 48 ASCII letters,
  digits, underscores or hyphens. Within this trial, a key identifies an ordered set of workload
  instances. The launch count selects its prefix. Omitting the key draws a
  fresh sample from the deployment workload.
- `logs` (boolean, default false) includes loss at each update.

The response contains `launches`, with one row per launch. `id` is the
workload instance ID. `updates` counts optimizer updates executed.
`final_loss` is held-out loss divided by initial held-out loss. If requested,
`loss_by_update` contains the same quantity starting at update 0.

Launches stop at normalized training loss ≤ 0.02, normalized training
loss ≥ 4, or 32 updates. Both data splits give the same normalized squared
loss, so `final_loss` ≤ 0.02 identifies a hit.

`pilot_results.csv` and `pilot_logs.csv` cover the same five workload
instances from the pilot dashboard export.
`pair` identifies a workload instance within these exports. `method`,
`updates` and `final_loss` have the definitions above. `status` records
the stopping condition, and `target_time` is the update that reached the
target (blank on a miss). `update` is the update index and
`normalized_held_out_loss` uses the same normalization as `final_loss`.

Each launch costs 1 credit. Logs have no additional cost.

The lab assigns cohorts in first-use order. Without a cohort, each method draws its own sequence of fresh workloads.
