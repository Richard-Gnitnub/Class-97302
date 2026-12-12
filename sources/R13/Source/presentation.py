"""Preserve R12 view styles and expose a complete native exploded arrangement."""
from pathlib import Path
from copy import deepcopy
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
import importlib.util
import json
import shutil

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'r13-inputs' / 'Class97302_Native_Modular_R12.FCStd'

def xml_groups(x):
    return {o.get('name'): [v.get('value') for v in g] for o in x.findall('./ObjectData/Object')
            if (g := o.find("./Properties/Property[@name='Group']/LinkList")) is not None}

def visible_names(path):
    with ZipFile(path) as z:
        x = ET.fromstring(z.read('Document.xml'))
        g = xml_groups(x)
        gui = ET.fromstring(z.read('GuiDocument.xml'))
    states = {v.get('name'): v.find("./Properties/Property[@name='Visibility']/Bool").get('value') == 'true'
              for v in gui.findall('./ViewProviderData/ViewProvider') if v.find("./Properties/Property[@name='Visibility']/Bool") is not None}
    members = {n for group in g.values() for n in group}
    out = []
    def walk(n):
        if not states.get(n) or n in out:
            return
        if n in g:
            for ch in g[n]: walk(ch)
        else:
            out.append(n)
    for n in states:
        if n not in members: walk(n)
    return out

def explode_offset(obj):
    name = obj.Name.lower()
    bb = obj.Shape.BoundBox
    sx = 1 if bb.Center.x > 0 else -1
    sy = 1 if bb.Center.y > 0 else -1
    if 'roof' in name: return (0, 0, 44 if 'grille' in name else 32)
    if 'horn' in name or 'wiper' in name: return (sx*24, 0, 26)
    if 'nose' in name or 'bonnet' in name or 'faceequipment' in name or 'lampiron' in name:
        if 'beam' not in name:
            return (sx*(58 if 'faceequipment' in name or 'lampiron' in name else 49), sy*4 if ('grille' in name or 'rail' in name) else 0, 9)
    if 'cab' in name and 'interior' in name: return (sx*22, 0, 0)
    if 'cab' in name or 'doorrail' in name or 'glazing' in name and 'body' not in name:
        return (sx*22, sy*5 if 'seal' in name or 'glazing' in name or 'rail' in name else 0, 17)
    if 'buffer' in name or 'beam' in name: return (sx*(65 if 'buffer_' in name else 55), 0, -11)
    if 'nameplate' in name or 'insert' in name or 'glazing_body' in name: return (0, sy*11, 8)
    if 'bodyfinished' in name: return (0, 0, 8)
    if 'sideframe' in name or 'brake_cylinder' in name: return (sx*4, sy*11, -23)
    if 'r11_a_' in name or 'r11_b_' in name or 'bogie' in name: return (sx*4, 0, -25)
    if 'tank' in name or 'motor_tray' in name: return (0, 0, -30)
    if 'key_' in name: return (sx*9, 0, 0)
    return (0, 0, -9)

def add_exploded(doc, original_visible):
    import FreeCAD as A
    old_groups = ['AssembledParts','FinishReferences']
    with ZipFile(BASE) as z: previous = xml_groups(ET.fromstring(z.read('Document.xml')))
    old_members = {n for g in old_groups for n in previous[g]}
    candidates = [doc.getObject(n) for n in original_visible if n not in old_members]
    candidates += [c for g in old_groups for c in doc.getObject(g).Group
                   if c.Name in original_visible or c.Name not in old_members]
    group = doc.addObject('App::DocumentObjectGroup','R13ExplodedAssembly')
    group.Label = 'R13 exploded arrangement'
    links = []
    for obj in candidates:
        if obj is None or not hasattr(obj, 'Shape') or obj.Shape.isNull(): continue
        offset = A.Vector(*explode_offset(obj))
        link = doc.addObject('App::Link','R13X_'+obj.Name)
        link.setLink(obj)
        link.LinkTransform = True
        link.LinkPlacement = A.Placement(offset, A.Rotation())
        link.Label = obj.Label
        group.addObject(link)
        link.Visibility = False
        links.append((link,obj,offset))
    group.Visibility = False
    doc.recompute()
    failures = []
    for link,obj,offset in links:
        delta = link.Shape.BoundBox.Center - obj.Shape.BoundBox.Center - offset
        if delta.Length > 0.002: failures.append((obj.Name,delta.Length))
    if failures: raise ValueError(f'Exploded link transforms: {failures[:10]}')
    return {'count':len(links),'links':[x.Name for x,_,_ in links]}

def style(source, headless, output):
    with ZipFile(source) as old, ZipFile(headless) as new:
        original = ET.fromstring(old.read('GuiDocument.xml'))
        g = original.find('ViewProviderData')
        providers = {o.get('name'):o for o in g}
        xm = ET.fromstring(new.read('Document.xml'))
        old_groups = xml_groups(ET.fromstring(old.read('Document.xml')))
        new_groups = xml_groups(xm)
        active = {n for k in ('AssembledParts','FinishReferences') for n in new_groups[k]}
        before = {n for k in ('AssembledParts','FinishReferences') for n in old_groups[k]}
        newtypes = {v.get('name'):v.get('type') for v in xm.findall('./Objects/Object')}
        orig_names = set(providers)
        def visibility(node,val):
            props=node.find('Properties')
            prop = props.find("Property[@name='Visibility']")
            if prop is None:
                prop = ET.SubElement(props,'Property',name='Visibility',type='App::PropertyBool',status='1')
                ET.SubElement(prop,'Bool')
            prop[0].set('value','true' if val else 'false')
            props.set('Count',str(len(props)))
        for n in before-active:
            if n in providers: visibility(providers[n],False)
        for n,k in newtypes.items():
            if n in providers: continue
            if k=='App::Link': template='R12CabB'
            elif k.startswith('Part::') and n in active: template='R12CabA'
            else: template=None
            if template:
                node=deepcopy(providers[template])
            else:
                node=ET.Element('ViewProvider',expanded='0',treeRank='-1')
                ET.SubElement(node,'Properties',Count='0',TransientCount='0')
            node.set('name',n)
            visibility(node,n in active)
            g.append(node)
        for n in orig_names-newtypes.keys(): g.remove(providers[n])
        g.set('Count',str(len(g)))
        extras={}
        for node in g:
            for ref in node.findall('.//*[@file]'):
                path=ref.get('file')
                if not path:continue
                if path not in old.namelist(): raise ValueError(path)
                target='R13GUI_'+path if path in new.namelist() else path
                extras[target]=path
                ref.set('file',target)
        with ZipFile(output,'w',compression=ZIP_DEFLATED,compresslevel=3) as out:
            for e in new.infolist():
                if e.filename=='GuiDocument.xml': continue
                with new.open(e) as a,out.open(e.filename,'w') as b: shutil.copyfileobj(a,b,1024*1024)
            out.writestr('GuiDocument.xml',ET.tostring(original,encoding='utf-8',xml_declaration=True))
            for target,path in extras.items():out.writestr(target,old.read(path))
        with ZipFile(output) as out:
            assert out.testzip() is None
            assert all((out.getinfo(e.filename).CRC,out.getinfo(e.filename).file_size)==(e.CRC,e.file_size) for e in new.infolist() if e.filename!='GuiDocument.xml')
        return {'providers':len(g),'appearance_resources':len(extras),'fitted_new':sorted(active-before),'retired':sorted(before-active),'native_bytes_preserved':True}
