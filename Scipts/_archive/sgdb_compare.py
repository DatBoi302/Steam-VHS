#!/usr/bin/env python3
"""Fan cover (left) vs our styler on the same game (right), for the SGDB covers whose game name was resolved (SGDB_NAMES.json): real Steam capsule + logo + meta.
  python sgdb_compare.py [--skip 0] [--n 8] [--seed 0] [--scale .5]  -> Build/preview/sgdb_compare.jpg"""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import vhs_engine as v, game_assets as GA
FAN = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Examples', 'Fan-VHS-Covers'))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--skip', type=int, default=0); ap.add_argument('--n', type=int, default=8); ap.add_argument('--seed', type=int, default=0); ap.add_argument('--scale', type=float, default=.5); ap.add_argument('--style'); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'sgdb_compare.jpg')); a = ap.parse_args()
    names = json.load(open(os.path.join(FAN, 'SGDB_NAMES.json'), encoding='utf-8')); seen = set(); todo = []
    for k, e in names.items():
        if e.get('appid') and e['appid'] not in seen: seen.add(e['appid']); todo.append((k, e))
    over = json.loads(a.style) if a.style else {}; tiles = []; w, h = int(600 * a.scale), int(900 * a.scale)
    for k, e in todo[a.skip:a.skip + a.n]:
        try:
            ga = GA.assets(e['appid']); cap = ga.get('capsule')
            if cap is None: print(k, e['name'], 'no capsule'); continue
            cap = cap.resize((600, 900), Image.LANCZOS); assets = {x: ga[x] for x in ('logo', 'hero') if ga.get(x) is not None}
            from dataclasses import replace
            seed = e['appid'] + a.seed; st = replace(v.art_direct(cap, ga['meta'], seed, assets), **over); r = v.render(cap, ga['meta'], seed, st, assets); print(k, e['name'], st.family, st.profile, flush=True)
            fan = Image.open(os.path.join(FAN, e['file'])).convert('RGB').resize((w, h), Image.LANCZOS); tiles.append((fan, r.resize((w, h), Image.LANCZOS)))
        except Exception as ex: print(k, e['name'], 'failed', str(ex)[:80])
    if not tiles: return
    S = Image.new('RGB', (len(tiles) * (2 * w + 14), h), (24, 24, 26))
    for i, (f, r) in enumerate(tiles): S.paste(f, (i * (2 * w + 14), 0)); S.paste(r, (i * (2 * w + 14) + w + 2, 0))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=88); print(a.out)
if __name__ == '__main__': main()
