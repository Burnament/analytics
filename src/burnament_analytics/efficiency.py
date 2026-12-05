"""Separate simplicity, data, compute and skill-yield boards from accepted runs."""
import argparse
import json
import math
from pathlib import Path
from statistics import fmean
from jsonschema import ValidationError

from .scoring import fingerprint, load_run, validate_config

FIELDS=['active_scalar_count','calibrated_scalar_count','logical_dataset_count','staged_input_bytes',
        'cpu_seconds','wall_seconds','compute_usd','skill','skill_per_cpu_hour','skill_per_gib','skill_per_usd']
LOWER=set(FIELDS[:7])


def number(value):
    if value is None:return None
    if type(value) not in (int,float) or not math.isfinite(value) or value<0:
        raise ValueError('Accounting costs/counts must be finite and nonnegative')
    return value


def costs(accounting,policy,skill):
    if accounting['schema_version']!='1.0.0':raise ValueError('Unknown accounting version')
    p,d,c=accounting['parameters'],accounting['data'],accounting['compute']
    if any(type(v['dimensions']) is not int or v['dimensions']<1 or v['kind'] not in ('fixed','calibrated','learned') for v in p['entries']):
        raise ValueError('Invalid parameter dimensions or kind')
    names=[v['name'] for v in p['entries']]
    if len(names)!=len(set(names)):raise ValueError('Duplicate effective parameter name')
    datasets=[(v['dataset_id'],v['version']) for v in d['datasets']]
    if len(datasets)!=len(set(datasets)):raise ValueError('Duplicate logical source/version')
    result={k:None for k in FIELDS}
    approved=accounting.get('review_status')=='approved'
    if p['coverage']=='complete-effective-configuration' and approved:
        active=number(p['active_scalar_count']);calibrated=number(p['calibrated_scalar_count'])
        if active is None or calibrated is None or int(active)!=active or int(calibrated)!=calibrated or calibrated>active:
            raise ValueError('Invalid effective parameter totals')
        if active!=sum(v['dimensions'] for v in p['entries']) or calibrated!=sum(v['dimensions'] for v in p['entries'] if v['kind'] in ('calibrated','learned')):
            raise ValueError('Parameter total differs from inventory')
        result.update(active_scalar_count=active,calibrated_scalar_count=calibrated)
    if d['coverage']=='complete-declared-inputs' and approved:
        count=number(d['logical_dataset_count'])
        if count!=len(datasets):raise ValueError('Dataset count differs from inventory')
        size=number(d['staged_input_bytes'])
        assets=[a for dataset in d['datasets'] for a in dataset['assets']]
        if any(dataset['role']!='model-input' for dataset in d['datasets']):raise ValueError('Data board counts model inputs only')
        if size is None or size!=sum(number(a['size_bytes']) for a in assets):raise ValueError('Input bytes differ from asset inventory')
        if len({a['path'] for a in assets})!=len(assets):raise ValueError('Repeated staged input asset')
        result.update(logical_dataset_count=count,staged_input_bytes=size)
    compatible=(approved and c['hardware_id']==policy['hardware_id'] and c.get('device')==policy['device']
                and c.get('scope')=='native-local-process-tree')
    if compatible:
        result.update({k:number(c.get(k)) for k in ['cpu_seconds','wall_seconds','compute_usd']})
    if skill is not None and (type(skill) not in (int,float) or not math.isfinite(skill)):
        raise ValueError('Historical skill must be finite')
    result['skill']=skill
    return result


