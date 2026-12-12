"""Report the actual independent R13 end-face resin pieces and their installed fit."""
from pathlib import Path
import hashlib,itertools,json,sys
import FreeCAD as App
import Part


def volume_common(a,b):
    return a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0.


def checked(shape):
    try:
        message=shape.check(True)
        return 'PASS' if not message else str(message)
    except Exception as exc:
        return str(exc)


def main(file,output):
    file=Path(file).resolve();output=Path(output).resolve()
    model=App.openDocument(str(file))
    with file.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    result={'sha256':digest,'pass':True,'ends':{}}
    for end in 'AB':
        group=model.getObject('R12FaceEquipment'+end)
        bonnet=model.getObject('R13Bonnet'+end).Shape
        parts=[]
        pair=[]
        for obj in group.Links:
            shape=obj.Shape
            overlap=volume_common(shape,bonnet)
            item={'name':obj.Name,'volume_mm3':shape.Volume,'solids':len(shape.Solids),
                  'ordinary':shape.isValid(),'extended':checked(shape),'overlap_with_bonnet_mm3':overlap}
            item['pass']=item['solids']==1 and item['ordinary'] and item['extended']=='PASS' and overlap<1e-6
            result['pass'] &= item['pass']
            parts.append(item)
        for a,b in itertools.combinations(group.Links,2):
            vol=volume_common(a.Shape,b.Shape)
            pair.append({'parts':[a.Name,b.Name],'overlap_mm3':vol})
            result['pass'] &= vol<1e-6
        strict=checked(group.Shape)
        acceptable=strict=='PASS' and len(group.Shape.Solids)==9 and len(parts)==9
        result['pass'] &= acceptable
        result['ends'][end]={'separate_fitted_solids':len(group.Shape.Solids),'fitted_combination_extended':strict,
                             'components':parts,'all_pairs':pair}
        output.write_text(json.dumps(result,indent=2)+'\n')
    App.closeDocument(model.Name)
    if not result['pass']:raise SystemExit('Face unit verification failed')

if __name__=='__main__':main(*sys.argv[1:])
