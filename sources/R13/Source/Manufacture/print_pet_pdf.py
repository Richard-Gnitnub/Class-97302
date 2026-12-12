"""Put the verified 1:1 vector PET template onto an A4 page without changing scale."""
import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import cairo

def run(svg,pdf):
    root=ET.parse(svg).getroot()
    surface=cairo.PDFSurface(str(pdf),210*72/25.4,297*72/25.4)
    ctx=cairo.Context(surface);ctx.scale(72/25.4,72/25.4);ctx.translate(8,12)
    ctx.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(2.5)
    ctx.set_line_width(.12)
    for e in root:
        name=e.tag.rsplit('}',1)[-1]
        if name=='text':
            ctx.move_to(float(e.get('x')),float(e.get('y')))
            ctx.show_text(''.join(e.itertext()))
        if name=='path':
            d=e.get('d')
            if d.startswith('M ' ) and 'L ' in d:
                n=[float(v) for v in re.findall(r'-?[0-9]+(?:\.[0-9]*)?',d)]
                ctx.move_to(*n[:2])
                for x,y in zip(n[2::2],n[3::2]):ctx.line_to(x,y)
                ctx.close_path();ctx.stroke()
            else:
                ctx.move_to(8,155);ctx.line_to(8,157);ctx.move_to(8,156);ctx.line_to(38,156)
                ctx.move_to(38,155);ctx.line_to(38,157);ctx.stroke()
    surface.finish()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);args=p.parse_args()
    run(args.folder/'Cab_glazing_18_panes_true_plane_1to1.svg',args.folder/'Cab_glazing_18_panes_A4_1to1.pdf')
