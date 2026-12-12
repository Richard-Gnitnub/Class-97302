"""Rebuild using the Python environment of the installed FreeCAD 1.1.x."""
import argparse, hashlib, os, runpy, shutil, sys, tempfile
from pathlib import Path
import FreeCAD,Part,PartDesign,Sketcher,Spreadsheet,Mesh
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('r12',type=Path)
 p.add_argument('output_folder',type=Path)
 args=p.parse_args()
 source=args.r12.resolve()
 if hashlib.sha256(source.read_bytes()).hexdigest()!='9e730f5fa13ba30e3efdd5d38340b2a4497f732876756b9f52eee6a9d3d3d99b':
  raise ValueError('Use the delivered R12 source specified in the engineering record')
 if FreeCAD.Version()[:2]!=['1','1']:raise ValueError('Use installed FreeCAD 1.1.x')
 output=args.output_folder.resolve(); output.mkdir(parents=True,exist_ok=True)
 target=output/'Class97302_Native_Modular_R13.FCStd'
 if target.exists():raise FileExistsError(target)
 with tempfile.TemporaryDirectory(prefix='97302-native-') as tmp:
  work=Path(tmp)
  native=work/'native_build'
  shutil.copytree(HERE/'native_build',native)
  candidate=work/'Native_macro_result.FCStd'
  os.environ['BR_97302_R12_MASTER']=str(source)
  os.environ['BR_97302_R13_OUTPUT']=str(candidate)
  runpy.run_path(str(native/'R13_Apply_Repair_GroupFix.FCMacro'),run_name='__main__')
  import final_assemble
  saved=sys.argv
  try:
   sys.argv=['final_assemble.py',str(candidate),str(source),str(target),'--record',str(work/'build.json')]
   final_assemble.main()
  finally:sys.argv=saved
  shutil.copy2(work/'build.json',output/'R13_native_build.json')
 print(target,flush=True)
if __name__=='__main__':main()
