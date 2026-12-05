import json
from pathlib import Path

import pytest
from shapely.geometry import box, mapping
from burnament_analytics import historical as h
from burnament_analytics import scoring as s
from burnament_analytics.demo import generate_demo


def collection(areas=(1, 4, 9)):
    return dict(coordinate_reference_system=dict(code=32613), features=[
        dict(properties=dict(time_s=i), geometry=mapping(box(0, 0, a**0.5, a**0.5))) for i, a in enumerate(areas)])


def test_exact_sequence_and_persistence():
    _, observed = h.sequence(collection())
    exact = h.compare(observed, observed, [0, 1, 2])
    assert exact['mean_iou'] == exact['area_skill_vs_persistence'] == 1
    assert exact['normalized_increment_error'] == exact['developmental_area_error'] == 0
    persistence = {t: observed[0] for t in observed}
    assert h.compare(persistence, observed, [0, 1, 2])['area_skill_vs_persistence'] == 0
    _, stationary = h.sequence(collection((1, 1, 1)))
    result = h.compare(stationary, stationary, [0, 1, 2])
    assert result['area_skill_vs_persistence'] is result['normalized_increment_error'] is None


@pytest.mark.parametrize('kind', ['crs', 'empty', 'time', 'geometry', 'shrink', 'nan', 'duplicate'])
def test_bad_sequences(kind):
    c = collection()
    if kind == 'crs': c['coordinate_reference_system']['code'] = 4326
    elif kind == 'empty': c['features'] = []
    elif kind == 'time': c['features'][0]['properties']['time_s'] = 'zero'
    elif kind == 'geometry': c['features'][0]['geometry'] = mapping(box(0, 0, 0, 0))
    elif kind == 'shrink': c = collection((4, 1, 9))
    elif kind == 'nan': c['features'][0]['properties']['time_s'] = float('nan')
    else: c['features'][1]['properties']['time_s'] = 0
    with pytest.raises(ValueError): h.sequence(c)


@pytest.mark.parametrize('times', [[0, 1], [0, 1, 3], [0, 0, 1], [0, 2, 4]])
def test_schedule_gaps(times):
    _, rows = h.sequence(collection())
    with pytest.raises(ValueError): h.compare(rows, rows, times)


@pytest.fixture
def cohort(tmp_path, monkeypatch):
    # Synthetic admission stub only; real acceptance checks live in test_scoring.
    config = json.loads((Path(__file__).parents[1] / 'config/scoring.json').read_text())
    config.update(status='locked', models=config['models'][:1])
    config['events'] = [dict(event_id=f'e{i}', scenario_id=f's{i}', scenario_sha256='1'*64,
        measurement_epsg=32613, snapshot_times_s=[0, 1, 2, 3, 4, 5], replicates=[0, 1]) for i in range(3)]
    protocol = dict(schema_version='1.0.0', status='locked', campaign_id=config['campaign_id'], events=[])
    inv = dict(schema_version='1.0.0', submissions=[])
    c = collection()
    for e in config['events']:
        path = tmp_path / (e['event_id'] + '.json'); path.write_text(json.dumps(c))
        protocol['events'].append(dict(event_id=e['event_id'], observations_path=path.name,
            observations_sha256=h.digest(path), source='synthetic control', license='CC0-1.0',
            citation='software test only', review_status='approved', times_s=[0, 1, 2], forcing_regime='observed-weather-hindcast'))
        for rep in e['replicates']:
            inv['submissions'].append(dict(model_id='elmfire', event_id=e['event_id'], replicate=rep, bundle_path=f'b-{e["event_id"]}-{rep}'))
    def admission(entry, config, root, geometry_only=False):
        e = next(e for e in protocol['events'] if e['event_id'] == entry['event_id'])
        return c, dict(git_commit='1'*40, parameters=dict(historical=dict(
            observations_sha256=e['observations_sha256'], cutoff_time_s=0, forcing_regime=e['forcing_regime']))), {}
    monkeypatch.setattr(h, 'load_run', admission)
    return config, inv, protocol, tmp_path


