"""Run with system Python, supplying installed FreeCAD Python launcher, master FCStd, scratch folder and output JSON."""
import subprocess
import sys
from pathlib import Path

launcher, master, scratch, output = [Path(value).resolve() for value in sys.argv[1:]]
source = Path(__file__).resolve().parent
scratch.mkdir(parents=True, exist_ok=True)

def run(script,*args):
    subprocess.run([str(launcher),str(source/(script+'.py')),*map(str,args)],check=True)

run('sill_edit_capture',master,scratch)
for end in 'AB':
    run('sill_edit_solids',scratch,end)
run('sill_edit_surfaces',scratch)
run('sill_edit_trims',scratch)
run('sill_edit_axial',scratch)
run('sill_edit_wiper',master,scratch)
for stage in ('saved','trial1','restore1'):
    run('sill_edit_quadrature',scratch,stage)
run('sill_edit_report',scratch,output)
