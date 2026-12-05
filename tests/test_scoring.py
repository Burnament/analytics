"""Scientific controls, admission failures, no-intercept invariants and site freshness."""
import copy
import json
import math
import shutil
from pathlib import Path

import pytest
from jsonschema import ValidationError
from firebench.exchange import execute, request_digest
from burnament_analytics import scoring as s
from burnament_analytics.demo import generate_demo

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope='module')
def controls(tmp_path_factory):
    root = tmp_path_factory.mktemp('controls') / 'experiment'
    report = generate_demo(root)
    return root, report


def inputs(controls):
    root, _ = controls
    return json.loads((root / 'config.json').read_text()), json.loads((root / 'submissions.json').read_text()), root


def rows(sigma=0.5, factor=1):
    return [dict(time_s=i * 60, area_m2=factor * 10000 * 10 ** (i / 5),
                 perimeter_m=math.sqrt(factor) * 400 * (10 ** (i / 5)) ** sigma) for i in range(16)]


def test_full_geometry_controls_and_origin(controls):
    _, report = controls
    assert not report['exclusions']
    assert len(report['run_fits']) == 12
    assert report['models'][0]['sigma'] == pytest.approx(0.5)
    assert report['models'][1]['sigma'] == pytest.approx(2 / 3)
    assert report['models'][0]['half_proximity_rank'] == 1
    assert report['models'][1]['half_proximity_rank'] == 2
    assert report['models'][0]['two_thirds_proximity_rank'] == 2
    assert report['models'][1]['two_thirds_proximity_rank'] == 1
    from burnament_analytics.publication import markdown
    page = markdown(report)
    half, thirds = page.split('### Closest to ½')[1].split('### Closest to ⅔')
    assert half.index('Expanding squares') < half.index('Elongating rectangles')
    assert thirds.index('Elongating rectangles') < thirds.index('Expanding squares')
    assert report['models'][0]['contains_half']
    assert report['models'][1]['contains_two_thirds']
    assert report['paired_comparisons'][0]['sigma_a_minus_b'] == pytest.approx(-1 / 6)
    for fit in report['run_fits']:
        assert fit['intercept'] == fit['training_intercept'] == 0
        assert fit['log_area_ratios'][0] == fit['log_perimeter_ratios'][0] == 0


def test_origin_fit_does_not_estimate_intercept():
    fit = s.origin_fit([0, 1, 2], [2, 3, 4])
    assert fit['sigma'] == pytest.approx(11 / 5)
    assert fit['intercept'] == 0


def test_proximity_boards_share_ties_independently(controls, monkeypatch):
    config, inv, root = inputs(controls)
    original = s.load_run
    def tied(*args):
        return original(*args) | dict(sigma=0.6)
    monkeypatch.setattr(s, 'load_run', tied)
    report = s.score(config, inv, root)
    assert [r['half_proximity_rank'] for r in report['models']] == [1, 1]
    assert [r['two_thirds_proximity_rank'] for r in report['models']] == [1, 1]


@pytest.mark.parametrize('x,y', [([], []), ([0, 0], [1, 1]), ([1], []), ([float('nan')], [2])])
def test_invalid_regression(x, y):
    with pytest.raises(ValueError):
        s.origin_fit(x, y)


def test_unit_invariance_and_future_does_not_change_training(controls):
    config, _, _ = inputs(controls)
    fit = s.fit_run(rows(0.6), config)
    converted = copy.deepcopy(config)
    converted['window']['area_min_m2'] *= 10000
    converted['window']['area_max_m2'] *= 10000
    assert s.fit_run(rows(0.6, 10000), converted)['sigma'] == pytest.approx(fit['sigma'])
    changed = rows(0.6)
    for row in changed[fit['training_snapshots']:]:
        row['perimeter_m'] *= 3
    future = s.fit_run(changed, config)
    assert future['training_sigma'] == fit['training_sigma']
    assert future['sigma'] != fit['sigma']