def test_equal_event_summary_and_missing(cohort):
    report = h.evaluate(*cohort)
    assert report['models'][0]['status'] == 'complete'
    assert report['models'][0]['intervals']['mean_iou'] == [1, 1]
    assert len(report['run_metrics']) == 6
    config, inv, protocol, root = cohort
    inv['submissions'].pop()
    report = h.evaluate(*cohort)
    assert report['models'][0]['status'] == 'incomplete'
    assert report['models'][0]['complete_events'] == 2
    assert report['exclusions'][0]['kind'] == 'missing'


def test_paired_versions_and_mode(cohort):
    import copy
    config, inv, protocol, root = cohort
    model = copy.deepcopy(config['models'][0]); model['model_id'] = 'elmfire-next'
    config['models'].append(model)
    inv['submissions'] += [dict(e, model_id='elmfire-next', bundle_path=e['bundle_path']+'-next') for e in list(inv['submissions'])]
    paired = h.evaluate(*cohort)['paired_comparisons']
    assert paired[0]['metrics']['mean_iou'] == dict(mean=0, event_ci=[0, 0])
    config['mode'] = 'demo'
    with pytest.raises(ValueError, match='tournament'): h.evaluate(*cohort)


@pytest.mark.parametrize('kind', ['protocol', 'duplicate-event', 'unscheduled-event', 'few-events', 'inventory',
    'draft', 'cell', 'duplicate-cell', 'reuse', 'metadata', 'rights', 'forcing', 'hash', 'crs', 'times'])
def test_reject_bad_protocols(cohort, kind):
    config, inv, p, root = cohort
    if kind == 'protocol': p['schema_version'] = '0'
    elif kind == 'duplicate-event': p['events'].append(p['events'][0])
    elif kind == 'unscheduled-event': p['events'][0]['event_id'] = 'unknown'
    elif kind == 'few-events': p['events'].pop()
    elif kind == 'inventory': inv['submissions'] = None
    elif kind == 'draft': p['status'] = 'draft'
    elif kind == 'cell': inv['submissions'][0]['replicate'] = True
    elif kind == 'duplicate-cell': inv['submissions'].append(inv['submissions'][0])
    elif kind == 'reuse': inv['submissions'][1]['bundle_path'] = inv['submissions'][0]['bundle_path']
    elif kind == 'metadata': del p['events'][0]['citation']
    elif kind == 'rights': p['events'][0]['review_status'] = 'pending'
    elif kind == 'forcing': p['events'][0]['forcing_regime'] = 'unknown'
    elif kind == 'hash': p['events'][0]['observations_sha256'] = '0'*64
    elif kind == 'times': p['events'][0]['times_s'] = [0, 1, 7]
    elif kind == 'crs': config['events'][0]['measurement_epsg'] = 32612
    with pytest.raises(ValueError): h.evaluate(*cohort)


def test_rejected_admission(cohort, monkeypatch):
    def bad(*args, **kwargs): raise ValueError('Not accepted')
    monkeypatch.setattr(h, 'load_run', bad)
    report = h.evaluate(*cohort)
    assert len(report['exclusions']) == 6
    assert not report['run_metrics']


def test_rejected_historical_declaration(cohort, monkeypatch):
    monkeypatch.setattr(h, 'load_run', lambda *a, **k: (collection(), dict(parameters={}), {}))
    assert len(h.evaluate(*cohort)['exclusions']) == 6


