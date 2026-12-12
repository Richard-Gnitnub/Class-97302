"""Package stock Bambu X1C 0.2 mm PLA profiles with the final fit plates and reslice."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
import xml.etree.ElementTree as ET

NAMES={'machine':'Bambu Lab X1 Carbon 0.2 nozzle','filament':'Generic PLA @0.2 nozzle',
       'process':'0.08mm Standard @BBL X1C 0.2 nozzle'}

def preset(base,kind,name):
    folder=base/kind
    data=json.loads((folder/(name+'.json')).read_text())
    parent=data.pop('inherits',None)
    result=preset(base,kind,parent) if parent else {}
    for fragment in data.pop('include',[]):
        obj=json.loads((folder/(fragment+'.json')).read_text())
        result.update({k:v for k,v in obj.items() if k not in ('type','name','from')})
    result.update(data)
    return result

def run(cli,profiles,plate_root,dest,working):
    dest.mkdir(exist_ok=True,parents=True)
    results=[]
    for src in sorted(plate_root.glob('*.3mf')):
        folder=working/src.stem
        folder.mkdir(parents=True,exist_ok=True)
        for k,n in NAMES.items():
            profile=preset(profiles,k,n)
            profile.update(name=n,**{'from':'User'},inherits=n,curr_bed_type='Textured PEI Plate')
            if k=='process':
                # The stock floating-shell generator logged clipping errors on the
                # bearing carrier. Conventional solid infill produced clean slices.
                profile.update(print_settings_id=n,enable_prime_tower='0',wall_loops='4',
                               detect_floating_vertical_shell='0',sparse_infill_pattern='gyroid',
                               enable_support='1' if src.name.startswith(('02','03')) else '0')
                if src.name.startswith(('02','03')):
                    profile.update(support_type='normal(auto)',support_on_build_plate_only='1',support_style='snug',
                                   support_threshold_angle='45')
            elif k=='filament': profile.update(inherits='',filament_settings_id=[n],filament_colour=['#888888'])
            else: profile.update(printer_settings_id=n,extruder_nozzle_diameter='0.2')
            (folder/(k+'.json')).write_text(json.dumps(profile))
        name='R13_X1C_'+src.name
        project=dest/name
        args=[cli,'--load-settings',str(folder/'machine.json')+';'+str(folder/'process.json'),'--load-filaments',str(folder/'filament.json'),
              '--arrange','0','--orient','0','--export-3mf',name,'--outputdir',str(dest),str(src)]
        proc=subprocess.run(args,capture_output=True,text=True)
        (folder/'export.log').write_text(proc.stdout+proc.stderr)
        if proc.returncode!=0 or not project.is_file():raise RuntimeError('Failed project export '+name)
        # Headless Bambu 2.9 omits model_instance records from direct 3MF export.
        # Restore one instance on plate 1 per actual build item. Leave all meshes,
        # transforms and printable flags from the native Bambu project untouched.
        fixed=folder/'assigned.3mf'
        with ZipFile(project) as original, ZipFile(fixed,'w',ZIP_DEFLATED) as updated:
            for entry in original.infolist():
                data=original.read(entry)
                if entry.filename=='Metadata/model_settings.config':
                    xml=ET.fromstring(data);plate_node=xml.find('plate')
                    if not list(plate_node.findall('model_instance')):
                        for i,obj in enumerate(xml.findall('object'),1):
                            instance=ET.SubElement(plate_node,'model_instance')
                            for key,value in [('object_id',obj.get('id')),('instance_id','0'),('identify_id',str(i))]:
                                ET.SubElement(instance,'metadata',key=key,value=value)
                    data=ET.tostring(xml,encoding='utf-8',xml_declaration=True)
                updated.writestr(entry,data)
        sibling = project.with_suffix('.assigned.tmp')
        shutil.copyfile(fixed,sibling)
        sibling.replace(project)
        # Confirm the exact project can reopen and slice without external presets.
        result=subprocess.run([cli,'--arrange','0','--orient','0','--slice','1','--outputdir',str(folder),str(project)],
                              capture_output=True,text=True)
        transcript=result.stdout+result.stderr
        (folder/'slice.log').write_text(transcript)
        summary=json.loads((folder/'result.json').read_text())
        if not summary.get('sliced_plates'): raise ValueError(summary.get('error_string',summary))
        plate=summary['sliced_plates'][0]
        gcode=(folder/'plate_1.gcode').read_bytes()
        if result.returncode or summary['return_code'] or not gcode or plate.get('warning_message'):
            raise RuntimeError('Check re-slice '+name+': '+str(plate.get('warning_message')))
        with ZipFile(project) as z:
            settings=json.loads(z.read('Metadata/project_settings.config'))
        results.append({'file':name,'sha256':hashlib.sha256(project.read_bytes()).hexdigest(),
            'BambuStudio':'2.9.2.62','machine':NAMES['machine'],'process':NAMES['process'],'filament':NAMES['filament'],
            'layer_height_mm':summary['layer_height'],'walls':summary['wall_loops'],'project_support':settings.get('enable_support'),
            'slicer_return_code':summary['return_code'],'slicer_warning':plate.get('warning_message'),
            'slicer_error_lines':[line for line in transcript.splitlines() if '[error]' in line],
            'facets':plate['triangle_count'],'extrusion_gcode_bytes':len(gcode),'gcode_sha256':hashlib.sha256(gcode).hexdigest(),
            'predicted_filament_g':round(plate['filaments'][0]['total_used_g'],3),'predicted_total_minutes':round(plate['total_predication']/60,1),
            'physical_print':'NOT RUN'})
        print(results[-1],flush=True)
    (dest/'result.json').unlink(missing_ok=True)
    (dest/'X1C_plate_readback.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cli');p.add_argument('profiles',type=Path);p.add_argument('source',type=Path)
    p.add_argument('out',type=Path);p.add_argument('scratch',type=Path);a=p.parse_args()
    run(a.cli,a.profiles,a.source.resolve(),a.out.resolve(),a.scratch.resolve())
