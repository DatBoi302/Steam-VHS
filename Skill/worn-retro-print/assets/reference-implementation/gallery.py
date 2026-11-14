"""Variety gallery: render N covers of ONE game with the art director (seeds appid .. appid+N-1) and build contact sheets.  usage: python gallery.py Hades 24"""
import sys,os,json; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from PIL import Image, ImageDraw
import ref55, vhs_engine as v
key=sys.argv[1]; N=int(sys.argv[2]); idx=json.load(open(os.path.join(ref55.R55,'index.json')))
meta,cap,assets=ref55.load(key,idx[key]); out=os.path.join(HERE,'..','Docs','Corpus','gallery',key); os.makedirs(out,exist_ok=True); tiles=[]; log=[]
for i in range(N):
    seed=idx[key]['appid']+i; st=v.art_direct(cap,meta,seed,assets); r=v.render(cap,meta,seed,st,assets); r.save(os.path.join(out,f'{i+1:02d}_{st.family}.png')); tiles.append((i,st,r))
    log.append(f'{i+1:02d} {st.family:<10} {st.profile:<8} wear={st.wear} labels={",".join(st.labels)}'); print(log[-1],flush=True)
open(os.path.join(out,'log.txt'),'w').write('\n'.join(log))
per=6
for k in range(0,len(tiles),per):
    ch=tiles[k:k+per]; s=Image.new('RGB',(610*len(ch),920),(28,28,28)); d=ImageDraw.Draw(s)
    for j,(i,st,r) in enumerate(ch): s.paste(r,(j*610,20)); d.text((j*610+4,4),f'#{i+1} {st.family}',fill=(255,255,255))
    s.save(os.path.join(out,f'sheet_{k//per+1}.png'))
