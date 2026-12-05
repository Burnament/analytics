"""Exact-time historical polygon evaluation from administration-accepted bundles."""
import argparse
import json
import math
import random
from pathlib import Path
from statistics import fmean

from jsonschema import ValidationError
from pyproj import CRS
from shapely.geometry import shape

from .scoring import fingerprint, interval, load_run, validate_config
from firebench.exchange import digest


def sequence(collection):
    """Require explicit projected CRS and ordered, positive cumulative polygons."""
    crs = CRS.from_epsg(collection['coordinate_reference_system']['code'])
    if not crs.is_projected or any(a.unit_name != 'metre' for a in crs.axis_info):
        raise ValueError('Historical geometry requires a projected metre CRS')
    rows = {}
    previous_time, previous = -math.inf, None
    for feature in collection['features']:
        t = feature['properties']['time_s']
        g = shape(feature['geometry'])
        if (type(t) not in (int, float) or not math.isfinite(t) or t <= previous_time
                or g.geom_type not in ('Polygon', 'MultiPolygon') or not g.is_valid
                or g.is_empty or not math.isfinite(g.area) or g.area <= 0):
            raise ValueError('Invalid or unordered historical snapshot')
        if previous is not None and previous.difference(g).area > 1e-8 * max(1, previous.area):
            raise ValueError('Historical footprints must be cumulative')
        rows[t] = g
        previous_time, previous = t, g
    if not rows:
        raise ValueError('Empty historical sequence')
    return crs, rows


def compare(predicted, observed, times):
    """No temporal interpolation; first scheduled time is the information cutoff."""
    if (len(times) < 3 or times != sorted(set(times))
            or len(set(b - a for a, b in zip(times, times[1:]))) != 1):
        raise ValueError('Need cutoff plus two contiguous equally spaced future times')
    if any(t not in predicted or t not in observed for t in times):
        raise ValueError('Missing exact scheduled snapshot; gaps are not zero growth')
    obs, pred = [observed[t] for t in times], [predicted[t] for t in times]
    future = list(zip(pred[1:], obs[1:]))
    area_error = fmean(abs(p.area - o.area) / o.area for p, o in future)
    persistence = fmean(abs(obs[0].area - o.area) / o.area for o in obs[1:])
    growth = obs[-1].area - obs[0].area
    return dict(mean_iou=fmean(p.intersection(o).area / p.union(o).area for p, o in future),
                mean_relative_area_error=area_error,
                persistence_relative_area_error=persistence,
                area_skill_vs_persistence=1 - area_error / persistence if persistence else None,
                normalized_increment_error=(sum(abs((pred[i].area - pred[i-1].area)
                    - (obs[i].area - obs[i-1].area)) for i in range(1, len(times))) / growth) if growth else None,
                developmental_area_error=fmean(abs(p.area / pred[-1].area - o.area / obs[-1].area)
                                                for p, o in zip(pred, obs)),
                evaluated_snapshots=len(times) - 1)


METRICS = ['mean_iou', 'mean_relative_area_error', 'persistence_relative_area_error',
           'area_skill_vs_persistence', 'normalized_increment_error', 'developmental_area_error']


