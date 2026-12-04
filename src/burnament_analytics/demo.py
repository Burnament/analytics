"""Deterministic geometry controls, never named simulator evidence."""
import json
import math
from pathlib import Path
from firebench.exchange import execute, request_digest
from .scoring import HALF, TWO_THIRDS, fingerprint, score, write_report


def generate_demo(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh control directory')
    times = [t * 60 for t in range(16)]
    measurement = dict(resolution_m=1, perimeter_convention='total', operator_id='analytic-polygons-v1',
                       simplification_tolerance_m=0, minimum_patch_area_m2=0)
    models = [dict(model_id=mid, name=name, repository='Burnament/' + mid, website='https://burnament.github.io/analytics/scoring/')
              for mid, name in [('control-square', 'Expanding squares'), ('control-rectangle', 'Elongating rectangles')]]
    events = [dict(event_id=f'control-{i}', scenario_id='known-shape-growth', scenario_sha256=fingerprint({'control': i}),
                   replicates=[0, 1], measurement_epsg=32613, snapshot_times_s=times) for i in range(3)]
    config = dict(schema_version='1.0.0', campaign_id='geometry-controls', status='locked', mode='demo',
        title='Geometry controls, not simulator results', models=models, events=events, measurement=measurement,
        window=dict(time_min_s=0, time_max_s=1000, area_min_m2=10000, area_max_m2=1e7),
        estimation=dict(method='anchored-log-ols-through-origin', anchor='first-retained-snapshot', min_snapshots=6,
                        min_area_ratio=10, training_fraction=0.6, min_independent_events=3, max_endpoint_gap_fraction=0.2),
        uncertainty=dict(method='paired-event-percentile-bootstrap', resamples=500, confidence=0.95, seed=42),
        references=[HALF, TWO_THIRDS])
    inventory = dict(schema_version='1.0.0', submissions=[])
    crs = dict(authority='EPSG', code=32613, units='metre', kind='projected')
    for model in models:
        for event in events:
            for rep in event['replicates']:
                run_id = f"{model['model_id']}-{event['event_id']}-{rep}"
                source = output / 'source' / run_id
                source.mkdir(parents=True)
                features = []
                for t, time in enumerate(times):
                    area = 10000 * 10 ** (t / 5)
                    if model['model_id'] == 'control-square':
                        width = height = math.sqrt(area)
                    else:
                        semi = 400 * (area / 10000) ** TWO_THIRDS
                        width = (semi + math.sqrt(semi * semi - 4 * area)) / 2
                        height = area / width
                    features.append(dict(type='Feature', properties=dict(time_s=time), geometry=dict(type='Polygon',
                        coordinates=[[[0, 0], [width, 0], [width, height], [0, height], [0, 0]]])))
                manifest = dict(schema_version='1.0.0', run_id=run_id, model_id=model['model_id'], scenario_id=event['scenario_id'],
                    replicate=rep, seed=rep, created_at='2026-12-04T00:00:00Z', git_commit='0' * 40,
                    container_image='example.invalid/control@sha256:' + '0' * 64, measurement_crs=crs,
                    parameters=dict(comparison=dict(event_id=event['event_id'], scenario_sha256=event['scenario_sha256'],
                                                    measurement=measurement, boundary_clipped=False)),
                    execution=dict(engine='procedural geometry; no simulator', hardware='none'),
                    inputs=[dict(id='control', uri='urn:burnament:geometry-control', sha256='0' * 64, format='procedural polygons',
                                 license='CC0-1.0', citation='Burnament known-shape control; no wildfire observations')])
                request = dict(schema_version='1.0.0', request_id=run_id, campaign_id=config['campaign_id'], run_id=run_id,
                    model_id=model['model_id'], scenario_id=event['scenario_id'], target_repository=model['repository'],
                    target_ref='main', target_commit='0' * 40, action='normalize', purpose='integration-test',
                    manifest_path='run.json', perimeters_path='perimeters.geojson', snapshot_times_s=times)
                (source / 'run.json').write_text(json.dumps(manifest))
                (source / 'perimeters.geojson').write_text(json.dumps(dict(type='FeatureCollection', coordinate_reference_system=crs, features=features)))
                bundle = output / 'bundles' / run_id
                execute(request, source, bundle, model['repository'], request['target_commit'])
                # A clearly marked integration fixture in the admin acceptance format.
                acceptance = dict(request_id=run_id, campaign_id=config['campaign_id'], purpose='integration-test',
                    eligible_for_analysis=False, transport=dict(kind='geometry-control; not administrator review'),
                    request_sha256=request_digest(request), metrics_path='metrics.csv', receipt_path='receipt.json')
                (bundle / 'acceptance.json').write_text(json.dumps(acceptance))
                inventory['submissions'].append(dict(model_id=model['model_id'], event_id=event['event_id'],
                    replicate=rep, bundle_path=str(bundle.relative_to(output))))
    (output / 'config.json').write_text(json.dumps(config, indent=2) + '\n')
    (output / 'submissions.json').write_text(json.dumps(inventory, indent=2) + '\n')
    report = score(config, inventory, output)
    write_report(report, output / 'scores')
    for row in report['models']:
        expected = HALF if row['model_id'] == 'control-square' else TWO_THIRDS
        if row['status'] != 'ranked' or not math.isclose(row['sigma'], expected, abs_tol=1e-12):
            raise ValueError('Known-shape control did not recover the designed exponent')
    return report
