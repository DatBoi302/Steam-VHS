import os
"""Side-by-side of the 'near-twin' family pairs (the plugin agent's complaint) on the same games: noir/noirpanel, paperback/paperprint, poster/tsrposter, retro/rental."""
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dataclasses import replace
from PIL import Image, ImageDraw
import card_games as cg, vhs_engine as v
PAIRS = [('noir', 'noirpanel'), ('paperback', 'paperprint'), ('poster', 'tsrposter'), ('retro', 'rental')]; GAMES = ['HellDivers2', 'FalloutNewVegas']
cw, ch = 200, 300; sheet = Image.new('RGB', (len(PAIRS) * 2 * (cw + 4), len(GAMES) * (ch + 16)), (24, 24, 26)); d = ImageDraw.Draw(sheet)
for r, g in enumerate(GAMES):
    meta, cap, assets = cg.load(g); SEED = int(meta.appid or 7); base = replace(v.art_direct(cap, meta, SEED, assets), pin=True, profile='mint', wear=.3, tear=False, cutout='none', labels=(), busy=0.)
    for c, fam in enumerate([f for p in PAIRS for f in p]):
        im = v.render(cap, meta, SEED, replace(base, family=fam), assets).convert('RGB').resize((cw, ch), Image.LANCZOS); x = c * (cw + 4); y = r * (ch + 16)
        sheet.paste(im, (x, y + 14)); d.text((x + 2, y), f'{g[:8]} {fam}' + (' ->' + v.LAYOUT.get('family', '') if v.LAYOUT.get('family') != fam else ''), fill=(230, 230, 230))
sheet.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Build', 'audit', 'twins.jpg'), quality=88); print(sheet.size)
