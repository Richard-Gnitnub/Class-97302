"""Read-only digital checks of the saved R13. No saves after parameter trials."""
import hashlib,json,sys
from pathlib import Path
import FreeCAD as A, Part, PartDesign, Sketcher, Spreadsheet, Mesh
from sill_probe import section,extremes
from presentation import visible_names

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def error_states(d):
    return [{'name':o.Name,'state':list(o.State)} for o in d.Objects if set(o.State) & {'Invalid','Error'}]

def strict(s):
    try: return s.check(True) or 'PASS'
    except Exception as ex:return str(ex)

def same_material(baseline, restored):
    """Compare native solids in both directions when default mass quadrature differs."""
    def residue(first, second):
        cut=first.cut(second)
        return {'solids':len(cut.Solids),'faces':len(cut.Faces),'volume_mm3':cut.Volume}
    return {'initial_minus_restored':residue(baseline,restored),
            'restored_minus_initial':residue(restored,baseline),
            'restored_extended':strict(restored)}

def main(path,out):
    summary={'release_file':path.name,'sha256':digest(path),'FreeCAD':A.Version(),'OpenCASCADE':Part.OCC_VERSION,'units':'millimetres','physical_trials':'Outstanding'}
    d=A.openDocument(str(path))
    assembly=d.AssembledParts.Group
    print('Full ordinary document recompute',flush=True)
    summary['full_document_recompute_count']=d.recompute()
    shellnames=[pre+e for e in 'AB' for pre in ['R13RetainedCab','R13Bonnet']]
    summary['forced_tip_recompute_count']=d.recompute([d.getObject(n) for n in shellnames],True)
    summary['native_errors']=error_states(d)
    print('Ordinary fitted geometry and critical extended checks',flush=True)
    visible=[d.getObject(n) for n in visible_names(path)]
    checks=[]
    for obj in visible:
        if obj is None or not hasattr(obj,'Shape'):continue
        shape=Part.getShape(obj,transform=True)
        if shape.isNull():continue
        row={'part':obj.Name,'valid':shape.isValid(),'solid_count':len(shape.Solids),'volume_mm3':shape.Volume}
        if obj.Name in shellnames or obj.Name.startswith(('R12_Finish_Glazing_','R13BonnetPin','R12DonorBonnetBeam')):
            row['extended_bop']=strict(shape)
        checks.append(row)
    summary['fitted_shapes']=checks
    summary['ordinary_failures']=[r['part'] for r in checks if not r['valid'] or r['solid_count']<1 or r['volume_mm3']<=0]
    summary['extended_failures']=[(r['part'],r['extended_bop']) for r in checks if r.get('extended_bop','PASS')!='PASS']
    summary['extended_count']=sum('extended_bop' in r for r in checks)
    summary['presentation']={'fitted_shapes':len(checks),'exploded_instances':len(d.R13ExplodedAssembly.Group),'panes':sum(r['part'].startswith('R12_Finish_Glazing_') for r in checks)}
    summary['engineering_trials']=[]
    for settings,control,test,parts in [
        (d.R13SillSettings,'LateralAllowance',0.05,['R13RetainedCabA','R13RetainedCabB']),
        (d.R13BonnetSettings,'SocketAllowance',0.30,['R13RetainedCabA','R13RetainedCabB']),
        (d.R13BonnetSettings,'PinStock',0.55,[o.Name for o in assembly if o.Name.startswith('R13BonnetPin')])]:
        original=getattr(settings,control).Value
        def state():return {n:d.getObject(n).Shape.Volume for n in parts}
        initial=state()
        original_shapes={n:d.getObject(n).Shape.copy() for n in parts}
        print('Trial',control,flush=True)
        setattr(settings,control,test)
        touched=d.recompute()
        changed=state()
        errors=error_states(d)
        setattr(settings,control,original)
        restored_count=d.recompute()
        final=state()
        mass_restored=all(abs(final[n]-initial[n])<1e-4 for n in parts)
        material_checks={}
        if not mass_restored:
            for name in parts:
                material_checks[name]=same_material(original_shapes[name],d.getObject(name).Shape)
        def material_matches(r):
            return r['restored_extended']=='PASS' and all(r[direction]['solids']==0 and r[direction]['faces']==0 for direction in ('initial_minus_restored','restored_minus_initial'))
        restored=mass_restored or (bool(material_checks) and all(material_matches(r) for r in material_checks.values()))
        ok=parts and all(abs(changed[n]-initial[n])>1e-5 for n in parts) and restored and not errors and not error_states(d)
        summary['engineering_trials'].append({'property':settings.Name+'.'+control,'original_mm':original,'trial_mm':test,'initial_volumes':initial,'trial_volumes':changed,'restored_volumes':final,'recomputed_count':[touched,restored_count],'errors':errors,'default_volume_comparison_restored':mass_restored,'two_way_material_comparisons':material_checks,'passed':bool(ok)})
        out.write_text(json.dumps(summary,indent=2))
    A.closeDocument(d.Name)
    summary['source_unchanged_after_trials']=digest(path)==summary['sha256']
    out.write_text(json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':main(*map(lambda p:Path(p).resolve(),sys.argv[1:]))
