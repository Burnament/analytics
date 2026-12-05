"""Reproducible, origin-constrained perimeter-area scaling; no engine execution."""
import argparse
import csv
import hashlib
import io
import json
import math
import random
from importlib.resources import files
from pathlib import Path
from statistics import fmean

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from shapely.geometry import shape
from firebench.exchange import digest, request_digest, verify_return

VERSION = '1.0.0'
HALF, TWO_THIRDS = 0.5, 2 / 3


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def validate_config(config):
    schema = json.loads(files('burnament_analytics').joinpath('schemas/scoring.schema.json').read_text())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(config)
    fingerprint(config)  # Reject NaN and infinity as well as schema errors.
    for key, field in [('models', 'model_id'), ('events', 'event_id')]:
        ids = [x[field] for x in config[key]]
        if len(ids) != len(set(ids)):
            raise ValueError(f'Duplicate {field}')
    window = config['window']
    if window['area_max_m2'] <= window['area_min_m2'] or window['time_max_s'] <= window['time_min_s']:
        raise ValueError('Window bounds must increase')
    if window['area_max_m2'] / window['area_min_m2'] < config['estimation']['min_area_ratio']:
        raise ValueError('Window cannot satisfy the minimum area range')
    if config['status'] == 'locked' and len(config['events']) < config['estimation']['min_independent_events']:
        raise ValueError('Locked campaign needs the minimum independent events')
    for event in config['events']:
        if event['snapshot_times_s'] != sorted(event['snapshot_times_s']):
            raise ValueError('Scheduled snapshot times must be sorted')
        if config['mode'] == 'tournament' and event['scenario_sha256'] == '0' * 64:
            raise ValueError('Tournament scenario hash cannot be a placeholder')


def origin_fit(x, y):
    """Least-squares y = sigma*x: the intercept is identically zero."""
    if len(x) != len(y) or not x or not all(math.isfinite(v) for v in [*x, *y]):
        raise ValueError('Regression requires finite paired log coordinates')
    denominator = math.fsum(v * v for v in x)
    if denominator <= 0:
        raise ValueError('Regression requires varying log area')
    sigma = math.fsum(a * b for a, b in zip(x, y)) / denominator
    return {'sigma': sigma, 'intercept': 0.0,
            'log_rmse': math.sqrt(fmean((b - sigma * a) ** 2 for a, b in zip(x, y)))}


def fit_run(rows, config):
    window, estimation = config['window'], config['estimation']
    retained = [r for r in rows if window['time_min_s'] <= r['time_s'] <= window['time_max_s']
                and window['area_min_m2'] * (1 - 1e-12) <= r['area_m2'] <= window['area_max_m2'] * (1 + 1e-12)]
    if len(retained) < estimation['min_snapshots']:
        raise ValueError('Insufficient snapshots in the fixed window')
    areas = [r['area_m2'] for r in retained]
    if max(areas) / min(areas) < estimation['min_area_ratio']:
        raise ValueError('Insufficient scaling range')
    gap = estimation['max_endpoint_gap_fraction']
    if (min(areas) > window['area_min_m2'] * (1 + gap)
            or max(areas) < window['area_max_m2'] * (1 - gap)):
        raise ValueError('Insufficient endpoint coverage of the common area window')
    anchor = retained[0]
    x = [math.log(r['area_m2'] / anchor['area_m2']) for r in retained]
    y = [math.log(r['perimeter_m'] / anchor['perimeter_m']) for r in retained]
    result = origin_fit(x, y)
    split = min(len(x) - 2, max(3, math.floor(len(x) * estimation['training_fraction'])))
    train = origin_fit(x[:split], y[:split])
    for label, slope in [('free', train['sigma']), ('half', HALF), ('two_thirds', TWO_THIRDS)]:
        result[f'validation_male_{label}'] = fmean(abs(b - slope * a) for a, b in zip(x[split:], y[split:]))
    result.update(training_sigma=train['sigma'], training_intercept=0.0,
                  anchor_area_m2=anchor['area_m2'], anchor_perimeter_m=anchor['perimeter_m'], anchor_time_s=anchor['time_s'],
                  snapshots=len(x), excluded_snapshots=len(rows) - len(x), area_ratio=max(areas) / min(areas),
                  training_snapshots=split, validation_snapshots=len(x) - split,
                  excess_perimeter_slope=result['sigma'] - HALF,
                  log_area_ratios=x, log_perimeter_ratios=y)
    return result