@pytest.mark.parametrize('kind', ['snapshots', 'range', 'endpoints'])
def test_fixed_window_admission(controls, kind):
    config, _, _ = inputs(controls)
    data = rows()
    if kind == 'snapshots':
        data = data[:3]
    elif kind == 'range':
        config['estimation']['min_area_ratio'] = 10000
    else:
        data = data[:-1]
    with pytest.raises(ValueError):
        s.fit_run(data, config)


@pytest.mark.parametrize('kind', ['duplicate-model', 'duplicate-event', 'bounds', 'window-range', 'events', 'times', 'placeholder', 'nonfinite', 'intercept'])
def test_invalid_protocol(controls, kind):
    config, _, _ = inputs(controls)
    if kind == 'duplicate-model': config['models'].append(config['models'][0])
    elif kind == 'duplicate-event': config['events'].append(config['events'][0])
    elif kind == 'bounds': config['window']['time_max_s'] = 0
    elif kind == 'window-range': config['estimation']['min_area_ratio'] = 100000
    elif kind == 'events': config['events'] = []
    elif kind == 'times': config['events'][0]['snapshot_times_s'].reverse()
    elif kind == 'placeholder':
        config['mode'] = 'tournament'
        config['events'][0]['scenario_sha256'] = '0' * 64
    elif kind == 'nonfinite': config['window']['area_max_m2'] = float('inf')
    else: config['estimation']['method'] = 'free-intercept'
    with pytest.raises((ValueError, ValidationError)):
        s.validate_config(config)


@pytest.mark.parametrize('kind', ['format', 'not-list', 'draft', 'extra', 'type', 'unscheduled', 'duplicate', 'reuse'])
def test_inventory_rejects_ambiguity(controls, kind):
    config, inventory, root = inputs(controls)
    if kind == 'format': inventory['schema_version'] = '0'
    elif kind == 'not-list': inventory['submissions'] = {}
    elif kind == 'draft': config['status'] = 'draft'
    elif kind == 'extra': inventory['submissions'][0]['extra'] = 1
    elif kind == 'type': inventory['submissions'][0]['replicate'] = True
    elif kind == 'unscheduled': inventory['submissions'][0]['event_id'] = 'unknown'
    elif kind == 'duplicate': inventory['submissions'].append(inventory['submissions'][0])
    else: inventory['submissions'][1]['bundle_path'] = inventory['submissions'][0]['bundle_path']
    with pytest.raises(ValueError): s.score(config, inventory, root)


def rebuild(controls, tmp_path, change=None, tournament=False):
    config, inventory, original = inputs(controls)
    entry = inventory['submissions'][0]
    source = tmp_path / 'source'
    shutil.copytree(original / 'source' / Path(entry['bundle_path']).name, source)
    old = original / entry['bundle_path']
    request = json.loads((old / 'receipt.json').read_text())['request']
    manifest = json.loads((source / 'run.json').read_text())
    geometry = json.loads((source / 'perimeters.geojson').read_text())
    if tournament:
        config['mode'] = 'tournament'
        request['purpose'] = 'tournament'
        request['target_commit'] = '1' * 40
        manifest['git_commit'] = '1' * 40
        manifest['container_image'] = 'example.invalid/test@sha256:' + '1' * 64
        manifest['inputs'][0]['sha256'] = '1' * 64
        reference = json.loads((ROOT / 'config/tournament-rules.json').read_text())
        manifest['parameters']['tournament'] = dict(ruleset_id=reference['ruleset_id'], rules_sha256=reference['rules_sha256'], competition='scaling-half')
    if change: change(config, request, manifest, geometry)
    (source / 'run.json').write_text(json.dumps(manifest))
    (source / 'perimeters.geojson').write_text(json.dumps(geometry))
    bundle = tmp_path / entry['bundle_path']
    execute(request, source, bundle, request['target_repository'], request['target_commit'])
    acceptance = dict(request_id=request['request_id'], campaign_id=request['campaign_id'], purpose=request['purpose'],
                      request_sha256=request_digest(request), metrics_path='metrics.csv', receipt_path='receipt.json',
                      eligible_for_analysis=tournament)
    if tournament: acceptance['tournament_rules'] = manifest['parameters']['tournament'] | dict(review_sha256='1'*64)
    (bundle / 'acceptance.json').write_text(json.dumps(acceptance))
    return config, dict(schema_version='1.0.0', submissions=[entry]), tmp_path, bundle


