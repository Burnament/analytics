import copy
import json
from pathlib import Path
import pytest
from burnament_analytics import efficiency as e

ROOT=Path(__file__).parents[1]


def accounting(params=2,cpu=10,size=100):
    return dict(schema_version='1.0.0',review_status='approved',
        parameters=dict(coverage='complete-effective-configuration',active_scalar_count=params,calibrated_scalar_count=0,entries=[dict(name='fixed',kind='fixed',dimensions=params)]),
        data=dict(coverage='complete-declared-inputs',logical_dataset_count=1,staged_input_bytes=size,datasets=[dict(dataset_id='landscape',version='1',role='model-input',assets=[dict(path='landscape.tif',size_bytes=size)])]),
        compute=dict(hardware_id='reference',device='cpu',scope='native-local-process-tree',cpu_seconds=cpu,wall_seconds=cpu,compute_usd=None))


def test_cost_admission_unknowns_and_zero_denominator():
    policy=dict(hardware_id='reference',device='cpu')
    a=accounting();r=e.costs(a,policy,.3)
    assert r['active_scalar_count']==2 and r['cpu_seconds']==10
    a['review_status']='pending';r=e.costs(a,policy,.3)
    assert r['active_scalar_count'] is r['cpu_seconds'] is None
    a=accounting();a['parameters']['coverage']='declared-only'
    assert e.costs(a,policy,.3)['active_scalar_count'] is None
    a=accounting();a['compute']['hardware_id']='other'
    assert e.costs(a,policy,.3)['cpu_seconds'] is None


@pytest.mark.parametrize('kind',['nan','negative','bool','version','duplicate','dimensions','total','datasets','dataset-total','skill'])
def test_bad_accounting(kind):
    a=accounting();skill=.3
    if kind=='nan':a['compute']['cpu_seconds']=float('nan')
    elif kind=='negative':a['compute']['cpu_seconds']=-1
    elif kind=='bool':a['compute']['cpu_seconds']=True
    elif kind=='version':a['schema_version']='0'
    elif kind=='duplicate':a['parameters']['entries']*=2
    elif kind=='dimensions':a['parameters']['entries'][0]['dimensions']=0
    elif kind=='total':a['parameters']['active_scalar_count']=3
    elif kind=='datasets':a['data']['datasets']*=2
    elif kind=='dataset-total':a['data']['logical_dataset_count']=2
    else:skill=float('nan')
    with pytest.raises(ValueError):e.costs(a,dict(hardware_id='reference',device='cpu'),skill)


@pytest.fixture
def cohort(monkeypatch,tmp_path):
    c=json.loads((ROOT/'config/scoring.json').read_text());c.update(status='locked',models=c['models'][:2])
    c['events']=[dict(event_id=f'e{i}',scenario_id=f's{i}',scenario_sha256='1'*64,measurement_epsg=32613,snapshot_times_s=list(range(6)),replicates=[0,1]) for i in range(3)]
    inv=dict(schema_version='1.0.0',submissions=[dict(model_id=m['model_id'],event_id=v['event_id'],replicate=r,bundle_path=f'{m["model_id"]}-{v["event_id"]}-{r}') for m in c['models'] for v in c['events'] for r in v['replicates']])
    h=dict(analysis='historical-exact-time-v1',inventory_sha256=e.fingerprint(inv),scaling_protocol_sha256=e.fingerprint(c),run_metrics=[dict(model_id=x['model_id'],event_id=x['event_id'],replicate=x['replicate'],area_skill_vs_persistence=.5) for x in inv['submissions']])
    policy=json.loads((ROOT/'config/efficiency.json').read_text());policy.update(status='locked',hardware_id='reference')
    def load(entry,*args,**kwargs):
        a=accounting(2 if entry['model_id']=='elmfire' else 4,10 if entry['model_id']=='elmfire' else 20)
        return {},dict(git_commit='1'*40,parameters=dict(accounting=a)),{}
    monkeypatch.setattr(e,'load_run',load)
    return c,inv,h,policy,tmp_path


def test_separate_boards_and_pareto_frontier(cohort):
    report=e.evaluate(*cohort);a,b=report['models']
    assert a['ranks']['active_scalar_count']==a['ranks']['cpu_seconds']==1
    assert b['ranks']['active_scalar_count']==b['ranks']['cpu_seconds']==2
    assert a['ranks']['logical_dataset_count']==b['ranks']['logical_dataset_count']==1
    assert a['pareto_efficient'] is True and b['pareto_efficient'] is False
    assert a['metrics']['skill_per_cpu_hour']==180
    assert a['metrics']['skill_per_usd'] is None


def test_missing_cells_and_rejection(cohort,monkeypatch):
    c,inv,h,p,root=cohort;inv['submissions'].pop();h['inventory_sha256']=e.fingerprint(inv)
    r=e.evaluate(*cohort)
    assert r['models'][1]['metrics']['cpu_seconds'] is None
    assert r['exclusions']
    monkeypatch.setattr(e,'load_run',lambda *a,**k:(_ for _ in ()).throw(ValueError('Rejected')))
    assert not e.evaluate(*cohort)['run_costs']


@pytest.mark.parametrize('kind',['policy','hardware','historical','reuse','demo'])
def test_invalid_campaign(cohort,kind):
    c,inv,h,p,root=cohort
    if kind=='policy':p['schema_version']='0'
    elif kind=='hardware':p['hardware_id']=None
    elif kind=='historical':h['inventory_sha256']='wrong'
    elif kind=='reuse':inv['submissions'].append(inv['submissions'][0]);h['inventory_sha256']=e.fingerprint(inv)
    else:c['mode']='demo'
    with pytest.raises(ValueError):e.evaluate(*cohort)


def test_cli_empty(tmp_path):
    e.main(['--root',str(ROOT),'--output',str(tmp_path/'efficiency.json')])
    assert json.loads((tmp_path/'efficiency.json').read_text())['models'][0]['metrics']['cpu_seconds'] is None