def load_run(entry, config, root, geometry_only=False):
    root = Path(root).resolve()
    bundle = (root / entry['bundle_path']).resolve()
    if not bundle.is_relative_to(root) or not bundle.is_dir():
        raise ValueError('Bundle must exist inside the evidence root')
    # Artifact files must also stay inside the selected bundle, including symlinks.
    for name in ['acceptance.json', 'receipt.json', 'manifest.json', 'perimeters.geojson', 'metrics.csv', 'qa.json']:
        if not (bundle / name).resolve().is_relative_to(bundle):
            raise ValueError('Bundle file escapes its directory')
    acceptance = json.loads((bundle / 'acceptance.json').read_text())
    receipt = json.loads((bundle / 'receipt.json').read_text())
    request = receipt['request']
    verify_return(request, bundle)
    expected = dict(request_id=request['request_id'], campaign_id=request['campaign_id'], purpose=request['purpose'],
                    request_sha256=request_digest(request), metrics_path='metrics.csv', receipt_path='receipt.json')
    if any(acceptance.get(k) != v for k, v in expected.items()):
        raise ValueError('Acceptance does not match verified request')
    manifest = json.loads((bundle / 'manifest.json').read_text())
    event = next(e for e in config['events'] if e['event_id'] == entry['event_id'])
    model = next(m for m in config['models'] if m['model_id'] == entry['model_id'])
    if (request['campaign_id'] != config['campaign_id'] or manifest['model_id'] != entry['model_id']
            or manifest['scenario_id'] != event['scenario_id'] or manifest['replicate'] != entry['replicate']
            or request['target_repository'] != model['repository']):
        raise ValueError('Run does not match its scheduled campaign cell')
    if config['mode'] == 'tournament':
        if request['purpose'] != 'tournament' or acceptance.get('eligible_for_analysis') is not True:
            raise ValueError('Run is not administration-accepted tournament evidence')
        if (manifest['model_id'] == 'synthetic' or manifest['git_commit'] == '0' * 40
                or request['target_commit'] == '0' * 40 or manifest['container_image'].endswith('0' * 64)
                or any(i['sha256'] == '0' * 64 for i in manifest['inputs'])):
            raise ValueError('Placeholder provenance is ineligible')
        rule_reference = json.loads(files('burnament_analytics').joinpath('tournament-rules-reference.json').read_text())
        acknowledged = manifest['parameters'].get('tournament', {})
        admitted = acceptance.get('tournament_rules', {})
        if (acknowledged.get('rules_sha256') != rule_reference['rules_sha256']
                or admitted.get('rules_sha256') != rule_reference['rules_sha256']
                or acknowledged.get('ruleset_id') != rule_reference['ruleset_id']
                or admitted.get('ruleset_id') != rule_reference['ruleset_id']
                or acknowledged.get('competition') not in ('scaling-half', 'scaling-two-thirds', 'historical', 'efficiency')
                or admitted.get('competition') != acknowledged.get('competition')
                or not isinstance(admitted.get('review_sha256'), str) or len(admitted['review_sha256']) != 64):
            raise ValueError('Missing or mismatched tournament rules acceptance')

    elif request['purpose'] != 'integration-test':
        raise ValueError('Demo mode requires integration-test evidence')
    if (manifest['measurement_crs']['code'] != event['measurement_epsg']
            or request['snapshot_times_s'] != event['snapshot_times_s']):
        raise ValueError('CRS or snapshot cadence differs from campaign')
    comparison = manifest['parameters'].get('comparison', {})
    if (comparison.get('event_id') != event['event_id']
            or comparison.get('scenario_sha256') != event['scenario_sha256']
            or comparison.get('measurement') != config['measurement']):
        raise ValueError('Scenario or measurement protocol differs from campaign')
    if comparison.get('boundary_clipped') is not False:
        raise ValueError('Clipped or undeclared domain boundary')
    collection = json.loads((bundle / 'perimeters.geojson').read_text())
    rows, previous = [], None
    for feature in sorted(collection['features'], key=lambda f: f['properties']['time_s']):
        geometry = shape(feature['geometry'])
        if previous is not None and previous.difference(geometry).area > 1e-8 * max(1, previous.area):
            raise ValueError('Footprints are not cumulative')
        polygons = list(geometry.geoms) if geometry.geom_type == 'MultiPolygon' else [geometry]
        exterior = math.fsum(p.exterior.length for p in polygons)
        holes = math.fsum(r.length for p in polygons for r in p.interiors)
        perimeter = exterior + holes if config['measurement']['perimeter_convention'] == 'total' else exterior
        rows.append(dict(time_s=feature['properties']['time_s'], area_m2=geometry.area, perimeter_m=perimeter))
        previous = geometry
    if geometry_only:
        return collection, manifest, dict(receipt_sha256=digest(bundle / 'receipt.json'),
                                          acceptance_sha256=digest(bundle / 'acceptance.json'))
    return fit_run(rows, config) | dict(run_id=manifest['run_id'], engine=manifest['execution']['engine'],
        worker_commit=request['target_commit'], receipt_sha256=digest(bundle / 'receipt.json'),
        acceptance_sha256=digest(bundle / 'acceptance.json'), manifest_sha256=digest(bundle / 'manifest.json'),
        geometry_sha256=digest(bundle / 'perimeters.geojson'))


