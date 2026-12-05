import copy
import pytest
from burnament_analytics.exploration import diagnostics


def probe():
    return dict(purpose='exploratory-native-idealized',officially_rankable=False,rows=[dict(time_s=i*60,area_m2=100*(i+1)**2,perimeter_m=40*(i+1),boundary_clipped=False) for i in range(6)],accounting=dict(compute=dict(cpu_seconds=1,wall_seconds=2)),limitations=[])


def test_unranked_anchored_diagnostic_and_unknown_skill():
    result=diagnostics(probe())
    assert result['sigma']==pytest.approx(.5) and result['intercept']==0
    assert result['distance_two_thirds']==pytest.approx(1/6)
    assert result['historical_skill'] is result['skill_per_cpu_hour'] is result['effective_parameter_count'] is None


@pytest.mark.parametrize('bad',['purpose','rankable','clock','negative','nan','shrink'])
def test_probe_rejections(bad):
    p=probe()
    if bad=='purpose':p['purpose']='tournament'
    elif bad=='rankable':p['officially_rankable']=True
    elif bad=='clock':p['rows'][1]['time_s']=0
    elif bad=='negative':p['rows'][0]['area_m2']=-1
    elif bad=='nan':p['rows'][0]['area_m2']=float('nan')
    else:p['rows'][-1]['area_m2']=1
    with pytest.raises(ValueError):diagnostics(p)


def test_short_or_censored_probe_does_not_get_slope():
    p=probe();p['rows']=p['rows'][:3];assert diagnostics(p)['sigma'] is None
    p=probe();p['rows'][-1]['boundary_clipped']=True;r=diagnostics(p)
    assert r['sigma'] is r['newly_burned_area_m2'] is r['fastest_equivalent_radius_m_s'] is None


def test_empty_initial_snapshot_cannot_claim_fastest():
    p=probe();p['rows'][0].update(area_m2=0,perimeter_m=0)
    assert diagnostics(p)['fastest_equivalent_radius_m_s'] is None


def test_probe_evaluation_recomputes_geometry_and_binds_costs(tmp_path):
    import hashlib,json
    from shapely.geometry import box,mapping
    from burnament_analytics.exploration import evaluate
    run=tmp_path/'elmfire/results/test/half-v0';output=run/'geometry-probe';output.mkdir(parents=True)
    p=probe();p.update(model_id='elmfire',candidate_id='half-v0',geometry_path='perimeters.geojson',coordinate_reference_system=dict(kind='local-cartesian',units='metre'))
    features=[dict(type='Feature',properties=dict(time_s=i*60),geometry=mapping(box(0,0,10*(i+1),10*(i+1)))) for i in range(6)]
    geometry=output/'perimeters.geojson';geometry.write_text(json.dumps(dict(type='FeatureCollection',coordinate_reference_system=p['coordinate_reference_system'],features=features)))
    native=run/'native-run.json';native.write_text(json.dumps(dict(status='completed',model_id='elmfire',accounting=p['accounting'])))
    p['geometry_sha256']=hashlib.sha256(geometry.read_bytes()).hexdigest();p['native_receipt_sha256']=hashlib.sha256(native.read_bytes()).hexdigest()
    record=output/'diagnostic.json';record.write_text(json.dumps(p));inventory=dict(entries=[dict(model_id='elmfire',candidate_id='half-v0',path=str(record.relative_to(tmp_path)))])
    result=evaluate(inventory,tmp_path);assert result['models'][0]['best_by_objective']['half']['value']==pytest.approx(0)
    p['rows'][1]['area_m2']+=1;record.write_text(json.dumps(p));assert 'differs from geometry' in evaluate(inventory,tmp_path)['exclusions'][0]['reason']
    p['rows'][1]['area_m2']-=1;p['accounting']['compute']['cpu_seconds']=0;record.write_text(json.dumps(p));assert 'accounting' in evaluate(inventory,tmp_path)['exclusions'][0]['reason']
