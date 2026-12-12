"""Reuse measured STL files only after matching two installed native shapes."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import shutil
import FreeCAD as App
from print_r13 import native, sha


def signature(s):
    return hashlib.sha256(s.cleaned().exportBrepToString().encode()).hexdigest()


class NativeCache:
    def __init__(self, old_master, old_folder):
        self.folder=Path(old_folder)
        rows=json.loads((self.folder/'Meshes_all.json').read_text())
        self.original_sha256=sha(Path(old_master))
        if rows['source_sha256'] != self.original_sha256:
            raise ValueError("Cached geometry and source master differ")
        self.old=App.openDocument(str(Path(old_master).resolve()))
        self.rows=defaultdict(list)
        for row in rows['files']:
            self.rows[row['source']].append(row)
        self.tested={}

    def copy(self, dest, name, shape, source, purpose, folder, log):
        # Composite coupon construction is always rerun on the final master.
        if folder not in ('Resin_visible','FDM_structural') or name!=source:
            return False
        if source not in self.rows:
            return False
        old=self.old.getObject(source)
        if not old:
            return False
        rows=[r for r in self.rows[source] if r['folder']==folder]
        if not rows or any(r['result']!='PASS' for r in rows):
            return False
        if name in ('R13BonnetA','R13BonnetB') and not all('shoulder_readback' in r for r in rows):
            return False
        earlier=signature(native(old))
        current=signature(shape)
        if earlier != current:
            return False
        for r in rows:
            p=self.folder/r['file']
            if not p.is_file() or sha(p)!=r['sha256']:
                raise ValueError("Invalid previous STL for "+name)
        for r in rows:
            p=self.folder/r['file'];target=dest/r['file']
            target.parent.mkdir(exist_ok=True,parents=True)
            if p.resolve()!=target.resolve(): shutil.copyfile(p,target)
            item=r.copy()
            item.update(purpose=purpose,native_brep_sha256=current,
                        direct_native_brep_match_source_master_sha256=self.original_sha256)
            log.append(item)
            print('PASS',item['part'],'matched native BREP',flush=True)
        return True