def interval(draws, confidence):
    values = sorted(draws)
    def quantile(p):
        pos = p * (len(values) - 1)
        low, high = math.floor(pos), math.ceil(pos)
        return values[low] + (pos - low) * (values[high] - values[low])
    tail = (1 - confidence) / 2
    return [quantile(tail), quantile(1 - tail)]


def score(config, inventory, root):
    validate_config(config)
    if (set(inventory) != {'schema_version', 'submissions'} or inventory['schema_version'] != VERSION
            or not isinstance(inventory['submissions'], list)):
        raise ValueError('Unknown submissions inventory format')
    if inventory['submissions'] and config['status'] != 'locked':
        raise ValueError('Lock the reviewed protocol before scoring')
    models = {m['model_id']: m for m in config['models']}
    expected = {(m, e['event_id'], r) for m in models for e in config['events'] for r in e['replicates']}
    entries, paths = {}, set()
    for entry in inventory['submissions']:
        if (set(entry) != {'model_id', 'event_id', 'replicate', 'bundle_path'}
                or any(not isinstance(entry[k], str) for k in ['model_id', 'event_id', 'bundle_path'])
                or type(entry['replicate']) is not int):
            raise ValueError('Submission must identify one scheduled cell and a bundle path')
        key = entry['model_id'], entry['event_id'], entry['replicate']
        path = (Path(root) / entry['bundle_path']).resolve()
        if key not in expected or key in entries or path in paths:
            raise ValueError('Unscheduled, duplicate cell or reused evidence bundle')
        entries[key] = entry
        paths.add(path)
    fits, exclusions = [], []
    for key in sorted(expected):
        identity = dict(zip(['model_id', 'event_id', 'replicate'], key))
        if key not in entries:
            exclusions.append(identity | dict(kind='missing', reason='Not submitted'))
            continue
        try:
            fits.append(identity | load_run(entries[key], config, root))
        except (ValueError, TypeError, KeyError, OSError, ValidationError) as exc:
            exclusions.append(identity | dict(kind='rejected', reason=str(exc)))
    fields = ['sigma', 'log_rmse', 'validation_male_free', 'validation_male_half', 'validation_male_two_thirds']
    fit_map = {(f['model_id'], f['event_id'], f['replicate']): f for f in fits}
    event_scores = {}
    for mid in models:
        event_scores[mid] = {}
        for event in config['events']:
            runs = [fit_map.get((mid, event['event_id'], rep)) for rep in event['replicates']]
            if all(r is not None for r in runs):
                event_scores[mid][event['event_id']] = {k: fmean(r[k] for r in runs) for k in fields}
    ids = [e['event_id'] for e in config['events']]
    uncertainty = config['uncertainty']
    rng = random.Random(uncertainty['seed'])
    samples = [rng.choices(ids, k=len(ids)) for _ in range(uncertainty['resamples'])] if ids else []
    summaries, model_draws = [], {}
    for mid, model in models.items():
        events = event_scores[mid]
        complete = bool(ids) and len(events) == len(ids) and len(events) >= config['estimation']['min_independent_events']
        ranked = complete and config['status'] == 'locked'
        row = model | dict(status='ranked' if ranked else ('incomplete' if events else 'no-results'),
            complete_events=len(events), expected_events=len(ids), valid_runs=sum(f['model_id'] == mid for f in fits),
            expected_runs=sum(k[0] == mid for k in expected), sigma=None, sigma_ci=None, distance_half=None,
            distance_two_thirds=None, contains_half=None, contains_two_thirds=None, half_proximity_rank=None,
            two_thirds_proximity_rank=None,
            geometric_validation_rank=None, half_minus_two_thirds_loss=None, half_minus_two_thirds_loss_ci=None,
            excess_perimeter_slope=None, **{k: None for k in fields if k != 'sigma'})
        if events:
            row.update({k: fmean(e[k] for e in events.values()) for k in fields})
            row.update(distance_half=abs(row['sigma'] - HALF), distance_two_thirds=abs(row['sigma'] - TWO_THIRDS),
                       excess_perimeter_slope=row['sigma'] - HALF,
                       half_minus_two_thirds_loss=row['validation_male_half'] - row['validation_male_two_thirds'])
        if ranked:
            draws = [fmean(events[e]['sigma'] for e in sample) for sample in samples]
            model_draws[mid] = draws
            row['sigma_ci'] = interval(draws, uncertainty['confidence'])
            row['contains_half'] = row['sigma_ci'][0] - 1e-12 <= HALF <= row['sigma_ci'][1] + 1e-12
            row['contains_two_thirds'] = row['sigma_ci'][0] - 1e-12 <= TWO_THIRDS <= row['sigma_ci'][1] + 1e-12
            deltas = [fmean(events[e]['validation_male_half'] - events[e]['validation_male_two_thirds']
                            for e in sample) for sample in samples]
            row['half_minus_two_thirds_loss_ci'] = interval(deltas, uncertainty['confidence'])
        summaries.append(row)
    for field, rank in [('distance_half', 'half_proximity_rank'), ('distance_two_thirds', 'two_thirds_proximity_rank'),
                        ('validation_male_free', 'geometric_validation_rank')]:
        last, position = None, None
        for index, row in enumerate(sorted((r for r in summaries if r['status'] == 'ranked'),
                                           key=lambda r: (r[field], r['model_id'])), 1):
            if last is None or not math.isclose(row[field], last, abs_tol=1e-12, rel_tol=0):
                position = index
            row[rank], last = position, row[field]
    comparisons = []
    eligible = [r for r in summaries if r['status'] == 'ranked']
    for i, a in enumerate(eligible):
        for b in eligible[i + 1:]:
            differences = [x - y for x, y in zip(model_draws[a['model_id']], model_draws[b['model_id']])]
            comparisons.append(dict(model_a=a['model_id'], model_b=b['model_id'], sigma_a_minus_b=a['sigma'] - b['sigma'],
                                    paired_event_ci=interval(differences, uncertainty['confidence'])))
    implementation = hashlib.sha256(Path(__file__).read_bytes() + Path(__file__).with_name('publication.py').read_bytes()).hexdigest()
    report = dict(schema_version=VERSION, analysis='anchored-log-ols-through-origin', intercept=0.0,
                campaign_id=config['campaign_id'], mode=config['mode'], protocol_status=config['status'], protocol=config,
                protocol_sha256=fingerprint(config), inventory_sha256=fingerprint(inventory), implementation_sha256=implementation,
                models=summaries, run_fits=fits, exclusions=exclusions, paired_comparisons=comparisons)
    from .publication import loglog_svg
    report['loglog_svg'] = loglog_svg(report)
    return report


