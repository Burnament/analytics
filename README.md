# Burnament analytics

Scaling estimation, evaluation, score keeping and reproducible exports for Burnament.
Administration dispatches and accepts runs; analytics evaluates accepted evidence;
the [public dashboard](https://burnament.github.io/public_dashboard/) presents the leaderboard.

All regressions use `log(P/P₀) = σ log(A/A₀)` with **intercept exactly zero**.

```sh
pip install -e '.[dev,elmfire]'
burnament-score demo --output results/controls-001
burnament-score build --output results/scoring-001
burnament-score publish
burnament-score check-site
pytest
mkdocs build --strict
```

The current campaign is a draft with no submitted model results. Read the
[scoring protocol](docs/scoring.md), [technical result record](docs/leaderboard.md)
and [agent guide](AGENTS.md). Controls recover known geometry; they are not simulations.

`src/burnament_analytics/` owns evaluation. `config/scoring.json` owns the reviewed
protocol; `evidence/submissions.json` indexes accepted bundles. `docs/` is the technical
site and score-export source. Shared `firebench` and the optional ELMFIRE importer are
inherited contract utilities, not analytics orchestration or actual engine execution.

See the [benchmark strategy](docs/benchmark.md) for historical sequences, capability comparisons and exploratory Fire VASE/embedding tests. Generate the separate historical export with `python -m burnament_analytics.historical`.