def evaluate(config, inventory, protocol, root):
    # Reuse the campaign/inventory checks. Geometry-only admission below deliberately
    # does not require a historical fire to span the scaling track's area window.
    validate_config(config)
    if config['mode'] != 'tournament':
        raise ValueError('Historical publication requires tournament mode')
    root = Path(root).resolve()
    if (set(protocol) != {'schema_version', 'status', 'campaign_id', 'events'}
            or protocol['schema_version'] != '1.0.0' or protocol['status'] not in ('draft', 'locked')
            or protocol['campaign_id'] != config['campaign_id'] or not isinstance(protocol['events'], list)):
        raise ValueError('Invalid historical protocol')
    events = {e['event_id']: e for e in protocol['events']}
    scheduled = {e['event_id']: e for e in config['events']}
    if len(events) != len(protocol['events']) or not set(events) <= set(scheduled):
        raise ValueError('Duplicate or unscheduled historical event')
    if (protocol['status'] == 'locked' and (config['status'] != 'locked'
            or len(events) < config['estimation']['min_independent_events'])):
        raise ValueError('Lock a sufficient shared cohort before historical scoring')
    if (set(inventory) != {'schema_version', 'submissions'}
            or inventory.get('schema_version') != '1.0.0' or not isinstance(inventory.get('submissions'), list)):
        raise ValueError('Invalid historical inventory')
    if inventory['submissions'] and (protocol['status'] != 'locked' or config['mode'] != 'tournament'):
        raise ValueError('Historical evidence requires a locked tournament')
    allowed = {(m['model_id'], e['event_id'], r) for m in config['models']
               for e in config['events'] for r in e['replicates']}
    entries, paths = {}, set()
    for entry in inventory['submissions']:
        if set(entry) != {'model_id', 'event_id', 'replicate', 'bundle_path'} or type(entry['replicate']) is not int:
            raise ValueError('Invalid submission cell')
        key = entry['model_id'], entry['event_id'], entry['replicate']
        path = (root / entry['bundle_path']).resolve()
        if key not in allowed or key in entries or path in paths:
            raise ValueError('Unscheduled, duplicate cell or reused evidence')
        entries[key], _ = entry, paths.add(path)
    references = {}
    for eid, event in events.items():
        if set(event) != {'event_id', 'observations_path', 'observations_sha256', 'source', 'license',
                          'citation', 'review_status', 'times_s', 'forcing_regime'}:
            raise ValueError('Historical reference metadata is incomplete')
        if event['review_status'] != 'approved' or any(not event[k] for k in ['source', 'license', 'citation']):
            raise ValueError('Historical sources need explicit scientific/rights review')
        if event['forcing_regime'] not in ('observed-weather-hindcast', 'forecast-weather'):
            raise ValueError('Unknown forcing regime')
        path = (root / event['observations_path']).resolve()
        if not path.is_relative_to(root) or digest(path) != event['observations_sha256']:
            raise ValueError('Observation path or hash mismatch')
        crs, rows = sequence(json.loads(path.read_text()))
        if crs != CRS.from_epsg(scheduled[eid]['measurement_epsg']):
            raise ValueError('Observation measurement CRS mismatch')
        if any(t not in scheduled[eid]['snapshot_times_s'] for t in event['times_s']):
            raise ValueError('Observation schedule differs from campaign')
        compare(rows, rows, event['times_s'])  # Validate schedule even with no submissions.
        references[eid] = crs, rows
    fits, exclusions = [], []
    for mid, eid, rep in sorted(k for k in allowed if k[1] in events):
        identity = dict(model_id=mid, event_id=eid, replicate=rep)
        entry = entries.get((mid, eid, rep))
        if entry is None:
            exclusions.append(identity | dict(kind='missing', reason='Not submitted'))
            continue
        try:
            collection, manifest, hashes = load_run(entry, config, root, geometry_only=True)
            crs, predicted = sequence(collection)
            event = events[eid]
            declaration = manifest['parameters'].get('historical', {})
            required = dict(observations_sha256=event['observations_sha256'],
                            cutoff_time_s=event['times_s'][0], forcing_regime=event['forcing_regime'])
            if declaration != required or crs != references[eid][0]:
                raise ValueError('Historical cutoff, forcing, reference or CRS mismatch')
            fits.append(identity | compare(predicted, references[eid][1], event['times_s'])
                        | hashes | dict(engine_commit=manifest['git_commit'], **required))
        except (ValueError, KeyError, TypeError, OSError, ValidationError) as exc:
            exclusions.append(identity | dict(kind='rejected', reason=str(exc)))
    summaries, event_scores = [], {}
    for model in config['models']:
        by_event = {}
        for eid in events:
            runs = [f for f in fits if f['model_id'] == model['model_id'] and f['event_id'] == eid]
            if len(runs) == len(scheduled[eid]['replicates']):
                by_event[eid] = {k: fmean(r[k] for r in runs) if all(r[k] is not None for r in runs) else None for k in METRICS}
        complete = bool(events) and len(by_event) == len(events) and protocol['status'] == 'locked'
        if complete:
            event_scores[model['model_id']] = by_event
        row = dict(model_id=model['model_id'], name=model['name'], status='complete' if complete else 'incomplete',
                   complete_events=len(by_event), expected_events=len(events), valid_runs=sum(f['model_id'] == model['model_id'] for f in fits))
        row['metrics'] = {k: fmean(e[k] for e in by_event.values()) if by_event and all(e[k] is not None for e in by_event.values()) else None for k in METRICS}
        row['intervals'] = {k: None for k in METRICS}
        if complete:
            rng = random.Random(config['uncertainty']['seed'])
            draws = [rng.choices(sorted(events), k=len(events)) for _ in range(config['uncertainty']['resamples'])]
            row['intervals'] = {k: interval([fmean(by_event[e][k] for e in sample) for sample in draws],
                                config['uncertainty']['confidence']) if row['metrics'][k] is not None else None for k in METRICS}
        summaries.append(row)
    paired = []
    ids = sorted(event_scores)
    rng = random.Random(config['uncertainty']['seed'])
    samples = [rng.choices(sorted(events), k=len(events)) for _ in range(config['uncertainty']['resamples'])] if ids else []
    for i, a in enumerate(ids):
        for b in ids[i+1:]:
            differences = {k: {e: event_scores[a][e][k] - event_scores[b][e][k] for e in events}
                           for k in METRICS if all(event_scores[m][e][k] is not None for m in (a, b) for e in events)}
            paired.append(dict(model_a=a, model_b=b, difference='a-minus-b',
                metrics={k: dict(mean=fmean(values.values()), event_ci=interval(
                    [fmean(values[e] for e in sample) for sample in samples], config['uncertainty']['confidence']))
                    for k, values in differences.items()}))
    return dict(schema_version='1.0.0', analysis='historical-exact-time-v1', mode='tournament',
                campaign_id=config['campaign_id'], protocol_status=protocol['status'],
                protocol=protocol, protocol_sha256=fingerprint(protocol),
                scaling_protocol_sha256=fingerprint(config), inventory_sha256=fingerprint(inventory),
                implementation_sha256=digest(Path(__file__)), admission_implementation_sha256=digest(Path(__file__).with_name('scoring.py')),
                models=summaries, run_metrics=fits, paired_comparisons=paired,
                exclusions=exclusions, extensions=dict(vase='normalized-area diagnostic', embeddings='planned'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    parser.add_argument('--output', default='docs/scores/historical.json')
    args = parser.parse_args(argv)
    root = Path(args.root)
    read = lambda path: json.loads((root / path).read_text())
    report = evaluate(read('config/scoring.json'), read('evidence/submissions.json'), read('config/historical.json'), root)
    output = root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
