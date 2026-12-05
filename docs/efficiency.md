# Simplicity, compute, data and inference yield

The efficiency track rewards simple, fast and useful configurations on the same
reviewed task. Keep these boards separate from the independent ½ and ⅔ proximity
boards and from historical predictive skill. An engine has no universal parameter,
data or compute cost independent of its configuration, resolution and workload.

## What is counted

| Quantity | Definition |
| --- | --- |
| Active parameters | Scalar dimensions in the complete effective configuration, including defaults actually used; exclude paths/IDs and count vector dimensions explicitly |
| Calibrated / learned parameters | Subset estimated from data, including learned weights; fixed physical/numerical settings remain in the active count |
| Logical datasets | Distinct source/version pairs used as model inputs; tiles and files do not each become a dataset |
| Staged input bytes | Sum of the declared consumed-input files/subsets; not assumed equal to network transfer or storage footprint |
| CPU seconds | Measured local process-tree user + system CPU time on the declared hardware |
| Wall seconds | Measured inference turnaround for the same scenario, horizon, resolution and replicate |
| Memory | Peak process RSS reported separately; this is not summed concurrent-process or cluster memory |
| Compute dollars | Only recorded actual attributable compute cost; no guessed rates or missing-as-zero values |

Runtime measurement is implemented in admin's `automation/measure_native.py`; models
own native case recipes. It pins engine commits, hashes executables and declared
inputs, checks expected outputs, measures a bounded subprocess and preserves failures.
A native smoke report is not administration acceptance or a scientific prediction.

Copy a reviewed run's `accounting` object under `manifest.parameters.accounting`
before normalization/receipt creation. Do not mutate an accepted bundle afterward.
The accounting version is `1.0.0`. `review_status` starts `pending`. Parameter
inventories declare `coverage`, effective `entries` with `name`, `kind` and
`dimensions`, and count totals. Data declares logical source/version records, input
assets/bytes and coverage. Compute declares hardware/device, local measurement scope
and measured seconds. The reader re-verifies admin-accepted bundles; metadata is not
a cryptographic proof that an inventory is exhaustive. Administration must audit it.

Only `complete-effective-configuration`, `complete-declared-inputs` and approved
review can support their respective simplicity/data boards. A model exposing only
11 command-line values while hiding its defaults is **not** credited with 11 total
parameters. Unknown calibration or data requirements remain unknown. Geometry labels
used only for evaluation are tracked separately from model inputs.

## Compare like with like

`config/efficiency.json` is currently **draft**. Lock the scenario campaign, counting
policy, inference scope and hardware/device cohort before ranking. Keep resolution,
forecast horizon, simulated domain, initialization information and event splits
fixed. Record threads/processes, warm/cold cache, preparation and training separately;
protocol review must establish comparability. Local CPU accounting cannot measure
remote MPI workers, GPU kernels, cloud billing or an entire container server from
client-process CPU time. Those require trusted provider/runtime counters.

Replicates are averaged inside events and independent events receive equal weight.
Each metric needs every scheduled cell. Ranks tie within 10⁻¹². Point cost/yield ranks
are descriptive; they do not supply uncertainty for timing noise or the skill/cost
ratio. Use repeated measured trials and paired event uncertainty for improvement claims.

## What ROI means here

The implemented yield measures are historical `area_skill_vs_persistence` per CPU-hour,
per GiB of staged input and, when measured, per compute dollar. Negative skill stays
negative. A zero or missing denominator produces no yield. These are predictive
inference yields, **not financial ROI**, causal scientific information or economic
benefit. Training/calibration/preparation costs and amortization over repeated
forecasts remain separate, rather than being silently treated as free.

The Pareto frontier jointly maximizes historical skill while minimizing active
parameter count, CPU seconds and staged input bytes. A configuration is dominated
when another is no worse on every dimension and better on at least one. There is no
single weighted quality score. Low cost alone cannot establish useful prediction.

## Reproduce

```sh
python -m burnament_analytics.historical
python -m burnament_analytics.efficiency
```

[Download the accounting export](scores/efficiency.json). The admin review builder
and shared analytics Pages workflow run both commands; the dashboard imports these
values without computing new ranks. Current model submissions are empty, so no real
simplicity, cost or ROI rankings are asserted.
