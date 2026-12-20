"""Trace source-logo tone through family preparation and the final spine legibility pass."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); os.chdir(SC); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import engine.pipeline as PIPE
import engine.spine as SPINE
from engine.state import AD_LOG, ASSETS, LAYOUT
import vhs_sidecar as S, steam_meta as SM
from live_sample import library

RUN = 'logo-style-diagnosis'
IDS = [(636930, 'noir', 777000), (636930, 'collector', 777000), (636930, 'colorspine', 777000),
       (636930, 'paperprint', 777000), (636930, 'noir', 910000), (636930, 'collector', 910000),
       (636930, 'colorspine', 910000), (636930, 'paperprint', 910000), (665360, 'colorspine', 910000)]
out_dir = os.path.join(ROOT, 'Review', 'live', RUN); os.makedirs(out_dir, exist_ok=True)
lib = library(); current = {'appid': None, 'family': None, 'seed': None}; EVENTS = []

def stats(im):
    s = LG.logo_stats(im)
    a = np.asarray(im.convert('RGBA'), np.float32); op = a[..., 3] > 128
    lum = (a[..., :3] @ np.array([.2126, .7152, .0722], np.float32))[op] / 255 if op.any() else np.array([])
    sat = ((a[..., :3].max(2) - a[..., :3].min(2)) / np.maximum(a[..., :3].max(2), 1))[op] if op.any() else np.array([])
    return {**s, 'p10_lum': float(np.percentile(lum, 10)) if lum.size else 0, 'p90_lum': float(np.percentile(lum, 90)) if lum.size else 0,
            'mean_lum': float(lum.mean()) if lum.size else 0, 'mean_sat': float(sat.mean()) if sat.size else 0}

def save_rgb(path, arr):
    a = np.asarray(arr)
    if np.issubdtype(a.dtype, np.floating): a = np.clip(a * (255 if a.max(initial=0) <= 1.01 else 1), 0, 255).astype(np.uint8)
    if a.ndim == 3 and a.shape[-1] == 4: a = a[..., :3]
    Image.fromarray(a.astype(np.uint8), 'RGB').save(path)

orig_ready = LG.spine_ready
def ready_spy(sl, bg_lum, col, mode=None, accent=(214, 176, 92), ground=None, tail=.3):
    out = orig_ready(sl, bg_lum, col, mode, accent, ground, tail)
    if current['appid'] is not None and current['family'] in ('noir', 'collector', 'colorspine', 'paperprint'):
        EVENTS.append(dict(stage='spine_ready', **current, mode=mode, bg=float(bg_lum), color=list(map(int,col)), input=stats(sl), output=stats(out)))
    return out
LG.spine_ready = ready_spy

orig_fix = PIPE.spine_logo_fix
def fix_spy(out):
    sl = LAYOUT.get('spine_logo'); metric = {}; pre = None; stem = None
    if sl and current['appid'] is not None:
        x, y, mask = sl; h, w = mask.shape; pre = out[y:y+h, x:x+w]
        if pre.size:
            stem = f"{current['appid']}_{current['family']}_{current['seed']}"
            save_rgb(os.path.join(out_dir, stem + '_before_final.png'), pre)
            Image.fromarray(np.uint8(np.clip(mask,0,1)*255),'L').save(os.path.join(out_dir,stem+'_mask.png'))
            rgb = pre @ np.array([.299,.587,.114], np.float32) / 255; am = np.asarray(mask, np.float32)[:rgb.shape[0], :rgb.shape[1]]
            ring = (cv2.dilate((am > .3).astype(np.uint8), np.ones((11,11),np.uint8)) - (am > .3).astype(np.uint8)) > 0
            bg = float(rgb[ring].mean()) if ring.any() else .5; fg = float((rgb * am).sum() / max(float(am.sum()), 1e-6)); cr = (max(bg,fg)+.05)/(min(bg,fg)+.05)
            metric = dict(x=x,y=y,w=w,h=h,bg=bg,fg=fg,cr=cr,slab=LAYOUT.get('spine_logo_slab'),plate=LAYOUT.get('spine_logo_plate'),kind=LAYOUT.get('spine_logo_kind'))
    result = orig_fix(out)
    if sl and current['appid'] is not None and pre is not None and pre.size:
        post = result[y:y+h, x:x+w]; save_rgb(os.path.join(out_dir, stem + '_after_final.png'), post)
        a_rgb = np.asarray(LAYOUT.get('spine_logo_rgb')) if LAYOUT.get('spine_logo_rgb') is not None else None
        if a_rgb is not None and a_rgb.shape[:2] == mask.shape: metric['self_grounded'] = bool(SPINE.self_grounded(rgb, mask))
        metric.update(before=stats(Image.fromarray(np.uint8(np.clip(pre,0,255)),'RGB').convert('RGBA')),after=stats(Image.fromarray(np.uint8(np.clip(post,0,255)),'RGB').convert('RGBA')))
        EVENTS.append(dict(stage='spine_logo_fix', **current, **metric))
    return result
PIPE.spine_logo_fix = fix_spy

orig_match = PIPE.spine_match
def match_spy(T, style, seed, art):
    result = orig_match(T, style, seed, art)
    sl = LAYOUT.get('spine_logo')
    if sl and current['appid'] is not None:
        x,y,mask=sl; h,w=mask.shape; region=result[y:y+h,x:x+w]
        if region.size: save_rgb(os.path.join(out_dir,f"{current['appid']}_{current['family']}_{current['seed']}_after_match.png"),region)
        reg_rgb=LAYOUT.get('spine_logo_rgb')
        if reg_rgb is not None: save_rgb(os.path.join(out_dir,f"{current['appid']}_{current['family']}_{current['seed']}_stamped_rgb.png"),reg_rgb)
        EVENTS.append(dict(stage='spine_match',**current,mode=style.spine_match))
    return result
PIPE.spine_match=match_spy

for aid, family, offset in IDS:
    if aid not in lib: print('NO LIBRARY ASSETS', aid); continue
    meta = SM.get_meta(aid); f = lib[aid]; seed = aid + offset; current.update(appid=aid, family=family, seed=seed)
    out = os.path.join(out_dir, f'{aid}_{family}_{seed}.png')
    job = dict(id=str(aid), capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=meta, seed=seed,
               style=dict(family=family, logo_title=True), out=out)
    r = S.run_job(job)
    mode = next((e.get('result') for e in AD_LOG if e.get('choice') == 'spine logo treatment'), 'after')
    print('RESULT', aid, family, seed, mode, r.get('ok'), r.get('used', {}).get('logo'), r.get('error'), flush=True)
json.dump(EVENTS, open(os.path.join(out_dir, 'stages.json'), 'w'), indent=2)
print('saved', len(EVENTS), 'stage records to', out_dir)
