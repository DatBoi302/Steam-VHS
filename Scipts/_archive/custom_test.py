#!/usr/bin/env python3
"""Render our styler on the owner's CUSTOM (non-VHS) SGDB artworks (Docs/Examples/Fan-VHS-Covers/Custom-Artwork-Inputs): the 'Custom art' case the plugin meets for real (title baked in, odd crops).
  python custom_test.py [--seed 0] [--n 12] [--cols 6] [--scale .45] [--style '{"family":"wrap"}']  -> Build/preview/custom_test.jpg"""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image
import vhs_engine as v
SRC = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Examples', 'Fan-VHS-Covers', 'Custom-Artwork-Inputs'))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--seed', type=int, default=0); ap.add_argument('--n', type=int, default=12); ap.add_argument('--skip', type=int, default=0); ap.add_argument('--cols', type=int, default=6); ap.add_argument('--scale', type=float, default=.45); ap.add_argument('--style'); ap.add_argument('--no-assets', action='store_true'); ap.add_argument('--hero', action='store_true'); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'custom_test.jpg')); a = ap.parse_args()
    import game_assets as GA; IDS = json.load(open(os.path.join(SRC, 'appids.json'))) if os.path.exists(os.path.join(SRC, 'appids.json')) else {}
    NAMES = json.load(open(os.path.join(SRC, 'names.json'), encoding='utf-8')) if os.path.exists(os.path.join(SRC, 'names.json')) else {}
    files = sorted(f for f in os.listdir(SRC) if f.lower().endswith(('.jpg', '.png', '.jpeg', '.webp')))[a.skip:a.skip + a.n]; over = json.loads(a.style) if a.style else {}; tiles = []
    for i, f in enumerate(files):
        cap = Image.open(os.path.join(SRC, f)).convert('RGB'); cap = cap.resize((600, 900), Image.LANCZOS) if abs(cap.width / cap.height - 2 / 3) < .12 else cap
        seed = 1000 + a.skip + i + a.seed; meta = v.Meta(title=NAMES.get(f, 'CUSTOM GAME').upper(), dev='Studio', year='2024', tags=('Action',), all_tags=('Action',))
        assets = {}
        ap_ = (IDS.get(f) or {}).get('appid') if not a.no_assets else None
        if ap_:
            try: ga = GA.assets(ap_); meta = ga['meta']; assets = {k: x for k, x in (('logo', ga['logo']), ('hero', ga['hero'] if a.hero else None)) if x is not None}       # custom art IS the cover: the real hero must not replace it (--hero to test that path)
            except Exception as e: print('assets failed', ap_, str(e)[:60])
        st = replace(v.art_direct(cap, meta, seed, assets), **over); r = v.render(cap, meta, seed, st, assets); print(NAMES.get(f, f)[:28], cap.size, st.family, st.profile)
        tiles.append(r.resize((int(600 * a.scale), int(900 * a.scale)), Image.LANCZOS))
    cols = a.cols; rows = (len(tiles) + cols - 1) // cols; w, h = tiles[0].size; S = Image.new('RGB', (cols * (w + 4), rows * (h + 4)), (22, 22, 24))
    for i, t in enumerate(tiles): S.paste(t, ((i % cols) * (w + 4), (i // cols) * (h + 4)))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=88); print(a.out)
if __name__ == '__main__': main()
