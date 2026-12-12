"""Read positive-extrusion moves from an inspected Bambu Studio slice."""
import argparse,json,re
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

def run(gcode,stem):
    features={'Outer wall':'#153a59','Inner wall':'#42769a','Support':'#b59b62','Support interface':'#8c620d',
              'Bridge':'#9d5526','Overhang wall':'#b75524'}
    layers=[];positions={};xy=[0.,0.];z=0.;current=None;feature='';obj=False
    coord=re.compile(r'([XYE])([-+]?[\d.]+)')
    for line in gcode.open(errors='replace'):
        if line.startswith('; CHANGE_LAYER'):
            current=[];layers.append(current);continue
        if line.startswith('; Z_HEIGHT:'):
            z=float(line.split(':')[1]);positions[len(layers)-1]=z;continue
        if line.startswith('; start printing object'):obj=True
        if line.startswith('; stop printing object'):obj=False
        if line.startswith('; FEATURE:'):feature=line[10:].strip()
        if not line.startswith(('G1 ','G0 ')):continue
        fields={k:float(v) for k,v in coord.findall(line.split(';')[0])}
        pt=(fields.get('X',xy[0]),fields.get('Y',xy[1]))
        if obj and current is not None and 'E' in fields and fields['E']>0 and pt!=tuple(xy):
            current.append((tuple(xy),pt,feature))
        xy=pt
    nonempty=[i for i,paths in enumerate(layers) if paths]; assert len(nonempty)==len(layers)
    sample=sorted(set([0, int(len(layers)*.35),int(len(layers)*.67),len(layers)-1]))
    width=1000;img=Image.new('RGB',(width,235*len(sample)+78),'#fcfbf8');cards=ImageDraw.Draw(img)
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    cards.text((20,14),stem.name.replace('_',' '),fill='#173d50',font=ImageFont.truetype(bold,24))
    cards.text((20,49),'Bambu Studio 2.9.2  ·  X1C  ·  0.2 mm nozzle  ·  selected extrusion layers',fill='#52646a',font=ImageFont.truetype(font,16))
    pts=[p for layer in layers for a,b,f in layer for p in (a,b)]
    xmin,xmax=min(p[0] for p in pts),max(p[0] for p in pts)
    ymin,ymax=min(p[1] for p in pts),max(p[1] for p in pts)
    scale=min((width-85)/(xmax-xmin),175/(ymax-ymin))
    for row,index in enumerate(sample):
        y0=78+row*235;cards.line((20,y0,width-20,y0),fill='#d0cccc',width=1)
        cards.text((20,y0+8),f'Layer {index+1} of {len(layers)}  ·  Z {positions[index]:.2f} mm',
                   fill='#173d50',font=ImageFont.truetype(bold,16))
        def transform(p):return (width/2+(p[0]-(xmin+xmax)/2)*scale,y0+130-(p[1]-(ymin+ymax)/2)*scale)
        for a,b,f in layers[index]:cards.line([transform(a),transform(b)],fill=features.get(f,'#759790'),width=max(1,round(scale*.19)))
    img.save(stem.with_suffix('.png'))
    return {'gcode':gcode.name,'populated_layers':len(nonempty),'expected_layers':len(layers),
            'samples':[{'index':i+1,'z_mm':positions[i],'drawn_extrusion_moves':len(layers[i])} for i in sample]}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('runs',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    for g in sorted(a.runs.glob('*/plate_1.gcode')):
        o=a.output/g.parent.name
        (o.with_suffix('.json')).write_text(json.dumps(run(g,o),indent=2)+'\n')
