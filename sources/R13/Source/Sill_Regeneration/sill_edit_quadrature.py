from pathlib import Path
import sys,re,json
from sill_edit_integral import run
w=Path(sys.argv[1]).resolve(); label=sys.argv[2]
file=w/(label+'_R13RetainedCabA.brp')
code,_=run('readbrep {'+str(file)+'} part'); assert code==0
rows={}
for eps in ('1e-5','1e-7','1e-9','1e-11'):
 cmd='vpropsgk part '+eps+' 1 1 0';code,text=run(cmd)
 if code:raise RuntimeError(text)
 rows[eps]={'volume_mm3':float(re.search(r'Mass\s*:\s*([^\s]+)',text)[1]),'reported_relative_error':float(re.search(r'Relative error of mass computation\s*:\s*([^\s]+)',text)[1])}
 (w/('quadrature_'+label+'.json')).write_text(json.dumps(rows,indent=2))
