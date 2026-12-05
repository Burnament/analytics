"""Describe bounded native probes; never admit them to official scoreboards."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from .scoring import origin_fit
from shapely.geometry import shape


def diagnostics(record):
    if record['purpose']!='exploratory-native-idealized' or record['officially_rankable'] is not False:raise ValueError('Probe must be explicitly unranked')
    rows=record['rows'];times=[r['time_s'] for r in rows]
    if not rows or times!=sorted(set(times)):raise ValueError('Probe times must be sorted and unique')
    for row in rows:
        if any(type(row[k]) not in (int,float) or not math.isfinite(row[k]) or row[k]<0 for k in ['time_s','area_m2','perimeter_m']):raise ValueError('Invalid probe metrics')
    if any(b['area_m2']+1e-8<a['area_m2'] for a,b in zip(rows,rows[1:])):raise ValueError('Noncumulative probe geometry')
    reasons=[];clipped=any(r['boundary_clipped'] for r in rows)
    if clipped:reasons.append('Boundary-censored output')
    retained=[r for r in rows if r['area_m2']>0 and r['perimeter_m']>0]
    slope=None;ratio=None
    if retained:
        ratio=max(r['area_m2'] for r in retained)/min(r['area_m2'] for r in retained)
        if len(retained)>=6 and ratio>=10 and not clipped:
            anchor=retained[0];slope=origin_fit([math.log(r['area_m2']/anchor['area_m2']) for r in retained],[math.log(r['perimeter_m']/anchor['perimeter_m']) for r in retained])['sigma']
        else:reasons.append('Scaling needs six nonempty snapshots and tenfold area span without clipping')
    fastest=max(((math.sqrt(b['area_m2']/math.pi)-math.sqrt(a['area_m2']/math.pi))/(b['time_s']-a['time_s']) for a,b in zip(rows,rows[1:])),default=None)
    if not rows[0]['area_m2']:fastest=None;reasons.append('Empty time-zero footprint; ignition and growth cannot be separated for a fastest claim')
    if rows[0]['area_m2']>900:reasons.append('Initial footprint exceeds proposed 900 m² cap')
    return dict(sigma=slope,intercept=0,scaling_area_ratio=ratio,distance_half=abs(slope-.5) if slope is not None else None,distance_two_thirds=abs(slope-2/3) if slope is not None else None,
                newly_burned_area_m2=rows[-1]['area_m2']-rows[0]['area_m2'] if not clipped else None,
                fastest_equivalent_radius_m_s=fastest if not clipped else None,initial_area_m2=rows[0]['area_m2'],final_area_m2=rows[-1]['area_m2'],horizon_s=rows[-1]['time_s'],
                cpu_seconds=record['accounting']['compute']['cpu_seconds'],wall_seconds=record['accounting']['compute']['wall_seconds'],
                scientific_skill=None,historical_skill=None,effective_parameter_count=None,skill_per_cpu_hour=None,limitations=reasons+record['limitations'])


def evaluate(inventory,root):
    root=Path(root).resolve();runs=[];excluded=[]
    for entry in inventory['entries']:
        path=(root/entry['path']).resolve()
        try:
            if not path.is_relative_to(root):raise ValueError('Probe escapes evidence root')
            record=json.loads(path.read_text());geometry=path.parent/record['geometry_path'];native=path.parent.parent/'native-run.json'
            if not geometry.resolve().is_relative_to(path.parent) or hashlib.sha256(geometry.read_bytes()).hexdigest()!=record['geometry_sha256']:raise ValueError('Probe geometry checksum mismatch')
            if hashlib.sha256(native.read_bytes()).hexdigest()!=record['native_receipt_sha256']:raise ValueError('Native receipt checksum mismatch')
            measured=json.loads(native.read_text())
            if measured['status']!='completed' or measured['model_id']!=entry['model_id'] or measured['accounting']!=record['accounting']:raise ValueError('Probe accounting or completion differs from native receipt')
            if record['model_id']!=entry['model_id'] or record['candidate_id']!=entry['candidate_id']:raise ValueError('Probe identity mismatch')
            collection=json.loads(geometry.read_text())
            if collection['coordinate_reference_system']!=record['coordinate_reference_system'] or record['coordinate_reference_system']['units']!='metre':raise ValueError('Probe coordinate semantics mismatch')
            if len(collection['features'])!=len(record['rows']):raise ValueError('Probe snapshot count mismatch')
            for feature,row in zip(collection['features'],record['rows'],strict=True):
                g=shape(feature['geometry']) if feature['geometry'] else None
                if g is not None and (g.geom_type not in ('Polygon','MultiPolygon') or not g.is_valid):raise ValueError('Invalid probe geometry')
                if feature['properties']['time_s']!=row['time_s']:raise ValueError('Probe clock mismatch')
                for field,value in [('area_m2',float(g.area) if g else 0.),('perimeter_m',float(g.length) if g else 0.)]:
                    if not math.isclose(row[field],value,rel_tol=1e-10,abs_tol=1e-8):raise ValueError('Claimed probe metric differs from geometry')

            runs.append(entry|dict(metrics=diagnostics(record),record_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),native_receipt_sha256=record['native_receipt_sha256'],geometry_sha256=record['geometry_sha256']))
        except (ValueError,KeyError,TypeError,OSError) as exc:excluded.append(entry|dict(reason=str(exc)))
    models=[]
    fields={'half':('distance_half',1),'two_thirds':('distance_two_thirds',1),'largest':('newly_burned_area_m2',-1),'fastest':('fastest_equivalent_radius_m_s',-1),'compute':('cpu_seconds',1)}
    for model in sorted({e['model_id'] for e in inventory['entries']}):
        best={}
        for objective,(field,direction) in fields.items():
            choices=[r for r in runs if r['model_id']==model and r['candidate_id'].startswith(objective+'-') and r['metrics'][field] is not None]
            winner=min(choices,key=lambda r:(direction*r['metrics'][field],r['candidate_id'])) if choices else None
            best[objective]=dict(candidate_id=winner['candidate_id'],metric=field,value=winner['metrics'][field]) if winner else None
        models.append(dict(model_id=model,attempts=sum(r['model_id']==model for r in runs),best_by_objective=best,officially_rankable=False))
    return dict(schema_version='1.0.0',analysis='exploratory-native-search-v1',officially_rankable=False,interpretation='Per-model bounded idealized probes only. Different horizons, input assumptions and hardware are not an official cross-model competition; no historical or ROI score is inferred.',models=models,runs=runs,exclusions=excluded,
                deferred=[dict(model_id='wfds',reason='Verified heat-transfer component has no wildfire perimeter benchmark adapter'),dict(competition='historical',reason='Aligned predictive fuel/forcing/ignition inputs and held-out observed sequences are not curated'),dict(competition='efficiency',reason='Reviewed complete parameter inventories and matched historical skill are unavailable')])


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inventory',type=Path,required=True);p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args(argv)
    if a.output.exists():raise FileExistsError('Preserve prior exploration reports')
    result=evaluate(json.loads(a.inventory.read_text()),a.root);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
