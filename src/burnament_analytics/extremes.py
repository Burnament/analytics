"""Separate simulated extent and bulk expansion boards; never real-world fire forecasts."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from shapely.geometry import shape
from firebench.exchange import verify_return,digest
from .scoring import fingerprint


def positive(x):
    return type(x) in (int,float) and math.isfinite(x) and x>0


def validate_policy(p):
    if p['schema_version']!='1.0.0' or p['status'] not in ('draft','locked') or p['scenario_scope']!='open-worldwide':raise ValueError('Unknown stress-test policy')
    for key in ['horizon_s','interval_s','resolution_m','max_initial_area_m2','max_domain_area_m2','max_run_cpu_seconds','max_search_cpu_seconds','max_attempts_per_model']:
        if not positive(p[key]):raise ValueError('Policy budgets must be finite positive numbers')
    if type(p['max_attempts_per_model']) is not int or p['horizon_s']%p['interval_s'] or p['horizon_s']/p['interval_s']>10000:raise ValueError('Invalid fixed cadence or search budget')
    if p['status']=='locked' and (not p['hardware_id'] or not p['candidates']):raise ValueError('Lock hardware and candidate scenarios before ranking')
    ids=[x['candidate_id'] for x in p['candidates']]
    if len(ids)!=len(set(ids)):raise ValueError('Repeated candidate ID')
    if p.get('tie_absolute_tolerance')!=1e-12 or p.get('device') != 'cpu':raise ValueError('Unknown tie or device policy')
    fingerprint(p)


def measure(collection,p,domain):
    """Areas in projected metres; fixed cadence prevents tiny-dt speed inflation."""
    d=shape(domain)
    if d.geom_type not in ('Polygon','MultiPolygon') or not d.is_valid or d.is_empty or not positive(d.area) or d.area>p['max_domain_area_m2']:raise ValueError('Invalid or oversized domain')
    features=sorted(collection['features'],key=lambda f:f['properties']['time_s'])
    expected=[i*p['interval_s'] for i in range(int(p['horizon_s']/p['interval_s'])+1)]
    if [f['properties']['time_s'] for f in features]!=expected:raise ValueError('Exact fixed horizon and cadence required')
    areas=[];previous=None
    for f in features:
        g=shape(f['geometry'])
        if g.geom_type not in ('Polygon','MultiPolygon') or not g.is_valid or g.is_empty or not positive(g.area):raise ValueError('Invalid burned footprint')
        if not d.contains(g) or d.boundary.distance(g)<p['resolution_m']:raise ValueError('Domain-censored footprint or insufficient boundary buffer')
        if previous is not None and previous.difference(g).area>1e-8*max(1,previous.area):raise ValueError('Footprints must be cumulative')
        areas.append(g.area);previous=g
    if areas[0]>p['max_initial_area_m2']:raise ValueError('Initial footprint exceeds common cap')
    speeds=[(math.sqrt(b/math.pi)-math.sqrt(a/math.pi))/p['interval_s'] for a,b in zip(areas,areas[1:])]
    largest=areas[-1]-areas[0];fastest=max(speeds)
    if not all(math.isfinite(v) for v in [largest,fastest]):raise ValueError('Nonfinite stress score')
    i=speeds.index(fastest)
    return dict(newly_burned_area_m2=largest,fastest_equivalent_radius_m_s=fastest,fastest_interval_s=[expected[i],expected[i+1]],initial_area_m2=areas[0],final_area_m2=areas[-1])


def load(entry,candidate,p,root,rules):
    root=Path(root).resolve();bundle=(root/entry['bundle_path']).resolve()
    if not bundle.is_relative_to(root) or not bundle.is_dir():raise ValueError('Bundle escapes evidence root')
    for name in ['receipt.json','acceptance.json','manifest.json','perimeters.geojson','metrics.csv','qa.json']:
        if not (bundle/name).resolve().is_relative_to(bundle):raise ValueError('Bundle file escapes root')
    receipt=json.loads((bundle/'receipt.json').read_text());request=receipt['request'];verify_return(request,bundle)
    accepted=json.loads((bundle/'acceptance.json').read_text());m=json.loads((bundle/'manifest.json').read_text())
    if (request['purpose']!='tournament' or request['campaign_id']!=p['campaign_id'] or accepted.get('eligible_for_analysis') is not True
        or accepted.get('request_sha256')!=receipt['request_sha256']):raise ValueError('Not an accepted stress-test tournament return')
    a=accepted.get('tournament_rules',{});t=m['parameters'].get('tournament',{})
    if (a.get('rules_sha256')!=rules['rules_sha256'] or t.get('rules_sha256')!=rules['rules_sha256'] or a.get('competition') not in ('largest','fastest') or a.get('competition')!=t.get('competition')):raise ValueError('Rules or competition acceptance mismatch')
    if (m['model_id']!=entry['model_id'] or m['model_id']!=candidate['model_id'] or m['scenario_id']!=candidate['scenario_id'] or request['target_repository']!='Burnament/'+m['model_id']):raise ValueError('Candidate identity mismatch')
    if (m['git_commit']=='0'*40 or request['target_commit']=='0'*40 or m['container_image'].endswith('0'*64) or any(i['sha256']=='0'*64 for i in m['inputs'])):raise ValueError('Placeholder execution provenance')
    comparison=m['parameters']['comparison']
    if (comparison.get('scenario_sha256')!=candidate['scenario_sha256'] or comparison.get('boundary_clipped') is not False or comparison.get('resolution_m')!=p['resolution_m']):raise ValueError('Scenario, resolution or boundary mismatch')
    if (m['measurement_crs']['code']!=candidate['measurement_epsg'] or candidate.get('review_status')!='approved' or candidate.get('additional_ignitions') is not False):raise ValueError('Unreviewed scenario or ignition protocol')
    c=m['parameters']['accounting'];compute=c['compute']
    if (c.get('review_status')!='approved' or compute.get('hardware_id')!=p['hardware_id'] or compute.get('device')!=p['device'] or compute.get('scope')!='native-local-process-tree' or not positive(compute.get('cpu_seconds')) or compute['cpu_seconds']>p['max_run_cpu_seconds']):raise ValueError('Incomplete, incompatible or over-budget native accounting')
    collection=json.loads((bundle/'perimeters.geojson').read_text())
    metrics=measure(collection,p,candidate['domain'])
    return entry|dict(metrics=metrics,cpu_seconds=compute['cpu_seconds'],manifest_sha256=digest(bundle/'manifest.json'),acceptance_sha256=digest(bundle/'acceptance.json'),geometry_sha256=digest(bundle/'perimeters.geojson'))


def evaluate(p,inventory,models,root,rules):
    validate_policy(p)
    candidates={x['candidate_id']:x for x in p['candidates']};runs=[];excluded=[];seen=set();paths=set()
    if inventory['schema_version']!='1.0.0':raise ValueError('Unknown inventory')
    model_ids={x['model_id'] for x in models}
    search={}
    for row in inventory['searches']:
        if row['model_id'] in search or row['model_id'] not in model_ids:raise ValueError('Repeated or unknown model search ledger')
        attempts=row['attempts'];ids=[a['candidate_id'] for a in attempts]
        if len(ids)!=len(set(ids)) or any(not positive(a['cpu_seconds']) for a in attempts):raise ValueError('Search attempts require unique IDs and measured CPU')
        if row.get('review_status')!='approved' or row.get('complete') is not True or len(attempts)>p['max_attempts_per_model'] or sum(a['cpu_seconds'] for a in attempts)>p['max_search_cpu_seconds']:raise ValueError('Incomplete or over-budget search ledger')
        search[row['model_id']]={a['candidate_id']:a for a in attempts}
    for e in inventory['submissions']:
        key=e['model_id'],e['candidate_id'];path=(Path(root)/e['bundle_path']).resolve()
        if key in seen or path in paths:raise ValueError('Reused candidate or bundle')
        seen.add(key);paths.add(path)
        try:
            candidate=candidates[e['candidate_id']]
            if e['model_id'] not in model_ids:raise ValueError('Unknown model')
            result=load(e,candidate,p,root,rules)
            attempt=search.get(e['model_id'],{}).get(e['candidate_id'])
            if not attempt or attempt.get('status')!='completed' or attempt.get('manifest_sha256')!=result['manifest_sha256'] or attempt['cpu_seconds']!=result['cpu_seconds']:raise ValueError('Candidate not bound to complete search ledger')
            runs.append(result)
        except (ValueError,KeyError,TypeError,OSError) as exc:excluded.append(e|dict(reason=str(exc)))
    boards={}
    for board,metric in [('largest','newly_burned_area_m2'),('fastest','fastest_equivalent_radius_m_s')]:
        rows=[]
        for model in models:
            choices=[r for r in runs if r['model_id']==model['model_id']]
            best=min(choices,key=lambda r:(-r['metrics'][metric],r['candidate_id'])) if choices else None
            rows.append(dict(model_id=model['model_id'],name=model['name'],value=best['metrics'][metric] if best else None,candidate_id=best['candidate_id'] if best else None,rank=None,status='eligible' if best and p['status']=='locked' else 'unranked'))
        if p['status']=='locked':
            previous=None;rank=None
            for i,row in enumerate(sorted((r for r in rows if r['value'] is not None),key=lambda r:(-r['value'],r['model_id'])),1):
                if previous is None or not math.isclose(row['value'],previous,rel_tol=0,abs_tol=1e-12):rank=i
                row['rank']=rank;previous=row['value']
        boards[board]=rows
    return dict(schema_version='1.0.0',analysis='extremes-v1',policy=p,policy_sha256=fingerprint(p),inventory_sha256=fingerprint(inventory),rules_sha256=rules['rules_sha256'],implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),boards=boards,runs=runs,exclusions=excluded,interpretation='Open-world simulation stress tests combine scenario selection and engine behavior; not historical predictive skill or real-world fire guidance.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=Path('.'));a=parser.parse_args(argv)
    read=lambda name:json.loads((a.root/name).read_text())
    report=evaluate(read('config/extremes.json'),read('evidence/extreme-submissions.json'),read('config/scoring.json')['models'],a.root,read('config/tournament-rules.json'))
    (a.root/'docs/scores/extremes.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