def test_geometry_only_admission_and_log_plot(tmp_path):
    root = tmp_path / 'demo'
    report = generate_demo(root)
    config, inv = [json.loads((root / name).read_text()) for name in ['config.json', 'submissions.json']]
    c, manifest, hashes = s.load_run(inv['submissions'][0], config, root, geometry_only=True)
    assert len(c['features']) == 16 and hashes['receipt_sha256']
    from burnament_analytics.publication import loglog_svg
    assert '<polyline' in loglog_svg(report)
    assert 'Reference lines only' in loglog_svg(dict(run_fits=[]))


def test_cli_empty(tmp_path):
    root = Path(__file__).parents[1]
    h.main(['--root', str(root), '--output', str(tmp_path / 'historical.json')])
    assert not json.loads((tmp_path / 'historical.json').read_text())['run_metrics']


def test_historical_full_receipt_path_independent_of_scaling_window(tmp_path):
    """Synthetic contract exercise, never a real accepted scientific result."""
    from firebench.exchange import execute, request_digest
    root = tmp_path / 'controls'
    generate_demo(root)
    config = json.loads((root / 'config.json').read_text())
    inv = json.loads((root / 'submissions.json').read_text())
    config.update(mode='tournament', models=config['models'][:1])
    config['window']['area_min_m2'] = 1e10
    config['window']['area_max_m2'] = 1e14
    inv['submissions'] = [e for e in inv['submissions'] if e['model_id'] == config['models'][0]['model_id']]
    protocol = dict(schema_version='1.0.0', status='locked', campaign_id=config['campaign_id'], events=[])
    for event in config['events']:
        entry = next(e for e in inv['submissions'] if e['event_id'] == event['event_id'])
        source = root / 'source' / Path(entry['bundle_path']).name
        obs = root / (event['event_id'] + '.json')
        obs.write_bytes((source / 'perimeters.geojson').read_bytes())
        protocol['events'].append(dict(event_id=event['event_id'], observations_path=obs.name,
            observations_sha256=h.digest(obs), source='synthetic software control', license='CC0-1.0',
            citation='not fire evidence', review_status='approved', times_s=event['snapshot_times_s'][-3:],
            forcing_regime='observed-weather-hindcast'))
    for entry in inv['submissions']:
        old = root / entry['bundle_path']
        source = root / 'source' / old.name
        request = json.loads((old / 'receipt.json').read_text())['request']
        request.update(purpose='tournament', target_commit='1'*40)
        manifest = json.loads((source / 'run.json').read_text())
        manifest.update(git_commit='1'*40, container_image='example.invalid/control@sha256:'+'1'*64)
        manifest['inputs'][0]['sha256'] = '1'*64
        reference=json.loads((Path(__file__).parents[1]/'config/tournament-rules.json').read_text())
        manifest['parameters']['tournament']=dict(ruleset_id=reference['ruleset_id'],rules_sha256=reference['rules_sha256'],competition='historical')
        ref = next(e for e in protocol['events'] if e['event_id'] == entry['event_id'])
        manifest['parameters']['historical'] = dict(observations_sha256=ref['observations_sha256'],
            cutoff_time_s=ref['times_s'][0], forcing_regime=ref['forcing_regime'])
        (source / 'run.json').write_text(json.dumps(manifest))
        entry['bundle_path'] = 'historical/' + old.name
        bundle = root / entry['bundle_path']
        execute(request, source, bundle, request['target_repository'], request['target_commit'])
        acceptance = dict(request_id=request['request_id'], campaign_id=config['campaign_id'],
            purpose='tournament', eligible_for_analysis=True, request_sha256=request_digest(request),
            metrics_path='metrics.csv', receipt_path='receipt.json')
        acceptance['tournament_rules']=manifest['parameters']['tournament'] | dict(review_sha256='1'*64)
        (bundle / 'acceptance.json').write_text(json.dumps(acceptance))
    report = h.evaluate(config, inv, protocol, root)
    assert len(report['run_metrics']) == 6 and not report['exclusions']
    assert report['models'][0]['metrics']['mean_iou'] == 1
    assert not s.score(config, inv, root)['run_fits']  # Different track eligibility.
