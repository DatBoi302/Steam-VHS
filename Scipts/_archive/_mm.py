import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
import sgdb_assets as SG, steam_meta as sm, vhs_engine as v, logo_engine as LG
from PIL import Image
i=1127500; items=[x for x in SG.list_assets('grids',i) if not x.get('nsfw')]; items.sort(key=lambda x:-(x.get('score') or 0)); print(len(items),[(x['style'],x['score'],x['width'],x['height']) for x in items[:6]])
os.makedirs('Docs/Corpus/mm',exist_ok=True); outs=[]
for k,it in enumerate(items[:3]):
    b=SG._get(it['url'],binary=True); p=f'Docs/Corpus/mm/grid{k}.png'; open(p,'wb').write(b); outs.append(p)
md=sm.get_meta(i,'Docs/Corpus/cache'); md['tags']=tuple(md['tags']); md['all_tags']=tuple(md['all_tags']); m=v.Meta(**md)
lp=SG.fetch('logos',i); icp=SG.fetch_icon(i); ims=[]
for k,p in enumerate(outs):
    cap=Image.open(p).convert('RGB').resize((600,900))
    for strip in ('none','dark','tint','paper')[:2 if k else 4]:
        ims.append(v.render(cap,m,i+k,v.Style(family='overprint',strip=strip,profile='basement' if strip=='paper' else 'rental',wear=1.5),dict(logo=LG.load_logo(lp) if lp else None,icon=Image.open(icp).convert('RGB') if icp else None)))
s=Image.new('RGB',(610*4,900*2),(28,28,28)); [s.paste(x,((j%4)*610,(j//4)*900)) for j,x in enumerate(ims[:8])]; s=s.resize((s.width//2,s.height//2),Image.LANCZOS); s.save('Docs/Corpus/mm/overprint.png')
