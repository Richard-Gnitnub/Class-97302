"""Finish an R13 native macro result while retaining the edited FreeCAD feature trees."""
import argparse
import json
import sys
from pathlib import Path
import FreeCAD as A,Part,PartDesign,Sketcher,Spreadsheet,Mesh
import cab_repair,bonnet_repair,interfaces,sill_repair,presentation
from presentation import add_exploded,visible_names,style

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path,help='Saved native result from the R13 repair macro')
    cli.add_argument('r12',type=Path,help='Original saved R12, including its GUI appearance')
    cli.add_argument('output',type=Path)
    cli.add_argument('--stage',action='store_true',help='Input already has R13 lower-sill and bonnet edits')
    cli.add_argument('--record',type=Path,required=True)
    ns=cli.parse_args()
    src,old,out=(p.resolve() for p in (ns.source,ns.r12,ns.output))
    if out.exists() or out in (src,old): raise ValueError('Use a fresh R13 output path')
    presentation.BASE=old
    d=A.openDocument(str(src))
    def perform(name,fn):
        print('Applying',name,flush=True)
        fn(d)
    if not ns.stage:
        perform('registered sill sections',sill_repair.apply)
        perform('donor lower roll, tongues and retaining pins',bonnet_repair.apply)
    perform('cab quarter-light parent geometry',cab_repair.apply)
    import face_repair,face_units
    perform('marker surround stock registration',face_repair.apply)
    perform('motor, wire and swept envelope interfaces',interfaces.apply)
    perform('separate manufactured face units',face_units.apply)
    import interface_patch
    perform('inboard pivot bridges and aligned chassis fixings',interface_patch.apply)
    d.recompute()
    tips=[d.getObject(pre+e) for e in 'AB' for pre in ['R13RetainedCab','R13Bonnet']]
    print('Checking four fitted end shells',flush=True)
    for o in tips:
        if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids)!=1: raise ValueError(o.Name+' has an invalid shell')
        o.Shape.check(True)
    err=[(o.Name,o.State) for o in d.Objects if set(o.State)&{'Invalid','Error'}]
    if err:raise ValueError(err)
    focus=d.R13CabA
    focus.Label='Cab A | registered lower return both sides'
    focus.R13Status='R13 lower-return parent of the fitted cab. See accompanying checks for digital and physical status.'
    d.R13CabB.Label='Cab B | registered lower return, rotated instance'
    d.Label='97302 Super Slug | R13'
    d.Comment='OO 1:76.2. Native editable 97302 assembly. Units mm, Z=0 at railhead. Refer to the R13 engineering record for measured interfaces and physical trials.'
    if hasattr(d,'ExplodedParts'):d.ExplodedParts.Label='Earlier exploded arrangement | retained construction'
    exploded=add_exploded(d,visible_names(old))
    print('Saving',len(d.Objects),'objects',flush=True)
    tmp=ns.record.parent/'R13_headless.FCStd'
    d.saveAs(str(tmp.resolve()))
    A.closeDocument(d.Name)
    print('Preserving fitted R12 camera and appearance',flush=True)
    styled=style(old,tmp,out)
    ns.record.write_text(json.dumps({'source':src.name,'source_R12':old.name,'output':out.name,'FreeCAD':A.Version(),'OCCT':Part.OCC_VERSION,'exploded':exploded,'styled':styled},indent=2)+'\n')
    print('Saved',out,flush=True)
if __name__=='__main__':main()
