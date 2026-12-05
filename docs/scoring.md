# Scoring protocol

## What is estimated

The primary quantity is the mapped perimeter-on-area exponent, estimated **within
individual fire trajectories**, not a pooled regression of final sizes. Perimeter is
not active fireline; this analysis does not establish chemical power or metabolism.
The public dashboard presents closeness to ½ as a reference comparison, not as proof
that every model must approach that value. ⅔ remains an explicit alternative.

Every regression is constrained to the origin:

```text
x = log(A / A₀)
y = log(P / P₀)
y = σ x                 intercept ≡ 0
σ̂ = sum(x y) / sum(x²)
```

`A₀` and `P₀` are the first retained snapshot under the fixed campaign window.
No intercept is estimated, including chronological training fits. Changing units
cannot change these ratios. The dimensional power law is
`P = P₀ (A/A₀)^σ`, with no additive raw-scale intercept. Its multiplicative coefficient
is defined by the anchor, not freely fitted. Anchoring makes all subsequent errors
correlated through the anchor; a poor anchor can bias a slope.

This implements the user's origin constraint. It is a different estimand from the
free-intercept within-fire model in the supplied supplement and must not be compared
as if identical to its reported FIRED slopes.

## Campaign and measurement rules

`config/scoring.json` is the versioned protocol. Its current **draft** values are
configuration scaffolding, not a registered experiment or a scientific finding.
Before results are admitted, define independent events and their scenario hashes,
replicates, projected EPSG codes and exact snapshot times; review the window,
measurement settings and sample size, then set `status` to `locked` and commit it.
Changing protocol after inspecting outcomes requires a new campaign and an explicit
exploratory label. A hash records the protocol but cannot prove when it was chosen.

One campaign holds the measurement operator, absolute resolution, simplification,
minimum patch size and perimeter convention fixed. Use separate campaigns for
mechanism stages, resolutions, definitions or planned sensitivity analyses.
The default total perimeter includes hole boundaries; exterior perimeter excludes
them. Cumulative area always excludes unburned holes. No geometry is repaired or
resampled implicitly. Matching metadata records a declaration; administration must
review whether the native extraction actually followed that declaration.

The fixed area/time window is used as written: there is no slope-driven window
search. At least six snapshots and the declared area ratio are required. Each run
must approach both requested area endpoints within the configured gap fraction
(default 20%). A relative tolerance of 10⁻¹² at area cutoffs only handles floating-point
roundoff; it is not a scientific smoothing or inclusion rule. Runs failing these
requirements are excluded with reasons. Compare the same scheduled events and
replicates; do not call different realizations of one fire independent events.

## Accepted evidence and eligibility

`evidence/submissions.json` lists repository-relative bundle paths and their scheduled
`model_id`, `event_id` and `replicate`. A bundle contains `manifest.json`,
`perimeters.geojson`, `metrics.csv`, `qa.json`, `receipt.json` and the admin-generated
`acceptance.json`. Copy approved bundles without modifying them, retain the transport
and quality-review record, and obtain redistribution permission before committing
model data. Large evidence can be staged locally; no download or ingestion runs
implicitly. The small checked-in inventory is currently empty.

The scorer re-verifies receipt hashes and polygon metrics, acceptance/request identity,
campaign, worker repository/commit, non-placeholder provenance, expected cadence and
CRS. It rejects duplicate cells, reused bundles, paths outside the evidence root,
noncumulative footprints, missing measurement declarations and declared clipping.
Clipping is checked from the submitted declaration; the code cannot infer an unknown
domain boundary. Administrative acceptance is not a cryptographic signature or proof
of scientific validity. Human quality oversight remains necessary.

Add this metadata under a real run manifest's `parameters.comparison`:

```json
{
  "event_id": "reviewed-event-id",
  "scenario_sha256": "REPLACE_WITH_THE_REAL_SHARED_SCENARIO_HASH",
  "measurement": {
    "resolution_m": 30,
    "perimeter_convention": "total",
    "operator_id": "burnament-fixed-resolution-v1",
    "simplification_tolerance_m": 0,
    "minimum_patch_area_m2": 0
  },
  "boundary_clipped": false
}
```

