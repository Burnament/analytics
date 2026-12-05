import copy
import json
import math
from pathlib import Path
import pytest
from shapely.geometry import box,mapping
from burnament_analytics import extremes as e

ROOT=Path(__file__).parents[1]


def policy():
    p=json.loads((ROOT/'config/extremes.json').read_text());p.update(horizon_s=20,interval_s=10,resolution_m=1,max_initial_area_m2=4)
    return p


def geometry(sizes=(2,4,6)):
    return dict(features=[dict(properties=dict(time_s=i*10),geometry=mapping(box(0,0,s,s))) for i,s in enumerate(sizes)])


def test_scores_exclude_ignition_and_use_fixed_interval():
    r=e.measure(geometry(),policy(),mapping(box(-10,-10,20,20)))
    assert r['newly_burned_area_m2']==32
    assert r['fastest_equivalent_radius_m_s']==pytest.approx(2/math.sqrt(math.pi)/10)


@pytest.mark.parametrize('bad',['cadence','shrink','boundary','initial','domain','invalid'])
def test_ineligible_geometry(bad):
    g=geometry();p=policy();domain=mapping(box(-10,-10,20,20))
    if bad=='cadence':g['features'][1]['properties']['time_s']=1
    elif bad=='shrink':g=geometry((2,4,3))
    elif bad=='boundary':domain=mapping(box(0,0,20,20))
    elif bad=='initial':p['max_initial_area_m2']=1
    elif bad=='domain':p['max_domain_area_m2']=1
    else:g['features'][1]['geometry']=mapping(box(0,0,0,0))
    with pytest.raises(ValueError):e.measure(g,p,domain)


@pytest.mark.parametrize('bad',['nan','zero','locked','duplicate','cadence','device'])
def test_bad_policy(bad):
    p=policy()
    if bad=='nan':p['horizon_s']=float('nan')
    elif bad=='zero':p['interval_s']=0
    elif bad=='locked':p['status']='locked'
    elif bad=='duplicate':p['candidates']=[dict(candidate_id='x')]*2
    elif bad=='device':p['device']='gpu'
    else:p['interval_s']=3
    with pytest.raises(ValueError):e.validate_policy(p)


def test_empty_draft_has_no_ranks():
    r=e.evaluate(policy(),dict(schema_version='1.0.0',searches=[],submissions=[]),[dict(model_id='elmfire',name='ELMFIRE')],ROOT,dict(rules_sha256='1'*64))
    assert all(b[0]['rank'] is None for b in r['boards'].values())


def test_separate_winners_and_search_reconciliation(monkeypatch,tmp_path):
    p=policy();p.update(status='locked',hardware_id='reference',candidates=[dict(candidate_id=x) for x in ['a','b']])
    models=[dict(model_id=x,name=x) for x in ['m1','m2']]
    inv=dict(schema_version='1.0.0',submissions=[dict(model_id=m['model_id'],candidate_id=c,bundle_path=c) for m,c in zip(models,['a','b'])],searches=[dict(model_id=m['model_id'],complete=True,review_status='approved',attempts=[dict(candidate_id=c,cpu_seconds=1,status='completed',manifest_sha256=c*64)]) for m,c in zip(models,['a','b'])])
    def load(entry,*args):
        c=entry['candidate_id'];return entry|dict(cpu_seconds=1,manifest_sha256=c*64,metrics=dict(newly_burned_area_m2=20 if c=='a' else 10,fastest_equivalent_radius_m_s=1 if c=='a' else 2))
    monkeypatch.setattr(e,'load',load)
    r=e.evaluate(p,inv,models,tmp_path,dict(rules_sha256='1'*64))
    assert r['boards']['largest'][0]['rank']==1 and r['boards']['fastest'][1]['rank']==1
    inv['searches'][0]['attempts'][0]['manifest_sha256']='z'*64
    assert len(e.evaluate(p,inv,models,tmp_path,dict(rules_sha256='1'*64))['exclusions'])==1
    inv['searches'][0]['attempts'][0]['cpu_seconds']=p['max_search_cpu_seconds']+1
    with pytest.raises(ValueError):e.evaluate(p,inv,models,tmp_path,{})


@pytest.fixture
def native_bundle(tmp_path):
    # Contract fixture only: this is not actual engine or rights evidence.
    from firebench.exchange import execute
    admin=ROOT.parent/'administration-'
    m=json.loads((admin/'examples/run.json').read_text())
    request=json.loads((admin/'examples/request.json').read_text())
    p=policy();p.update(status='locked',hardware_id='reference')
    rules=json.loads((ROOT/'config/tournament-rules.json').read_text())
    request.update(campaign_id=p['campaign_id'],purpose='tournament',target_commit='1'*40,snapshot_times_s=[0,10,20],model_id='elmfire')
    m.update(model_id='elmfire',git_commit='1'*40,container_image='example.invalid/fixture@sha256:'+'1'*64)
    for item in m['inputs']:item['sha256']='1'*64
    m['parameters'].update(tournament=dict(rules_sha256=rules['rules_sha256'],competition='largest'),comparison=dict(scenario_sha256='2'*64,boundary_clipped=False,resolution_m=1),accounting=dict(review_status='approved',compute=dict(hardware_id='reference',device='cpu',scope='native-local-process-tree',cpu_seconds=1)))
    candidate=dict(candidate_id='candidate',model_id='elmfire',scenario_id=m['scenario_id'],scenario_sha256='2'*64,measurement_epsg=m['measurement_crs']['code'],review_status='approved',additional_ignitions=False,domain=mapping(box(-10,-10,20,20)))
    request.update(scenario_id=m['scenario_id'],run_id=m['run_id'],manifest_path='run.json',perimeters_path='perimeters.geojson',target_repository='Burnament/elmfire')
    source=tmp_path/'source';source.mkdir();(source/'run.json').write_text(json.dumps(m));g=geometry();g.update(type='FeatureCollection',coordinate_reference_system=m['measurement_crs']);(source/'perimeters.geojson').write_text(json.dumps(g))
    bundle=tmp_path/'bundle';receipt=execute(request,source,bundle,request['target_repository'],request['target_commit'])
    acceptance=dict(eligible_for_analysis=True,request_sha256=receipt['request_sha256'],tournament_rules=dict(rules_sha256=rules['rules_sha256'],competition='largest'))
    (bundle/'acceptance.json').write_text(json.dumps(acceptance))
    return dict(model_id='elmfire',candidate_id='candidate',bundle_path='bundle'),candidate,p,tmp_path,rules


def test_verified_bundle_geometry_score(native_bundle):
    assert e.load(*native_bundle)['metrics']['newly_burned_area_m2']==32


@pytest.mark.parametrize('bad',['escape','identity','rules','scenario','review','budget','hash','cadence'])
def test_bundle_admission_failures(native_bundle,bad):
    entry,candidate,p,root,rules=copy.deepcopy(native_bundle)
    if bad=='escape':entry['bundle_path']='../outside'
    elif bad=='identity':entry['model_id']='wrong'
    elif bad=='rules':rules['rules_sha256']='9'*64
    elif bad=='scenario':candidate['scenario_sha256']='3'*64
    elif bad=='review':candidate['review_status']='pending'
    elif bad=='budget':p['max_run_cpu_seconds']=.5
    elif bad=='hash':(root/'bundle/metrics.csv').write_text('tampered')
    else:p['interval_s']=5
    with pytest.raises(ValueError):e.load(entry,candidate,p,root,rules)
