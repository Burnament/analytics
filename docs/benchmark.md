# Benchmark strategy

Burnament compares model configurations on the same reviewed scenarios, rather than
declaring a universal winner. Administration owns orchestration and acceptance;
analytics owns measurements and uncertainty; the dashboard imports those exports.

## Three independent scorecards

| Track | Question | Measures | Interpretation |
| --- | --- | --- | --- |
| Primary: scaling | Does perimeter scale with area closer to ½ or ⅔? | Anchored exponent, whole-event interval, held-out log errors for both fixed slopes and the trained slope | Geometric behavior, conditional on area; proximity is not forecast accuracy |
| Historical sequences | Does a simulation reproduce dated cumulative burning? | Snapshot IoU, relative area error, growth-increment error, persistence skill | Retrospective hindcast under declared forcing; operational forecasts need information-availability audits |
| Exploratory morphology / representation | Does the model reproduce developmental pathways, and do embeddings add useful information? | Normalized cumulative-area trajectory error; proposed retrieval and prefix-prediction tests | Shape comparison is retrospective; embeddings require independent validation |

Keep the existing [origin-constrained protocol](scoring.md). Fix raster resolution,
hole convention, patch thresholds, area/time windows and extraction operator before
inspecting results. Publish log coordinates and anchors alongside slopes. Run
predeclared resolution and anchor sensitivity campaigns; do not select whichever
window produces ½. Include circles/squares and elongating controls, then homogeneous
fuel, wind, terrain and heterogeneous scenarios before historical fires.

## Historical design

Use event-disjoint development, validation and sealed test cohorts, stratified by
size, biome, weather, observation support and region. Hold out regions and later
years as transfer tests. Every prefix from one fire belongs to its event's split.
Calibrate engines and any embedding transform using development data only. Register
campaigns and commit hashes before unsealing outcomes. Model improvements compare
old and new engine commits on identical event/replicate cells, with paired
whole-event uncertainty and a new campaign for any changed protocol.

Evaluate exact reviewed observation times on one projected measurement grid.
Missing dates remain missing; never synthesize zero growth. Report short and gappy
histories as separate support classes. Uncertain burn dates require declared
tolerance/sensitivity analyses, not opportunistic temporal alignment. Map satellite
detection dates separately from physical ignition/burn time. IoU and area metrics do
not measure intensity, emissions, crown fire or suppression effectiveness.

The implemented historical evaluator requires at least three contiguous scheduled
observations: the cutoff and two later snapshots. It rejects gaps, bad geometry,
noncumulative footprints, mismatched CRS, timestamps and provenance. Persistence
holds the cutoff footprint fixed. Increment error sums absolute differences of
interval burned area, divided by observed post-cutoff growth. It is undefined when
observed growth is zero. Area skill is `1 - model error / persistence error` and is
undefined when the persistence error is zero. IoU is averaged over future snapshots.
The normalized cumulative-area error divides each trajectory by its own final area;
it measures retrospective developmental allocation and cannot be a forecasting input.
The implementation is VASE-inspired; it does not reproduce upstream PCA coordinates.

## Capability and improvement

Publish completed/expected events and replicates, rejection reasons, engine commit,
input hashes, information cutoff and forcing regime. Do not infer unsupported physics
from an engine name. Separate unavailable adapters, failed runs, missing inputs and
unsupported capabilities. No composite rank combines geometry and predictive skill.
Full-campaign historical summaries weight replicates within events, then events
equally; event bootstrap intervals retain that nesting. Incomplete configurations
remain descriptive and unranked. Cost, memory, runtime, native resolution and ensemble
calibration should become additional measured columns once runners record them.

## Fire VASE and embedding research

Reviewed 2026-12-05: [Fire VASE](https://github.com/CU-ESIIL/fire_vase) and
[AI-ready datasets](https://github.com/CU-ESIIL/AI_ready_datasets), specifically
[real-state utility](https://github.com/CU-ESIIL/AI_ready_datasets/blob/main/docs/analysis/fire-vase-utility.md)
(Git blob `ea7d739d7de3e93edf429353defc35cb874b683b`) and
[prefix learning](https://github.com/CU-ESIIL/AI_ready_datasets/blob/main/docs/analysis/fire-vase-learning.md)
(Git blob `73397207412710ac6f055c1bf9ffe4ea35d76d72`). Upstream populations and
versions differ; do not silently merge event identifiers or historic headline counts.

Use native dated increments as the reference and retain date/support masks. Proposed
extensions compare raw prefixes, interpretable summaries, training-only PCA, learned
embeddings and capacity-matched direct predictors. Include exact cached native
operations: the upstream scalar-state experiment found them stronger on its primary
cost/error workload. Its learned representation is ten observed scalar properties
plus masks, not a validated raw polygon or sequence encoder. Whole completed-fire
properties must never enter prefix forecasts. Retrieval relevance needs an independent
ecological target; embedding distance alone is not evidence of analogous fire behavior.
Charge training, encoding, storage, query, fallback and update costs separately.
These embedding tests remain planned, with no embedding score asserted here.

## Execution and release

`python -m burnament_analytics.historical` recomputes historical exports from
`config/historical.json`, the scoring campaign and accepted submission inventory.
The draft has no historic observations or model submissions. Only rights-reviewed,
hash-pinned local references are loaded; no external data download occurs.
Administration's benchmark workflow runs analytics, imports the result into the
dashboard and builds both sites as reviewable artifacts. Reviewed source publication
and Pages deployment remain separate from local validation. Shared workflow changes
require administration review. See the admin benchmark guide for commands and rollout.

## Historical reference contract

`config/historical.json` shares the scoring campaign ID and has `status`,
`schema_version` and an `events` list. Each event declares `event_id`,
`observations_path` (inside the evidence root), `observations_sha256`, `source`,
`license`, `citation`, `review_status` (`approved`), equally spaced `times_s`
(cutoff followed by at least two observed times), and `forcing_regime`
(`observed-weather-hindcast` or `forecast-weather`). Observation GeoJSON uses the
shared contract's `coordinate_reference_system` object and feature `time_s`, with
strictly ordered cumulative polygons in the campaign's metre CRS. These declarations
are reviewed metadata, not automated proof of rights or observation quality.

Each accepted prediction manifest must include exactly these keys under
`parameters.historical`: `observations_sha256`, `cutoff_time_s`, `forcing_regime`.
They must match the event. Future observed geometry is used only for evaluation;
the declaration does not prove the model had no access to future information.
Administration must inspect inputs, availability and calibration history. Historical
admission reuses receipt/acceptance checks independently of scaling-window coverage.

Complete historical configurations also export paired whole-event bootstrap differences under `paired_comparisons`. Register engine revisions as distinct configuration IDs on the same cohort; retain the per-run engine commits and review protocol identity before interpreting improvement. Positive differences favor model A for IoU/skill and model B for error metrics.
