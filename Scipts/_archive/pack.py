import json, zipfile, io, copy, sys
sys.path.insert(0,'/home/claude')
import build_vhs as b
from PIL import Image
A=b.build_assets()
base=json.load(zipfile.ZipFile(b.UP+'ZERO_Sievert_autosave.sgeproj').open('project.json'))
tpl=copy.deepcopy(base['layers'][0])           # full key set as written by the editor itself
for k in ('asset_key','source_path'): tpl.pop(k,None)
tpl['source_path']=''
PF=b.PF
specs=[]  # (name, kind, asset_key_or_None, overrides)
def img(name,key,vis=True,blend='normal',op=1.0,x=0,y=0,w=600,h=900,src=''):
    specs.append((name,'image',key,dict(visible=vis,blend_mode=blend,opacity=op,x=x,y=y,w=w,h=h,source_path=src)))
def txt(name,vis,color,cx,cy,length):
    specs.append((name,'text',None,dict(visible=vis,text='GAME TITLE',font_name='Steelfish Bd',font_size=54,
        font_color=list(color),font_uppercase=True,text_align='center',letter_spacing=3,rotation=270.0,
        x=cx-length//2,y=cy-40,w=length,h=80)))
img('ARTWORK placeholder (replace; X120 W480)','art',x=120,y=0,w=480,h=900)
img('[A] Spine - black','spineA')
txt('[A] Spine title (edit text)',True,(232,226,208),58,415,560)
img('[A] VHS tag','tagA')
img('[B] Spine - retro stripes','spineB',vis=False)
txt('[B] Spine title (edit text)',False,(14,14,16),58,330,480)
img('[B] VHS tag','tagB',vis=False)
img('Fold shadow (built-in, OVERLAY)','fold_builtin',blend='overlay',op=0.6,src=PF+'vhs box shadow (between spine & artwork).png')
img('Seam / crease','crease')
img('Grime + vignette','grime')
img('Wear - built-in vhs box (SCREEN)','wear_builtin',blend='screen',src=PF+'vhs box (SCREEN).png')
img('Wear - edge scuffs','edge')
img('Wear - scratches + creases','scratch')
img('Sheen','sheen')
img('[opt] VHS label, art corner','label',vis=False)

layers=[];assets={}
for i,(name,kind,key,ov) in enumerate(specs):
    d=copy.deepcopy(tpl); d['kind']=kind; d['name']=name; d.update(ov)
    if key:
        d['asset_key']=f'assets/layer_{i:04d}.png'; assets[d['asset_key']]=A[key]
    layers.append(d)
proj=dict(base); proj.update(game_name='VHS Overlay Template',confirmed_app_id=0,confirmed_app_name='',layers=layers,selected_layer_idx=0)
proj={k:proj[k] for k in base}   # same key order as editor output
out=b.OUT+'VHS-Overlay-Template.sgeproj'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('project.json',json.dumps(proj,indent=1))
    for k,im in assets.items():
        buf=io.BytesIO(); im.save(buf,'PNG',optimize=True); z.writestr(k,buf.getvalue())
print(out,len(layers),'layers')
# verify round-trip + key parity with editor-written layer
z=zipfile.ZipFile(out); p=json.load(z.open('project.json'))
ref=set(base['layers'][0].keys())
for L in p['layers']:
    miss=ref-set(L.keys())-{'asset_key'}
    extra=set(L.keys())-ref
    assert not miss and not extra,(L['name'],miss,extra)
for L in p['layers']:
    if 'asset_key' in L: Image.open(z.open(L['asset_key'])).verify()
print('keys OK; assets OK; top-level keys equal:',list(p)==list(base))
import os;print(os.path.getsize(out)//1024,'KB')
