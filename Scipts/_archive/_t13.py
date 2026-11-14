import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
import sgdb_assets as SG, steam_meta as sm, vhs_engine as v, logo_engine as LG, ref55, json
from PIL import Image
i=1127500; md=sm.get_meta(i,'Docs/Corpus/cache'); md['tags']=tuple(md['tags']); md['all_tags']=tuple(md['all_tags']); m=v.Meta(**md)
lp=SG.fetch('logos',i); icp=SG.fetch_icon(i); A=dict(logo=LG.load_logo(lp),icon=Image.open(icp).convert('RGB') if icp else None); ims=[]
for k in (0,1):
    cap=Image.open(f'Docs/Corpus/mm/grid{k}.png').convert('RGB').resize((600,900))
    for strip in ('dark','paper'): ims.append(v.render(cap,m,i+k,v.Style(family='overprint',strip=strip,overprint_layout='inset',profile='rental',wear=1.2),A))
cap=Image.open('Docs/Corpus/mm/grid0.png').convert('RGB').resize((600,900)); ims.append(v.render(cap,m,i,v.Style(family='overprint',overprint_layout='bleed',strip='dark',wear=1.2),A))
cap=Image.open('Docs/Corpus/mm/grid1.png').convert('RGB').resize((600,900)); ims.append(v.render(cap,m,i,v.Style(family='overprint',overprint_layout='bleed',wear=1.2),A))
s=Image.new('RGB',(610*6,900),(28,28,28)); [s.paste(x,(j*610,0)) for j,x in enumerate(ims)]; s=s.resize((s.width//2,s.height//2),Image.LANCZOS); s.save('Docs/Corpus/mm/overprint2.png')
# tsrposter on NMS / Bokura / Hades / Cairn
idx=json.load(open(os.path.join(ref55.R55,'index.json'))); ims=[]
for k,sd in [('NoMansSky',1),('NoMansSky',4),('Bokura',2),('Bokura',9),('Hades',3),('Cairn',6)]:
    meta,cap,assets=ref55.load(k,idx[k]); ims.append(v.render(cap,meta,idx[k]['appid']+sd,v.Style(family='tsrposter',wear=1.0),assets))
s=Image.new('RGB',(610*6,900),(28,28,28)); [s.paste(x,(j*610,0)) for j,x in enumerate(ims)]; s=s.resize((s.width//2,s.height//2),Image.LANCZOS); s.save('Docs/Corpus/mm/tsrposter.png')