@pytest.mark.parametrize('kind', ['identity', 'crs', 'cadence', 'scenario', 'measurement', 'clipped', 'cumulative', 'acceptance', 'tamper', 'escape', 'symlink', 'eligibility', 'placeholder', 'purpose'])
def test_rejected_evidence_is_audited(controls, tmp_path, kind):
    def change(config, request, manifest, geometry):
        comparison = manifest['parameters']['comparison']
        if kind == 'identity': request['campaign_id'] = 'wrong'
        elif kind == 'crs': config['events'][0]['measurement_epsg'] = 32612
        elif kind == 'cadence': config['events'][0]['snapshot_times_s'][-1] += 1
        elif kind == 'scenario': comparison['scenario_sha256'] = '2' * 64
        elif kind == 'measurement': comparison['measurement']['operator_id'] = 'different'
        elif kind == 'clipped': comparison['boundary_clipped'] = True
        elif kind == 'cumulative':
            geometry['features'][1]['geometry']['coordinates'][0] = [[x + 1000, y] for x, y in geometry['features'][1]['geometry']['coordinates'][0]]
        elif kind == 'placeholder': manifest['git_commit'] = '0' * 40
        elif kind == 'purpose': request['purpose'] = 'historical-review'
    official = kind in ['eligibility', 'placeholder']
    config, inv, root, bundle = rebuild(controls, tmp_path, change, tournament=official)
    if kind in ['acceptance', 'eligibility']:
        path = bundle / 'acceptance.json'; value = json.loads(path.read_text())
        value['request_id' if kind == 'acceptance' else 'eligible_for_analysis'] = 'wrong'
        path.write_text(json.dumps(value))
    elif kind == 'tamper': (bundle / 'metrics.csv').write_text('changed')
    elif kind == 'escape': inv['submissions'][0]['bundle_path'] = '../not-inside'
    elif kind == 'symlink':
        file = bundle / 'qa.json'; outside = tmp_path / 'outside.json'; outside.write_bytes(file.read_bytes())
        file.unlink(); file.symlink_to(outside)
    report = s.score(config, inv, root)
    assert not report['run_fits']
    assert sum(e['kind'] == 'rejected' for e in report['exclusions']) == 1
    assert all(r['half_proximity_rank'] is None for r in report['models'])


def test_tournament_acceptance_and_exterior(controls, tmp_path):
    config, inv, root, _ = rebuild(controls, tmp_path, tournament=True)
    assert len(s.score(config, inv, root)['run_fits']) == 1
    config['measurement']['perimeter_convention'] = 'exterior'
    # The variant must be part of the signed input manifest as well as the protocol.
    other = tmp_path / 'other'
    config, inv, root, _ = rebuild(controls, other, lambda c, r, m, g: (
        c['measurement'].update(perimeter_convention='exterior'),
        m['parameters']['comparison']['measurement'].update(perimeter_convention='exterior')))
    assert len(s.score(config, inv, root)['run_fits']) == 1


def test_missing_replica_does_not_count_as_event(controls):
    config, inv, root = inputs(controls)
    inv['submissions'] = inv['submissions'][1:]
    report = s.score(config, inv, root)
    a = report['models'][0]
    assert a['complete_events'] == 2
    assert a['valid_runs'] == 5
    assert a['status'] == 'incomplete'
    assert a['sigma_ci'] is None and a['half_proximity_rank'] is None
    assert a['two_thirds_proximity_rank'] is None


