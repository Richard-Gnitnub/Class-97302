"""Reopen a 97302 R13 master and verify fitted metal, removal, and edits in memory."""
import argparse
import hashlib
import json
from pathlib import Path
import FreeCAD as App
import Part

V=App.Vector


def overlap(a,b):
    return a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0.0


def moving(shape,delta):
    shifted=shape.copy()
    shifted.translate(delta)
    return shifted


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('master',type=Path)
    parser.add_argument('report',type=Path)
    args=parser.parse_args()
    digest=hashlib.file_digest(args.master.open('rb'),'sha256').hexdigest()
    doc=App.openDocument(str(args.master.resolve()))
    doc.recompute()
    result={'master_sha256':digest,'kernel':Part.OCC_VERSION,'freecad':App.Version()[:3],
            'service_sequence':'Remove chassis and both buffer-beam modules. Release the removable adhesive dot from each brass pin, withdraw the pins from below and slide the bonnet outwards by 3 mm or more. Grilles, handrails and face fittings attached to the bonnet move with it.',
            'distance_note':'Pin insertion uses the complete cylindrical swept volume. The bonnet axial extraction samples nine translation distances and checks the complete shell at each.',
            'ends':{},'parameter_tests':{},'pass':True}
    save=lambda: args.report.write_text(json.dumps(result,indent=2)+'\n')
    for end,sg in [('A',1),('B',-1)]:
        nose=doc.getObject('R13Bonnet'+end).Shape
        cab=doc.getObject('R13RetainedCab'+end).Shape
        inter=doc.getObject('Cab_'+end+'_Interior').Shape
        beam=doc.getObject('R12DonorBonnetBeam'+end).Shape
        beamdetail=doc.getObject('R08BeamDetail'+end).Shape
        pins={}
        local={'pins':pins,'withdrawal_checks':[],'sockets_mm':doc.R13BonnetSettings.SocketAllowance.Value}
        for side,ss in [('PlusY',1),('MinusY',-1)]:
            pin=doc.getObject('R13BonnetPin'+end+side).Shape
            center=pin.CenterOfMass
            expected=V(sg*93.88,sg*ss*13.7,25.)
            route=Part.makeCylinder(.3,26.90,V(expected.x,expected.y,0))
            captured=overlap(moving(pin,V(sg*.38,0,0)),cab)
            under={name:overlap(route,shape) for name,shape in [('cab',cab),('bonnet',nose),('interior',inter),('beam',beam),('beam_detail',beamdetail)]}
            gap=pin.distToShape(nose)[0]
            row={'centre_mm':list(center),'position_error_mm':(center-expected).Length,
                 'pin_bore_radial_gap_mm':gap,'pin_to_cab_bulkhead_mm':pin.distToShape(cab)[0],
                 'positive_capture_overlap_after_0.38mm_pull_mm3':captured,
                 'continuous_underside_pin_insertion_sweep_overlaps_mm3':under}
            row['fitted_assembly_overlap_mm3']={}
            for part in doc.AssembledParts.Group:
                if part.Name.startswith('R13BonnetPin') or not hasattr(part,'Shape'):
                    continue
                if part.Shape.BoundBox.intersect(pin.BoundBox):
                    row['fitted_assembly_overlap_mm3'][part.Name]=overlap(pin,part.Shape)
            row['pass']=max(row['fitted_assembly_overlap_mm3'].values(),default=0)<1e-6 and (center-expected).Length<1e-6 and abs(gap-.05)<1e-5 and captured>.01 and max(under.values())<1e-6
            result['pass'] &= row['pass']
            pins[side]=row
        for distance in [0.,.10,.25,.50,1.,1.5,2.,2.5,3.]:
            moved=moving(nose,V(sg*distance,0,0))
            cab_vol=overlap(moved,cab);inter_vol=overlap(moved,inter)
            row={'outward_mm':distance,'cab_overlap_mm3':cab_vol,'interior_overlap_mm3':inter_vol,
                 'beam_if_left_fitted_overlap_mm3':overlap(moved,beam)}
            row['pass_after_beam_removal']=cab_vol<1e-6 and inter_vol<1e-6
            result['pass'] &= row['pass_after_beam_removal']
            local['withdrawal_checks'].append(row)
        result['ends'][end]=local
        save()
    settings=doc.R13BonnetSettings
    def measure():
        shell=doc.R13BonnetA.Shape
        cab=doc.R13RetainedCabA.Shape
        wire=doc.R13BonnetPinAPlusY.Shape
        return {'slot_width_mm':doc.R13CabBulkheadSlotPlusY.Width.Value,
                'slot_height_mm':doc.R13CabBulkheadSlotPlusY.Height.Value,
                'wire_bore_gap_mm':wire.distToShape(shell)[0],'cab_volume_mm3':cab.Volume}
    baseline=measure()
    settings.SocketAllowance=0.30
    settings.PinBore=.80
    doc.recompute()
    changed=measure()
    settings.SocketAllowance=.20
    settings.PinBore=.70
    doc.recompute()
    restored=measure()
    good=abs(changed['slot_width_mm']-2.30)<1e-6 and abs(changed['slot_height_mm']-1.7)<1e-6 and abs(changed['wire_bore_gap_mm']-.10)<1e-5 and changed['cab_volume_mm3']<baseline['cab_volume_mm3']-.1 and all(abs(restored[k]-v)<1e-5 for k,v in baseline.items())
    result['parameter_tests']={'baseline':baseline,'edited':changed,'restored':restored,'pass':good}
    result['pass'] &= good
    save()
    App.closeDocument(doc.Name)
    if not result['pass']:
        raise SystemExit('Retention qualification failed. See the per-check evidence.')

if __name__=='__main__':
    main()
