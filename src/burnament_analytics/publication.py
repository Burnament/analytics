"""Static evidence views for the analytics website."""
from html import escape


def fmt(value):
    return '—' if value is None else f'{value:.4f}'


def markdown(report):
    confidence = report['protocol']['uncertainty']['confidence'] * 100
    ranked = sum(r['status'] == 'ranked' for r in report['models'])
    missing = sum(e['kind'] == 'missing' for e in report['exclusions'])
    rejected = sum(e['kind'] == 'rejected' for e in report['exclusions'])
    lines = ['# Technical evaluation record', '',
        '[Public leaderboard](https://burnament.github.io/public_dashboard/leaderboard/). This is the underlying technical record. The exponent **σ**',
        'is estimated within runs, then averaged over matched independent events.',
        '**½** is the smooth-shape reference; **⅔** is a contrasting hypothesis.', '',
        '[Scoring method](scoring.md){ .md-button }',
        '[Model websites](models.md){ .md-button }', '',
        f"**Campaign:** `{report['campaign_id']}` · **Protocol:** {report['protocol_status']} · **Ranked:** {ranked}/{len(report['models'])}", '',
        f"**Usable runs:** {len(report['run_fits'])} · **Missing scheduled runs:** {missing} · **Rejected:** {rejected}", '']
    if not ranked:
        lines += ['!!! info "Awaiting verified model evidence"',
            '    No model has a complete eligible campaign. Dashes mean no estimate, never zero.',
            '    No synthetic controls or literature summaries are entered as model results.',
            '    The draft protocol must be reviewed and locked before submissions are scored.', '']
    lines += ['## Exponents and reference proximity', '',
        'Proximity rank orders **|σ − ½|** from low to high. It measures closeness to',
        'the reference, **not accuracy or model quality**. Only complete campaigns are ranked.', '',
        '![Model exponents and event-bootstrap intervals against one-half and two-thirds references.](scores/exponents.svg)', '',
        f'| Rank | Model website | σ | {confidence:g}% event interval | Distance to ½ | Distance to ⅔ | Events | Status |',
        '| ---: | --- | ---: | --- | ---: | ---: | ---: | --- |']
    ordered = sorted(report['models'], key=lambda r: (r['half_proximity_rank'] is None, r['half_proximity_rank'] or 0, r['name']))
    for r in ordered:
        ci = '—' if r['sigma_ci'] is None else ' to '.join(fmt(x) for x in r['sigma_ci'])
        label = escape(r['name']).replace('|', '&#124;')
        lines.append(f"| {r['half_proximity_rank'] or '—'} | [{label}]({r['website']}) | {fmt(r['sigma'])} | {ci} | {fmt(r['distance_half'])} | {fmt(r['distance_two_thirds'])} | {r['complete_events']}/{r['expected_events']} | {r['status']} |")
    lines += ['', 'Intervals containing ½ are not equivalence tests or proof of a universal',
        'exponent. Incomplete models can show descriptive estimates but receive no rank',
        'or confidence interval. Synthetic controls remain separate from this table.', '',
        '## Conditional geometric prediction', '',
        'Scores predict perimeter **given area**, on the final chronological portion of',
        'each retained trajectory. This is not a future-area forecast. All candidate',
        'lines share the training anchor and zero intercept. Lower mean absolute log',
        'error (MALE) is better; negative Δ favors ½ over ⅔.', '',
        '| Fit rank | Model | Free-slope MALE | Fixed ½ MALE | Fixed ⅔ MALE | Δ = ½ − ⅔ |',
        '| ---: | --- | ---: | ---: | ---: | ---: |']
    for r in sorted(report['models'], key=lambda r: (r['geometric_validation_rank'] is None, r['geometric_validation_rank'] or 0, r['name'])):
        lines.append(f"| {r['geometric_validation_rank'] or '—'} | {escape(r['name'])} | {fmt(r['validation_male_free'])} | {fmt(r['validation_male_half'])} | {fmt(r['validation_male_two_thirds'])} | {fmt(r['half_minus_two_thirds_loss'])} |")
    lines += ['', '## Origin constraint', '',
        '**Every regression passes through (0, 0):** `log(P/P₀) = σ log(A/A₀)`.',
        'The first retained snapshot defines `A₀` and `P₀`. The intercept is exactly',
        '**0**, including training fits. Dimensionless ratios preserve the slope when',
        'units change. This anchored estimand differs from a free-intercept slope.', '',
        'Replicates receive equal weight within events; complete independent events then',
        'receive equal weight. Percentile intervals resample whole events, keeping',
        'trajectories and replicates together. They reflect event variation conditional',
        'on the mapping and anchor assumptions, not propagated measurement uncertainty.', '',
        '## Download the score record', '',
        '- [Model scores (CSV)](scores/leaderboard.csv)',
        '- [Run fits, anchors, zero intercepts and evidence hashes (CSV)](scores/run-fits.csv)',
        '- [Missing and rejected cells (CSV)](scores/exclusions.csv)',
        '- [Paired model differences (CSV)](scores/comparisons.csv)',
        '- [Full protocol, fits, intervals and provenance (JSON)](scores/report.json)', '',
        f"Protocol fingerprint: `{report['protocol_sha256']}`.", '',
        'Generated from repository evidence by `burnament-score publish`. Administration',
        'owns run acceptance and quality review; analytics owns this derived score record.',
        '[Scoring and reproduction guide](scoring.md) · [Administration hub](https://burnament.github.io/administration-/)', '']
    return '\n'.join(lines)


def exponent_svg(report):
    rows = report['models']
    values = [v for r in rows for v in ([r['sigma']] + (r['sigma_ci'] or [])) if v is not None]
    low, high = min([0.35] + values) - 0.02, max([0.8] + values) + 0.02
    height = 100 + 42 * len(rows)
    x = lambda v: 190 + (v - low) / (high - low) * 550
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Anchored perimeter-area exponents</title>',
        '<desc id="desc">Points and event-bootstrap intervals; missing results have no point. Dashed lines mark one half and two thirds.</desc>',
        f'<rect width="820" height="{height}" fill="#f5f7f7"/>',
        '<g font-family="system-ui,sans-serif" font-size="14" fill="#182c31">']
    for value, label, color in [(0.5, '½ smooth reference', '#a7351e'), (2 / 3, '⅔ alternative', '#286b83')]:
        parts += [f'<path d="M {x(value):.2f} 45 V {height-30}" stroke="{color}" stroke-dasharray="5 5"/>',
                  f'<text x="{x(value):.2f}" y="25" text-anchor="middle">{label}</text>']
    for index, r in enumerate(rows):
        y = 65 + 42 * index
        parts.append(f'<text x="12" y="{y+5}">{escape(r["name"])}</text>')
        if r['sigma'] is None:
            parts.append(f'<text x="190" y="{y+5}" fill="#67777b">Awaiting verified runs</text>')
        else:
            if r['sigma_ci']:
                a, b = map(x, r['sigma_ci'])
                parts.append(f'<path d="M {a:.2f} {y} H {b:.2f}" stroke="#182c31" stroke-width="3"/>')
            parts += [f'<circle cx="{x(r["sigma"]):.2f}" cy="{y}" r="5" fill="#a7351e"/>',
                      f'<text x="750" y="{y+5}">{r["sigma"]:.3f}</text>']
    return '\n'.join(parts + ['</g></svg>', ''])