def csv_text(rows, columns):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=columns, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items() if k in columns})
    return out.getvalue()


def artifacts(report):
    from .publication import markdown, exponent_svg, loglog_svg
    return {'report.json': json.dumps(report, indent=2, allow_nan=False) + '\n',
            'leaderboard.csv': csv_text(report['models'], ['model_id', 'status', 'half_proximity_rank', 'two_thirds_proximity_rank', 'geometric_validation_rank',
                'sigma', 'sigma_ci', 'distance_half', 'distance_two_thirds', 'contains_half', 'contains_two_thirds',
                'complete_events', 'expected_events', 'valid_runs', 'expected_runs', 'validation_male_free',
                'validation_male_half', 'validation_male_two_thirds', 'half_minus_two_thirds_loss', 'half_minus_two_thirds_loss_ci']),
            'run-fits.csv': csv_text(report['run_fits'], ['model_id', 'event_id', 'replicate', 'run_id', 'sigma', 'intercept',
                'training_intercept', 'anchor_time_s', 'anchor_area_m2', 'anchor_perimeter_m', 'area_ratio', 'snapshots',
                'training_sigma', 'validation_male_free', 'validation_male_half', 'validation_male_two_thirds',
                'receipt_sha256', 'acceptance_sha256', 'manifest_sha256', 'geometry_sha256']),
            'exclusions.csv': csv_text(report['exclusions'], ['model_id', 'event_id', 'replicate', 'kind', 'reason']),
            'comparisons.csv': csv_text(report['paired_comparisons'], ['model_a', 'model_b', 'sigma_a_minus_b', 'paired_event_ci']),
            'exponents.svg': exponent_svg(report), 'loglog.svg': loglog_svg(report), 'leaderboard.md': markdown(report)}


