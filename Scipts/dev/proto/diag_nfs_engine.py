"""what does spine_ready return for the NFS spine logo inside a real render?"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); os.chdir(SC); sys.path.insert(0, os.path.dirname(HERE))
os.environ['VHS_MODELS'] = r'D:\Code Projects\Steam Plugins\Artworks VHS Stylizer\Models'
import numpy as np
import logo_engine as LG
import vhs_sidecar as S, steam_meta as SM
from live_sample import library


def pct(im):
    a = np.asarray(im.convert('RGBA'), np.float32); op = a[..., 3] > 200
    if op.sum() < 50: return None
    L = (a[..., :3] @ np.array([.2126, .7152, .0722], np.float32))[op] / 255
    return [round(float(x), 2) for x in np.percentile(L, (50, 85))]


orig = LG.spine_ready
calls = [0]


def logged(sl, bg_lum, col, mode=None, accent=(214, 176, 92), ground=None):
    out = orig(sl, bg_lum, col, mode, accent, ground)
    calls[0] += 1
    if sl.width == 91 and bg_lum > .5:
        print(f"call#{calls[0]} bg={bg_lum} col={col} ground={ground} in {sl.size} pct={pct(sl)} stats={ {k: round(v, 3) for k, v in LG.logo_stats(sl).items()} } -> out {out.size} pct={pct(out)}")
    return out


LG.spine_ready = logged
lib = library(); f = lib[1222680]; meta = SM.get_meta(1222680)
job = dict(id='1222680', capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=meta, seed=1222680 + 777000,
           style=dict(family='frostlabel', logo_title=True), out=os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'nfs_diag.png'))
r = S.run_job(job); print('ok', r.get('ok'), r.get('used'))
im = np.asarray(__import__('PIL.Image', fromlist=['Image']).open(job['out']).convert('RGB'), np.float32)
L = (im @ np.array([.2126, .7152, .0722], np.float32)) / 255
print('cover NFS zone p5/p50', [round(float(x), 2) for x in np.percentile(L[330:470, 30:92], [5, 50])])