def evaluate(config,inventory,historical,policy,root):
    validate_config(config)
    if config['mode']!='tournament':raise ValueError('Efficiency publication requires tournament mode')
    if (policy['schema_version']!='1.0.0' or policy['status'] not in ('draft','locked')
            or policy['device'] not in ('cpu','gpu') or policy['cost_scope']!='inference-only'
            or policy['skill_metric']!='area_skill_vs_persistence'):
        raise ValueError('Invalid efficiency policy')
    if policy['status']=='locked' and (not policy['hardware_id'] or config['status']!='locked'):
        raise ValueError('Lock the campaign and comparable hardware before efficiency ranking')
    if (historical['analysis']!='historical-exact-time-v1'
            or historical['inventory_sha256']!=fingerprint(inventory)
            or historical['scaling_protocol_sha256']!=fingerprint(config)):
        raise ValueError('Historical skill export differs from this campaign/inventory')
    expected={(m['model_id'],e['event_id'],r) for m in config['models'] for e in config['events'] for r in e['replicates']}
    entries={};paths=set()
    for e in inventory['submissions']:
        key=e['model_id'],e['event_id'],e['replicate'];p=(Path(root)/e['bundle_path']).resolve()
        if key not in expected or key in entries or p in paths:raise ValueError('Unscheduled or reused accounting cell')
        entries[key]=e;paths.add(p)
    skills={(r['model_id'],r['event_id'],r['replicate']):r['area_skill_vs_persistence'] for r in historical['run_metrics']}
    runs=[];excluded=[]
    for key in sorted(expected):
        identity=dict(zip(['model_id','event_id','replicate'],key))
        if key not in entries:
            excluded.append(identity|dict(reason='No accepted entry'));continue
        try:
            _,manifest,hashes=load_run(entries[key],config,root,geometry_only=True)
            accounting=manifest['parameters']['accounting']
            runs.append(identity|dict(metrics=costs(accounting,policy,skills.get(key)),accounting=accounting,
                                      engine_commit=manifest['git_commit'],**hashes))
        except (ValueError,KeyError,TypeError,OSError,ValidationError) as exc:excluded.append(identity|dict(reason=str(exc)))
    rows=[]
    for model in config['models']:
        result=dict(model_id=model['model_id'],name=model['name'],expected_runs=sum(k[0]==model['model_id'] for k in expected),
                    valid_runs=sum(r['model_id']==model['model_id'] for r in runs),metrics={k:None for k in FIELDS},
                    ranks={k:None for k in FIELDS},pareto_efficient=None)
        for field in FIELDS[:8]:
            events=[]
            for event in config['events']:
                values=[next((r['metrics'][field] for r in runs if (r['model_id'],r['event_id'],r['replicate'])==(model['model_id'],event['event_id'],rep)),None) for rep in event['replicates']]
                if all(v is not None for v in values):events.append(fmean(values))
            if events and len(events)==len(config['events']):result['metrics'][field]=fmean(events)
        m=result['metrics']
        for field,denom in [('skill_per_cpu_hour',None if m['cpu_seconds'] is None else m['cpu_seconds']/3600),
                            ('skill_per_gib',None if m['staged_input_bytes'] is None else m['staged_input_bytes']/2**30),
                            ('skill_per_usd',m['compute_usd'])]:
            m[field]=m['skill']/denom if m['skill'] is not None and denom is not None and denom>0 else None
        result['status']='eligible' if policy['status']=='locked' and all(m[k] is not None for k in ['active_scalar_count','logical_dataset_count','cpu_seconds','staged_input_bytes','skill']) else 'incomplete'
        rows.append(result)
    if policy['status']=='locked':
        for field in FIELDS:
            candidates=sorted((r for r in rows if r['metrics'][field] is not None),key=lambda r:((1 if field in LOWER else -1)*r['metrics'][field],r['model_id']))
            previous=None;rank=None
            for i,row in enumerate(candidates,1):
                value=row['metrics'][field]
                if previous is None or not math.isclose(value,previous,rel_tol=0,abs_tol=1e-12):rank=i
                row['ranks'][field]=rank;previous=value
        candidates=[r for r in rows if r['status']=='eligible']
        dimensions=['active_scalar_count','cpu_seconds','staged_input_bytes','skill']
        def objective(row):return [(-1 if k=='skill' else 1)*row['metrics'][k] for k in dimensions]
        for row in candidates:
            a=objective(row)
            row['pareto_efficient']=not any(all(x<=y for x,y in zip(objective(other),a)) and any(x<y for x,y in zip(objective(other),a)) for other in candidates)
    return dict(schema_version='1.0.0',analysis='efficiency-v1',mode='tournament',campaign_id=config['campaign_id'],
        policy=policy,policy_sha256=fingerprint(policy),inventory_sha256=fingerprint(inventory),
        implementation_sha256=__import__('hashlib').sha256(Path(__file__).read_bytes()).hexdigest(),
        historical_sha256=fingerprint(historical),models=rows,run_costs=runs,exclusions=excluded,
        roi_interpretation='Predictive skill yield per measured CPU-hour, staged-input GiB or recorded compute dollar; not financial ROI. No combined quality rank.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--output',default='docs/scores/efficiency.json');a=p.parse_args(argv)
    read=lambda name:json.loads((a.root/name).read_text())
    report=evaluate(read('config/scoring.json'),read('evidence/submissions.json'),read('docs/scores/historical.json'),read('config/efficiency.json'),a.root)
    readiness=a.root/'evidence/native-readiness.json'
    if readiness.is_file():
        native=json.loads(readiness.read_text())
        if native['schema_version']!='1.0.0' or not isinstance(native['models'],list):raise ValueError('Unknown native readiness snapshot')
        report['native_readiness']=native['models'];report['native_readiness_sha256']=fingerprint(native)
    output=a.root/a.output;output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
