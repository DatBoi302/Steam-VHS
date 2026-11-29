"""Probe: render ONE game on ONE family (optionally with forced labels / profile) over several seeds and tile the covers into a contact sheet.
The lever for 'does this fix hold on other seeds?' questions (placement, family tweaks).
  python Scipts/dev/probe.py --appid 2651330 --family collector [--labels rating,diamond] [--profile rental] [--seeds 1,2,3,4,5,6] [--name X]
Output: Review/inspect/probe_<name>/sheet.png (+ one full PNG per seed); covers are scaled to 400 x 600."""
import os, sys, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); ROOT = os.path.normpath(os.path.join(SC, '..'))
sys.path.insert(0, SC); sys.path.insert(0, HERE)
from PIL import Image
ap = argparse.ArgumentParser(); ap.add_argument('--appid', type=int, required=True); ap.add_argument('--family'); ap.add_argument('--labels'); ap.add_argument('--profile'); ap.add_argument('--seeds', default='1,2,3,4,5,6'); ap.add_argument('--name'); a = ap.parse_args()
os.chdir(SC)
import live_sample as LS, steam_meta as SM, vhs_sidecar as S
f = LS.library()[a.appid]; name = a.name or f'{a.appid}_{a.family or "auto"}'; out = os.path.join(ROOT, 'Review', 'inspect', 'probe_' + name); os.makedirs(out, exist_ok=True); tiles = []
for sd in [int(x) for x in a.seeds.split(',')]:
    pool = {}
    if a.family: pool['families'] = [a.family]
    if a.labels: pool['labels'] = a.labels.split(',')
    if a.profile: pool['profiles'] = [a.profile]
    j = dict(capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=SM.get_meta(a.appid), seed=sd, style='auto', pool=pool, id=f'p{sd}', out=os.path.join(out, f'{sd}.png'))
    r = S.run_job(j)
    if not r.get('ok'): print(sd, r.get('error')); continue
    tiles.append(Image.open(os.path.join(out, f'{sd}.png')).convert('RGB').resize((400, 600), Image.LANCZOS))
cols = min(3, len(tiles)); rows = (len(tiles) + cols - 1) // cols; sh = Image.new('RGB', (400 * cols, 600 * rows))
for i, t in enumerate(tiles): sh.paste(t, ((i % cols) * 400, (i // cols) * 600))
sh.save(os.path.join(out, 'sheet.png')); print(os.path.join(out, 'sheet.png'))
