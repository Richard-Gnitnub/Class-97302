"""Edit the four bridge fixing centres in a reopened R13 model, restore and close without saving."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import FreeCAD as App
import Part, PartDesign, Sketcher, Spreadsheet

TOL=1e-6

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def bores(solid, x, y, radius):
    measured=[]
    for face in solid.Faces:
        surface=face.Surface
        if not isinstance(surface,Part.Cylinder) or abs(surface.Radius-radius)>TOL or abs(abs(surface.Axis.z)-1)>TOL:
            continue
        c=surface.Center
        if abs(c.x-x)<.01 and abs(c.y-y)<.25:
            measured.append([c.x,c.y])
    if not measured or any(math.dist(m,measured[0])>TOL for m in measured):
        raise ValueError(f'Could not resolve one physical fixing axis near ({x},{y})')
    return measured[0]

def state(doc):
    data={'parameter_mm':doc.R13BridgeMountSettings.FixingHalfCentres.Value,'fixings':{},'ordinary':{}}
    for end,source in [('A','B'),('B','A')]:
        bridge=doc.getObject('R11RevisedPivot_Bridge_'+end)
        chassis=doc.getObject('Chassis_'+end+'_Final')
        checked=[bridge,chassis]
        for side in 'LR':
            hole,pocket,boss=[doc.getObject(n+source+side) for n in ('BridgeFixHole','BridgeNutPocket','BridgeNutBoss')]
            checked.extend([hole,pocket,boss])
            h=hole.Shape.CenterOfMass
            p=pocket.Shape.CenterOfMass
            b=boss.Shape.CenterOfMass
            axes={'finished_bridge_bore':bores(bridge.Shape,h.x,h.y,hole.Radius.Value),
                  'finished_chassis_bore':bores(chassis.Shape,h.x,h.y,hole.Radius.Value),
                  'screw_tool':[h.x,h.y],'nut_trap_tool':[p.x,p.y],'nut_boss_stock':[b.x,b.y]}
            data['fixings'][end+side]={'axes_x_y_mm':axes,'maximum_misalignment_mm':max(math.dist(pair,axes['screw_tool']) for pair in axes.values())}
        for obj in checked:
            s=obj.Shape
            data['ordinary'][obj.Name]={'single_positive_valid_solid':len(s.Solids)==1 and s.Volume>0 and s.isValid(),'volume_mm3':s.Volume}
    data['native_errors']=[o.Name for o in doc.Objects if set(o.State)&{'Error','Invalid'}]
    return data

def run(src,out):
    sha=digest(src)
    doc=App.openDocument(str(src.resolve()))
    result={'master_name':src.name,'master_sha256':sha,'FreeCAD':App.Version()[:3],'OCCT':Part.OCC_VERSION,'parameter':'R13BridgeMountSettings.FixingHalfCentres',
            'measurement':'Cylinder axes read from cylindrical bore faces in both finished bridge and chassis solids. Screw cutter, hexagonal nut trap cutter and matching nut boss stock independently measured at their solid centroids. XY dimensions in millimetres.'}
    ctl=doc.R13BridgeMountSettings
    value=ctl.FixingHalfCentres.Value
    try:
        result['baseline_recompute']=doc.recompute()
        result['baseline']=state(doc)
        ctl.FixingHalfCentres=value+.10
        result['trial_recompute']=doc.recompute()
        result['trial']=state(doc)
    finally:
        ctl.FixingHalfCentres=value
        result['restore_recompute']=doc.recompute()
        result['restored']=state(doc)
        App.closeDocument(doc.Name)
    result['movements']={}
    ok=True
    for fid,f0 in result['baseline']['fixings'].items():
        a0=f0['axes_x_y_mm']
        a1=result['trial']['fixings'][fid]['axes_x_y_mm']; a2=result['restored']['fixings'][fid]['axes_x_y_mm']
        dy=math.copysign(.10,a0['finished_bridge_bore'][1])
        diffs={k:[a1[k][0]-a0[k][0],a1[k][1]-a0[k][1]] for k in a0}
        restore=max(math.dist(a2[k],a0[k]) for k in a0)
        this=all(math.dist(v,[0,dy])<TOL for v in diffs.values()) and restore<TOL
        result['movements'][fid]={'expected_dy_mm':dy,'actual_dx_dy_mm':diffs,'maximum_restoration_error_mm':restore,'pass':this}
        ok &= this
    for key in ('baseline','trial','restored'):
        checked=result[key]
        ok &= not checked['native_errors'] and all(v['single_positive_valid_solid'] for v in checked['ordinary'].values()) and all(v['maximum_misalignment_mm']<TOL for v in checked['fixings'].values())
    restored_volume=max(abs(result['baseline']['ordinary'][n]['volume_mm3']-obj['volume_mm3']) for n,obj in result['restored']['ordinary'].items())
    result['maximum_restored_volume_delta_mm3']=restored_volume
    result['saved_file_sha256_after']=digest(src)
    result['master_bytes_unchanged']=result['saved_file_sha256_after']==sha
    result['pass']=bool(ok and restored_volume<1e-5 and result['master_bytes_unchanged'])
    out.write_text(json.dumps(result,indent=2)+'\n')
    print('Bridge centres trial and restoration passed:',result['pass'],flush=True)
    return result['pass']

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('source',type=Path);args.add_argument('record',type=Path);a=args.parse_args()
    if not run(a.source,a.record):raise SystemExit(1)
