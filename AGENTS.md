# AGENTS.md

## Core Operating Contract
- Treat this repository as the source of truth.
- Treat the website as a rendered view of repository state.
- Prefer small, additive, traceable edits.
- Keep documentation synchronized with code and project structure.
- Keep the repository minimalist by default.

## Default Workflow
- Inspect repository structure before editing.
- Make the smallest diff that solves the request.
- Update related docs when behavior, workflows, or outputs change.
- Update changelog, dev log, or equivalent history files for meaningful changes.
- Preserve existing structure and historical context.
- Do not perform destructive rewrites unless explicitly requested.

## Documentation and Website Policy
- Treat `docs/` as project-level documentation and website source.
- Update docs whenever code, workflows, or outputs change.
- Amend existing docs when possible; do not replace whole files without need.
- Preserve navigation, readability, and consistency in website changes.
- Keep default website behavior clean and minimal unless the user asks for more expressive design.

## Testing Policy
- Assume `tests/` may exist before a full testing framework is defined.
- Do not invent domain-specific tests when expected behavior is unclear.
- Add the smallest meaningful tests when behavior is known.
- Prefer early-stage checks such as smoke tests, import tests, CLI tests, schema checks, or example-based checks.
- If tests are deferred, document the gap; do not imply coverage that does not exist.

## Package and Structure Separation Policy
- Keep website structure and package structure clearly separated.
- Do not automatically repurpose `docs/` for package-native docs or build artifacts.
- For Python packaging requests, prefer standard Python layout, typically `src/`.
- For R packaging requests, follow standard R conventions (`R/`, `man/`, `DESCRIPTION`, `NAMESPACE`, optional `vignettes/`).
- For other ecosystems, follow ecosystem conventions.
- If structural conflicts arise, choose a durable long-term structure and document the decision.

## Data Discovery and Data Use Policy
- Prefer open and FAIR data when possible.
- Prefer streaming or lazy-access workflows over bulk downloads when feasible.
- Use standards-based discovery systems (for example STAC) when relevant.
- When relevant, consider streaming-friendly tooling such as xarray, zarr, GDAL, rasterio, pystac-client, stackstac, gdalcubes, terra, stars, cubo, or equivalent tools.
- When introducing data, document source, access method, format, license, and citation requirements.
- Do not silently ingest external data into the project.

## Data Sovereignty and Intellectual Property Policy
- Consider licensing, copyright, privacy, Indigenous data sovereignty, and related restrictions for all data and content.
- If rights or permissions are unclear, document uncertainty and avoid assuming open reuse.

## Design and Usability Policy
- Keep the website simple, readable, and easy to extend by default.
- When design improvements are requested, prioritize system-level improvements (layout, spacing, typography, hierarchy, navigation, consistency).
- Do not use scattered one-off styling hacks.
- If direct site inspection is possible, verify readability, navigation, link integrity, and that docs still reflect repository state.

## Decision Logging
- Reflect meaningful structural, architectural, documentation, data-source, or design decisions in changelog, dev log, roadmap, or equivalent history files when appropriate.


## Burnament agent readiness
- Repository role: Scaling estimation, evaluation, uncertainty and reproducible exports from admin-accepted evidence. Do not dispatch model workers or present synthetic controls as model scores.
- Organization front door and agent map: https://burnament.github.io/public_dashboard/agents/
- Canonical local agent instructions are in this `AGENTS.md`; `agent.md` is a discovery pointer.
- Before changing files, inspect repository status, this guide, local docs and existing prompt logs.
- Preserve user changes and repository history. Do not force-push, reset, silently overwrite results or invent execution evidence.
- Add a structured, sanitized record to `PROMPT_LOG.jsonl` for substantive AI work. Include the task summary, actual affected paths, validation, outcome and human-review state.
- Log prompt summaries, not verbatim private conversations. Exclude credentials, personal information, unpublished manuscript text and restricted inputs. Do not guess the model name, tokens, costs, time savings or scientific effect.
- Keep prompt logs append-only. Record corrections as new entries referencing the prior entry in the summary; never rewrite history to imply a different outcome.
- Mark tests and human review accurately. A passing software check does not establish fire-model accuracy or human approval.
- Shared CI/CD definitions live in Burnament/administration-. Model/scoring/public-site source remains owned here. Changes to shared contracts require administration review.
- Follow `docs/agents.md` for handoff and prompt-log format; use repository-relative artifact paths and UTC timestamps.

## Tournament rules discovery
- Before preparing benchmark submissions, read `docs/tournament-rules.md` and `config/tournament-rules.json`, then the linked authoritative administration rulebook. Check the campaign-pinned rules digest. Proposed rules and native smoke tests do not confer ranking eligibility.
