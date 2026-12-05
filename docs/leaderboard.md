# Technical evaluation record

[Public leaderboard](https://burnament.github.io/public_dashboard/leaderboard/). This is the underlying technical record. The exponent **σ**
is estimated within runs, then averaged over matched independent events.
**½** is the smooth-shape reference; **⅔** is a contrasting hypothesis.

[Scoring method](scoring.md){ .md-button }
[Model websites](models.md){ .md-button }

**Campaign:** `scaling-v1` · **Protocol:** draft · **Ranked:** 0/12

**Usable runs:** 0 · **Missing scheduled runs:** 0 · **Rejected:** 0

!!! info "Awaiting verified model evidence"
    No model has a complete eligible campaign. Dashes mean no estimate, never zero.
    No synthetic controls or literature summaries are entered as model results.
    The draft protocol must be reviewed and locked before submissions are scored.

## Exponents and reference proximity

Two independent boards rank distance to **½** and **⅔**, respectively.
Both use the same exponent estimates, eligibility rules and tie tolerance.
Proximity measures closeness to a hypothesis, not accuracy or model quality.

![Model exponents and event-bootstrap intervals against one-half and two-thirds references.](scores/exponents.svg)

### Closest to ½

Ranked by **|σ − ½|**, smallest first.

| Rank | Model website | σ | 95% event interval | Distance to ½ | Events | Status |
| ---: | --- | ---: | --- | ---: | ---: | --- |
| — | [CAWFE](https://burnament.github.io/cawfe/) | — | — | — | 0/0 | no-results |
| — | [Cell2Fire](https://burnament.github.io/cell2fire/) | — | — | — | 0/0 | no-results |
| — | [ELMFIRE](https://burnament.github.io/elmfire/) | — | — | — | 0/0 | no-results |
| — | [FARSITE](https://burnament.github.io/farsite/) | — | — | — | 0/0 | no-results |
| — | [FIRETEC](https://burnament.github.io/firetec/) | — | — | — | 0/0 | no-results |
| — | [FlamMap / MTT](https://burnament.github.io/flammap-mtt/) | — | — | — | 0/0 | no-results |
| — | [PHOENIX RapidFire](https://burnament.github.io/phoenix-rapidfire/) | — | — | — | 0/0 | no-results |
| — | [QUIC-Fire](https://burnament.github.io/quic-fire/) | — | — | — | 0/0 | no-results |
| — | [Spark](https://burnament.github.io/spark/) | — | — | — | 0/0 | no-results |
| — | [W.I.S.E.](https://burnament.github.io/wise/) | — | — | — | 0/0 | no-results |
| — | [WFDS](https://burnament.github.io/wfds/) | — | — | — | 0/0 | no-results |
| — | [WRF-SFIRE](https://burnament.github.io/wrf-sfire/) | — | — | — | 0/0 | no-results |

### Closest to ⅔

Ranked by **|σ − ⅔|**, smallest first.

| Rank | Model website | σ | 95% event interval | Distance to ⅔ | Events | Status |
| ---: | --- | ---: | --- | ---: | ---: | --- |
| — | [CAWFE](https://burnament.github.io/cawfe/) | — | — | — | 0/0 | no-results |
| — | [Cell2Fire](https://burnament.github.io/cell2fire/) | — | — | — | 0/0 | no-results |
| — | [ELMFIRE](https://burnament.github.io/elmfire/) | — | — | — | 0/0 | no-results |
| — | [FARSITE](https://burnament.github.io/farsite/) | — | — | — | 0/0 | no-results |
| — | [FIRETEC](https://burnament.github.io/firetec/) | — | — | — | 0/0 | no-results |
| — | [FlamMap / MTT](https://burnament.github.io/flammap-mtt/) | — | — | — | 0/0 | no-results |
| — | [PHOENIX RapidFire](https://burnament.github.io/phoenix-rapidfire/) | — | — | — | 0/0 | no-results |
| — | [QUIC-Fire](https://burnament.github.io/quic-fire/) | — | — | — | 0/0 | no-results |
| — | [Spark](https://burnament.github.io/spark/) | — | — | — | 0/0 | no-results |
| — | [W.I.S.E.](https://burnament.github.io/wise/) | — | — | — | 0/0 | no-results |
| — | [WFDS](https://burnament.github.io/wfds/) | — | — | — | 0/0 | no-results |
| — | [WRF-SFIRE](https://burnament.github.io/wrf-sfire/) | — | — | — | 0/0 | no-results |


Intervals containing either reference are not equivalence tests or proof of a universal
exponent. Incomplete models can show descriptive estimates but receive no rank
or confidence interval. Synthetic controls remain separate from this table.

## Conditional geometric prediction

Scores predict perimeter **given area**, on the final chronological portion of
each retained trajectory. This is not a future-area forecast. All candidate
lines share the training anchor and zero intercept. Lower mean absolute log
error (MALE) is better; negative Δ favors ½ over ⅔.

| Fit rank | Model | Free-slope MALE | Fixed ½ MALE | Fixed ⅔ MALE | Δ = ½ − ⅔ |
| ---: | --- | ---: | ---: | ---: | ---: |
| — | CAWFE | — | — | — | — |
| — | Cell2Fire | — | — | — | — |
| — | ELMFIRE | — | — | — | — |
| — | FARSITE | — | — | — | — |
| — | FIRETEC | — | — | — | — |
| — | FlamMap / MTT | — | — | — | — |
| — | PHOENIX RapidFire | — | — | — | — |
| — | QUIC-Fire | — | — | — | — |
| — | Spark | — | — | — | — |
| — | W.I.S.E. | — | — | — | — |
| — | WFDS | — | — | — | — |
| — | WRF-SFIRE | — | — | — | — |

## Origin constraint

![Accepted trajectory log coordinates and reference slopes](scores/loglog.svg)

**Every regression passes through (0, 0):** `log(P/P₀) = σ log(A/A₀)`.
The first retained snapshot defines `A₀` and `P₀`. The intercept is exactly
**0**, including training fits. Dimensionless ratios preserve the slope when
units change. This anchored estimand differs from a free-intercept slope.

Replicates receive equal weight within events; complete independent events then
receive equal weight. Percentile intervals resample whole events, keeping
trajectories and replicates together. They reflect event variation conditional
on the mapping and anchor assumptions, not propagated measurement uncertainty.

## Download the score record

- [Model scores (CSV)](scores/leaderboard.csv)
- [Run fits, anchors, zero intercepts and evidence hashes (CSV)](scores/run-fits.csv)
- [Missing and rejected cells (CSV)](scores/exclusions.csv)
- [Paired model differences (CSV)](scores/comparisons.csv)
- [Full protocol, fits, intervals and provenance (JSON)](scores/report.json)

Protocol fingerprint: `9ec46e1ab3731c375115a3c8d4c73bb2cbbd8d999376316d4b82e7d2a37ff561`.

Generated from repository evidence by `burnament-score publish`. Administration
owns run acceptance and quality review; analytics owns this derived score record.
[Scoring and reproduction guide](scoring.md) · [Administration hub](https://burnament.github.io/administration-/)
