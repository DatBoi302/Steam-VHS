import sys,os,json,traceback; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
import vhs_engine as v, ref55
from PIL import Image
idx=json.load(open(os.path.join(ref55.R55,'index.json')))
for fam in ('memphis','brandblock','arcs'):
    ims=[]
    for k,sd in [('Hades',1),('Cairn',2),('Tunic',3),('Palia',4),('SlayTheSpire',5),('Stalker2',6)]:
        meta,cap,assets=ref55.load(k,idx[k])
        try: ims.append(v.render(cap,meta,idx[k]['appid']+sd,v.Style(family=fam,wear=.9),assets))
        except Exception: traceback.print_exc(); break
    if len(ims)==6:
        s=Image.new('RGB',(610*6,900),(28,28,28)); [s.paste(x,(j*610,0)) for j,x in enumerate(ims)]; s=s.resize((s.width//2,s.height//2),Image.LANCZOS); s.save(f'Docs/Corpus/gallery/new_{fam}.png'); print('ok',fam)
