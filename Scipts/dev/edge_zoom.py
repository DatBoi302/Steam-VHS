"""Lever for the worn-edge look: render a fixed set of (game, cover type, profile, seed) cases and stack 4x crops of the foot, the top edge and the right edge, so an edge-wear change is judged at a glance.
  python Scipts/dev/edge_zoom.py [--set wear_decals.EDGE_HALO=.1 ...] [--name X]     (--set overrides a module constant for this run only: the A/B lever, no code edit)
Output: Review/inspect/edgezoom_<name>.png (each case = 3 strips, 4x). Cases: light cream cover, dark cover, mid-tone cover, all with heavy-ish wear."""
import os, sys, argparse, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); ROOT = os.path.normpath(os.path.join(SC, '..')); sys.path.insert(0, SC); sys.path.insert(0, HERE); os.chdir(SC)
from PIL import Image
ap = argparse.ArgumentParser(); ap.add_argument('--set', nargs='*', default=[]); ap.add_argument('--name', default='now'); a = ap.parse_args()
for kv in a.set:
    k, v = kv.split('='); mod, nm = k.rsplit('.', 1); m = importlib.import_module(mod); setattr(m, nm, type(getattr(m, nm))(float(v)) if not isinstance(getattr(m, nm), bool) else bool(int(v)))
import live_sample as LS, steam_meta as SM, vhs_sidecar as S
CASES = [(57690, 'memphis', 'rental', 11), (248610, 'poster', 'basement', 12), (550, 'horror', 'rental', 13), (1252330, 'collector', 'sunned', 14)]
OUT = os.path.join(ROOT, 'Review', 'inspect'); os.makedirs(OUT, exist_ok=True); rows = []
for appid, fam, prof, sd in CASES:
    f = LS.library()[appid]; p = os.path.join(OUT, f'_ez_{appid}.png')
    j = dict(capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=SM.get_meta(appid), seed=sd, style='auto', pool=dict(families=[fam], profiles=[prof], wear=[1.1, 1.3]), id='ez', out=p)
    r = S.run_job(j)
    if not r.get('ok'): print(appid, r.get('error')); continue
    im = Image.open(p).convert('RGB')
    for box in ((130, 850, 430, 900), (130, 0, 430, 50), (550, 400, 600, 700)):
        c = im.crop(box); c = c.rotate(90, expand=True) if c.height > c.width else c; rows.append(c.resize((c.width * 4, c.height * 4), Image.LANCZOS))
w = max(r.width for r in rows); sh = Image.new('RGB', (w, sum(r.height + 6 for r in rows)), (40, 40, 40)); y = 0
for r in rows: sh.paste(r, (0, y)); y += r.height + 6
o = os.path.join(OUT, f'edgezoom_{a.name}.png'); sh.save(o); print(o)
