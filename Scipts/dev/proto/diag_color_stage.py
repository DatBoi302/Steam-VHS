"""Capture the actual logo bitmap after spine_ready, legible_halo, and spine_logo_fix for two reported cases."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); os.chdir(SC); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
from PIL import Image
import logo_engine as LG
import engine.focus as F
import engine.pipeline as P
import engine.spine as SP
from engine.state import LAYOUT
import vhs_sidecar as S, steam_meta as SM
from live_sample import library

OUT = os.path.join(ROOT, 'Review', 'live', 'logo-style-stages'); os.makedirs(OUT, exist_ok=True)
lib = library(); current = {'id':None,'family':None,'seed':None}; STAGES = []

def save(im, suffix):
    p = os.path.join(OUT, f"{current['id']}_{current['family']}_{current['seed']}_{suffix}.png")
    im.convert('RGBA').save(p)
    return p

orig_ready = LG.spine_ready
def ready(sl, bg_lum, col, mode=None, accent=(214,176,92), ground=None):
    out = orig_ready(sl,bg_lum,col,mode,accent,ground)
    if current['id'] is not None: save(out,'ready')
    return out
LG.spine_ready = ready

orig_halo = F.legible_halo
def halo(ink, im, mask, x, y):
    if current['id'] is not None:
        save(im,'halo-in')
        a=np.asarray(mask,np.float32)/255; reg=np.asarray(ink.crop((x,y,x+im.width,y+im.height)).convert('L'),np.float32)/255
        lg=np.asarray(im.convert('L'),np.float32)/255; ring=(__import__('cv2').dilate((a>.3).astype('uint8'),np.ones((9,9),'uint8'))-(a>.3).astype('uint8'))>0
        bg=float(reg[ring].mean()) if ring.any() else .5; fg=float((lg*a).sum()/max(float(a.sum()),1e-6)); cr=(max(bg,fg)+.05)/(min(bg,fg)+.05)
        rgb=np.asarray(im.convert('RGB'),np.float32)/255; pix=rgb[a>.3]; sat=float(((pix.max(1)-pix.min(1)).mean())) if len(pix) else 0
        sd=float(np.sqrt(max(float((((lg-fg)**2)*a).sum()/max(float(a.sum()),1e-6)),0)))
        STAGES.append(dict(stage='halo',**current,bg=bg,fg=fg,cr=cr,sat=sat,sd=sd,alpha=float((a>.3).mean()),w=im.width,h=im.height))
    out = orig_halo(ink,im,mask,x,y)
    if current['id'] is not None: save(out,'halo-out')
    return out
F.legible_halo = halo

orig_fix = P.spine_logo_fix
def fix(out):
    sl=LAYOUT.get('spine_logo')
    if sl and current['id'] is not None:
        x,y,a=sl; h,w=a.shape
        Image.fromarray(np.uint8(np.clip(out[y:y+h,x:x+w],0,255))).save(os.path.join(OUT,f"{current['id']}_{current['family']}_{current['seed']}_pre-fix.png"))
        save(Image.fromarray(np.uint8(np.clip(LAYOUT.get('spine_logo_rgb'),0,255)),'RGB'), 'registered-rgb')
    return orig_fix(out)
P.spine_logo_fix=fix

for aid,seed,fam in [(636930,1413930,'colorspine'),(636930,1546930,'colorspine'),(665360,1575360,'colorspine')]:
    if aid not in lib: continue
    current.update(id=aid,family=fam,seed=seed)
    f=lib[aid]; meta=SM.get_meta(aid); out=os.path.join(OUT,f'{aid}_{fam}_{seed}_cover.png')
    job=dict(id=str(aid),capsule=f['capsule'],assets=dict(logo=f['logo'],**({'hero':f['hero']} if f.get('hero') else {})),meta=meta,seed=seed,
             style=dict(family=fam,logo_title=True),out=out)
    r=S.run_job(job)
    print(aid,seed,fam,'ok=',r.get('ok'),'logo=',r.get('used',{}).get('logo'),flush=True)
import json
json.dump(STAGES,open(os.path.join(OUT,'halo-stages.json'),'w'),indent=2)
