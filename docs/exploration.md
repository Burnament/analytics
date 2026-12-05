# Native exploration record

**Unranked research probes · 2026-12-05.** These searches are separate from the accepted tournament inventory. No historical predictive skill, financial ROI or overall model ranking is inferred.

Four working spread integrations used bounded gridMET subsets through data supply, with model-owned native preparation and output conversion. Each objective had its own candidate controls. Daily forcing was held constant within idealized/sample runs; some trial variables were deliberately drawn from different sampled days. These are constructed scenarios, not historic reconstructions.

The ledger records **97 native executions** (93 completed, 4 failed), including replayed/superseded cohorts. Analytics checked **72 selected probe exports**, recomputing geometry measurements and checking native receipt/accounting bindings. Preparation, network, build and training costs are not included in that native CPU sum.

| Model | Closest probe to ½: σ | Closest probe to ⅔: σ | Largest probe: new area | Fastest probe: equivalent-radius growth |
| --- | ---: | ---: | ---: | ---: |
| cell2fire | 0.557992 | 0.666577 | 2.03e+06 m² | 0.082848 m/s |
| elmfire | 0.525113 | 0.593035 | 130625 m² | 0.255029 m/s |
| farsite | 0.52524 | 0.52524 | 771300 m² | 0.0726291 m/s |
| wrf-sfire | 0.588866 | 0.596938 | 504 m² | — m/s |

Values are selected within each model’s dedicated objective candidates. **Do not order this table as a leaderboard:** horizons, input assumptions, initial footprints, grids and hardware differ. The common official campaign window is not satisfied. A target exponent match is not evidence of prediction accuracy.

## What changed

- **ELMFIRE:** sampled weather plus explicit fuel/moisture/numerical variants; later fuel-pattern and direction refinements kept the 1,800-second horizon and 60-second observation cadence fixed. A largest-area refinement increased new area from 26,875 to 130,625 m² in this constructed scenario.
- **Cell2Fire:** an isolated observation-only source patch records successful ignition times. Output grid numbers are not clocks. The trace is checked against the final burned grid. Head-spread-factor refinement found a slope near ⅔ without changing the six-hour horizon or 30-minute cadence. The sample’s 100 m initial cell violates the proposed extreme-test ignition cap, and its CRS identity remains unverified.
- **FARSITE:** sample forcing and numerical variants used a fixed two-hour horizon and ten-minute cadence. Point seeds produced no resolved growth. A small square seed with compatible perimeter/distance resolution then worked. Four proposals that violated the native resolution constraint failed and remain in the ledger. The original large ignition is separately flagged.
- **WRF-SFIRE:** the 20-second cohort did not resolve a useful scaling range. A separately declared 120-second cohort uniformly reduced domain size and output fields, using fixed 6 m fire cells and five-second snapshots. Strict negative LFN excludes zero-valued ghost cells. The empty initial snapshot prevents a fastest claim. A representative three-variable file was about 10 MB rather than 261 MB; CPU comparisons remain single-trial numerical-control probes without established equivalent fidelity.

## What remains unavailable

Historical optimization needs geographically/time-aligned fuel, forcing and ignition inputs with held-out dated observations. Complete reviewed effective parameter inventories and matched historical skill are needed before simplicity/ROI entries. WFDS currently has only a heat-transfer component check, not a wildfire perimeter adapter. WISE requires native x86_64 replay; licensed/custodian engines remain deferred. No missing quantity becomes a zero score.

## Evidence and reproduction

[Full sanitized report and attempt hashes](https://github.com/Burnament/analytics/blob/main/evidence/exploration/native-search-20261205.json). Raw native outputs and generated cases remain in ignored model-local result directories; durable artifact publication is still a launch requirement. Public records contain hashes, diagnostics and limitations, not restricted source arrays or engine binaries.

Model-owned `prepare_search.py`, `refine_search.py` (where supported), `export_search.py` and native entry points supply the cases and standardized probes. Admin coordinates; `burnament_analytics.exploration` judges the diagnostic geometry. Later adaptive controls and failures are described in each model’s optimization guide. These do not enter `evidence/submissions.json` or the official scoreboard exports.