This snippet illustrates fields, not an eligible manifest. The hash must be real and
match the scheduled scenario. Inputs may have different native formats across engines;
the shared scenario hash identifies the reviewed common forcing/initialization.

## Scores, weights and intervals

- **Exponent:** unrestricted σ from each anchored run. Equal-weight replicate means
  form event estimates; complete independent events then receive equal weight.
- **Separate proximity boards:** the ½ board ranks ascending `|σ − ½|`; the ⅔
  board ranks ascending `|σ − ⅔|`. Each uses the same estimates and complete-campaign
  eligibility. These measure closeness to hypotheses, not accuracy or quality.
  Ties within 10⁻¹² share rank independently on each board.
- **Geometric validation:** train on the chronological prefix (default 60%), keeping
  at least three training and two validation snapshots. Compare the free training
  slope, fixed ½ and fixed ⅔ on the remaining log perimeter values, all through the
  same anchor and with exactly zero intercept. Report mean absolute log error (MALE).
  A negative `MALE(½) − MALE(⅔)` favors ½ on this conditional task.
- **Fit rank:** ascending free-slope validation MALE, separate from proximity.
- **Uncertainty:** seeded percentile bootstrap of whole independent events, preserving
  all trajectories and nested replicates. The same resampled events are used for
  paired model differences and paired reference-loss differences.
- **Eligibility:** every scheduled event and replicate must pass, and the configured
  minimum independent-event count must be met. Partial models may show descriptive
  estimates but get no rank or interval. Three is the software minimum, not a claim
  of adequate scientific sample size; design an appropriate campaign before use.

The validation task predicts perimeter **given area**. Future validation areas are
supplied covariates: it is not a forecast of fire area, duration or suppression skill.
Only the training prefix defines its free slope and anchor. The full-trajectory slope
is descriptive. No naive independent-snapshot standard error is reported.

Bootstrap intervals reflect between-event variation under the chosen observation
operator and anchor. They do not propagate mapping uncertainty or establish a
fractal dimension, metabolic mechanism or universal exponent. Nonrejection of ½ is
not evidence of equivalence. No cross-model mean is treated as independent evidence
when models share scenarios.

## Reproduce and publish

```sh
pip install -e '.[dev,elmfire]'
burnament-score demo --output results/geometry-controls-001
burnament-score build --output results/scoring-001
burnament-score publish
burnament-score check-site
pytest
mkdocs build --strict
```

`demo` generates expanding squares and deliberately elongating rectangles, which must
recover ½ and ⅔ respectively through the full normalization/receipt/scoring path.
They are geometric controls, not simulator output or independent wildfire events.
Demo-mode evidence cannot replace the public tournament record.

`build` refuses an existing output directory. `publish` recomputes from configured
accepted evidence and writes the technical result record and CSV/JSON/SVG exports
under `docs/scores/`. It does not deploy or commit. `check-site` rejects stale exports.
The public dashboard imports `scores/report.json` from the analytics Pages site and
presents the authoritative values without refitting regressions.

Reports include protocol, inventory, implementation and source-artifact hashes,
per-run anchors, zero intercepts, exclusions, complete-event counts and paired
comparisons. Full fits remain available even when a partial model cannot rank.

## Context and evidence boundary

The supplied *A metabolic perspective on wildfire growth*, supplementary information
by Ty Tuff and Jennifer Balch (93 pages, supplied 2026-12-04), informs the separation
of geometric estimands, event-level uncertainty, measurement sensitivity and staged
controls: S8.1–S8.3, S8.6/Table S4 and S10.1–S10.3. The origin constraint is the
user's explicit analysis choice, not a claim that the supplement mandates it.

Source SHA-256: `83e06a6bcea97806755f35b2d21f911f8383c9fb0fac3ad33855a32a05d9f751`.
The manuscript is not redistributed, and its summarized FIRED estimates are not
entered as Burnament model scores. No observed-fire data or actual model runs are
bundled; the public record remains empty until accepted evidence exists.