def write_report(report, output):
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh score output directory')
    content = artifacts(report)
    output.mkdir(parents=True)
    for name, text in content.items():
        (output / name).write_text(text)


def publish(report, docs, check=False):
    if report['mode'] != 'tournament':
        raise ValueError('Demo scores cannot replace the public tournament leaderboard')
    docs = Path(docs)
    if not (docs / 'index.md').is_file():
        raise ValueError('Publication requires existing documentation')
    for name, text in artifacts(report).items():
        path = docs / ('leaderboard.md' if name == 'leaderboard.md' else 'scores/' + name)
        if check:
            if not path.is_file() or path.read_text() != text:
                raise ValueError(f'Stale leaderboard artifact: {path}')
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ['build', 'publish', 'check-site']:
        command = sub.add_parser(name)
        command.add_argument('--config', default='config/scoring.json')
        command.add_argument('--submissions', default='evidence/submissions.json')
        command.add_argument('--root', default='.')
        command.add_argument('--output', required=True) if name == 'build' else command.add_argument('--docs', default='docs')
    demo = sub.add_parser('demo')
    demo.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    if args.command == 'demo':
        from .demo import generate_demo
        generate_demo(Path(args.output))
        return
    report = score(json.loads(Path(args.config).read_text()), json.loads(Path(args.submissions).read_text()), Path(args.root))
    if args.command == 'build':
        write_report(report, args.output)
    else:
        publish(report, args.docs, check=args.command == 'check-site')
    print(json.dumps(dict(campaign=report['campaign_id'], ranked_models=sum(r['status'] == 'ranked' for r in report['models']),
                          usable_runs=len(report['run_fits']), missing_or_rejected=len(report['exclusions']))))


if __name__ == '__main__':
    main()
