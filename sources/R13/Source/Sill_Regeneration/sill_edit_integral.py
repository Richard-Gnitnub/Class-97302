"""Query the installed Open CASCADE DRAW adaptive volume integrators via their Tcl commands."""
import ctypes as C,sys,os
from pathlib import Path
draw=C.CDLL('libTKDraw.so',mode=C.RTLD_GLOBAL);top=C.CDLL('libTKTopTest.so',mode=C.RTLD_GLOBAL)
def fn(lib,name,typ,args):
 f=getattr(lib,name);f.restype=typ;f.argtypes=args;return f
di=fn(draw,'_ZN4Draw14GetInterpretorEv',C.c_void_p,[])()
fn(draw,'_ZN16Draw_Interpretor4InitEv',None,[C.c_void_p])(di)
for lib,n in [(draw,'_ZN4Draw13BasicCommandsER16Draw_Interpretor'),(draw,'_ZN5DBRep13BasicCommandsER16Draw_Interpretor'),(top,'_ZN8BRepTest13GPropCommandsER16Draw_Interpretor')]:
 fn(lib,n,None,[C.c_void_p])(di)
eval_=fn(draw,'_ZN16Draw_Interpretor4EvalEPKc',C.c_int,[C.c_void_p,C.c_char_p]);res=fn(draw,'_ZNK16Draw_Interpretor6ResultEv',C.c_char_p,[C.c_void_p])
def run(cmd):
 code=eval_(di,cmd.encode());s=res(di).decode();print(cmd[:112],code,s[:500],flush=True);return code,s
if __name__=='__main__':
 for cmd in sys.argv[1:]:run(cmd)
