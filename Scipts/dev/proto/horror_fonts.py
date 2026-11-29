"""Horror title-face prototype: renders one game on the horror family once per candidate face and stacks the title crops.
  python Scipts/dev/proto/horror_fonts.py [--appid 1326470] [--seed 1327472] [--fonts creep,serif,osw,black,bebas,marc]
Output: Review/inspect/horror_fonts/sheet.png (title block + spine of each candidate, labelled)"""
import os, sys, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..', '..')); ROOT = os.path.normpath(os.path.join(SC, '..'))
sys.path.insert(0, SC); sys.path.insert(0, os.path.join(SC, 'dev'))
from PIL import Image, ImageDraw
ap = argparse.ArgumentParser(); ap.add_argument('--appid', type=int, default=1326470); ap.add_argument('--seed', type=int, default=1327472); ap.add_argument('--fonts', default='creep,serif,osw,black,bebas,marc'); a = ap.parse_args()
os.chdir(SC)
import live_sample as LS, steam_meta as SM, vhs_sidecar as S
import engine.families.horror as HF
f = LS.library()[a.appid]; out = os.path.join(ROOT, 'Review', 'inspect', 'horror_fonts'); os.makedirs(out, exist_ok=True); tiles = []
for fk in a.fonts.split(','):
    HF.HORROR_FONT = fk
    j = dict(capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=SM.get_meta(a.appid), seed=a.seed, style='auto', pool=dict(families=['horror'], profiles=['mint']), id='hf_' + fk, out=os.path.join(out, fk + '.png'))
    r = S.run_job(j)
    if not r.get('ok'): print(fk, r.get('error')); continue
    im = Image.open(os.path.join(out, fk + '.png')).convert('RGB'); t = Image.new('RGB', (600, 300), (0, 0, 0)); t.paste(im.crop((0, 600, 600, 900)), (0, 0)); ImageDraw.Draw(t).text((8, 8), fk, fill=(255, 255, 0)); tiles.append((t, im.crop((0, 150, 120, 750)).resize((60, 300))))
sh = Image.new('RGB', (660 * 2, 300 * ((len(tiles) + 1) // 2)))
for i, (t, sp) in enumerate(tiles): sh.paste(t, ((i % 2) * 660, (i // 2) * 300)); sh.paste(sp, ((i % 2) * 660 + 600, (i // 2) * 300))
sh.save(os.path.join(out, 'sheet.png')); print(os.path.join(out, 'sheet.png'))