def test_events_have_equal_weight_and_bootstrap_is_paired(controls, monkeypatch):
    config, inv, root = inputs(controls)
    def fake(entry, config, root):
        event = int(entry['event_id'].split('-')[-1])
        sigma = 0.4 + event * 0.1 + (0.1 if entry['model_id'] == 'control-rectangle' else 0)
        return dict(sigma=sigma, log_rmse=0, validation_male_free=0, validation_male_half=0.1, validation_male_two_thirds=0.2,
                    model_id=entry['model_id'], event_id=entry['event_id'], log_area_ratios=[0, 1], log_perimeter_ratios=[0, sigma])
    monkeypatch.setattr(s, 'load_run', fake)
    report = s.score(config, inv, root)
    assert report['models'][0]['sigma'] == pytest.approx(0.5)
    assert report['models'][1]['sigma'] == pytest.approx(0.6)
    assert report['models'][0]['sigma_ci'][0] < report['models'][0]['sigma_ci'][1]
    assert report['paired_comparisons'][0]['paired_event_ci'] == pytest.approx([-0.1, -0.1])
    assert s.score(config, inv, root) == report


def test_publication_empty_state_and_tamper_detection(tmp_path):
    config = json.loads((ROOT / 'config/scoring.json').read_text())
    report = s.score(config, dict(schema_version='1.0.0', submissions=[]), ROOT)
    docs = tmp_path / 'docs'; docs.mkdir(); (docs / 'index.md').write_text('# Home')
    s.publish(report, docs)
    s.publish(report, docs, check=True)
    assert '0/12' in (docs / 'leaderboard.md').read_text()
    (docs / 'scores/leaderboard.csv').write_text('stale')
    with pytest.raises(ValueError, match='Stale'): s.publish(report, docs, check=True)
    s.write_report(report, tmp_path / 'scores')
    with pytest.raises(FileExistsError): s.write_report(report, tmp_path / 'scores')
    with pytest.raises(ValueError): s.publish(report, tmp_path / 'absent')


def test_demo_cannot_publish_and_html_escapes(controls, tmp_path):
    from burnament_analytics.publication import markdown, exponent_svg
    report = copy.deepcopy(controls[1])
    report['models'][0]['name'] = '<script>|'
    assert '&lt;script&gt;' in exponent_svg(report)
    assert '&lt;script&gt;' in markdown(report)
    with pytest.raises(ValueError, match='Demo'): s.publish(report, tmp_path)
    with pytest.raises(FileExistsError): generate_demo(controls[0])


@pytest.mark.parametrize('command', ['build', 'publish', 'check-site', 'demo'])
def test_cli(tmp_path, monkeypatch, command):
    if command == 'demo':
        import burnament_analytics.demo as demo
        monkeypatch.setattr(demo, 'generate_demo', lambda output: None)
        s.main(['demo', '--output', str(tmp_path / 'demo')])
        return
    docs = tmp_path / 'docs'; docs.mkdir(); (docs / 'index.md').write_text('# Home')
    args = ['--config', str(ROOT / 'config/scoring.json'), '--submissions', str(ROOT / 'evidence/submissions.json')]
    if command == 'check-site': s.main(['publish', *args, '--docs', str(docs)])
    s.main([command, *args, *(['--output', str(tmp_path / 'out')] if command == 'build' else ['--docs', str(docs)])])


def test_rules_acceptance_required(controls, tmp_path):
    config, inv, root, bundle = rebuild(controls, tmp_path, tournament=True)
    acceptance = json.loads((bundle / 'acceptance.json').read_text()); acceptance.pop('tournament_rules')
    (bundle / 'acceptance.json').write_text(json.dumps(acceptance))
    report = s.score(config, inv, root)
    assert not report['run_fits'] and any('rules acceptance' in e.get('reason','') for e in report['exclusions'])
