#!/usr/bin/env python3
"""Close-up review of 1-2 covers at a time on the 50-game reference set (real hero + logo assets, no network): the 'harsh critique' view.
  python ref_view.py Cairn HalfLife --style '{"family":"layered"}' [--depth] [--seed 7] [--scale .9] [--out Build/preview/ref_view.jpg] [--labels rental,burst]
--depth computes (and caches as Docs/Corpus/ref55/<key>_depth.png) the depth map of the capsule so depth-aware families can cut the subject out."""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image
import ref55, sgdb_assets as SG
SG.fetch = lambda *a, **k: None; SG.fetch_icon = lambda *a, **k: None; ref55.steam_icon_hash = lambda a: None            # offline
import vhs_engine as v
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('keys', nargs='+'); ap.add_argument('--style'); ap.add_argument('--seed', type=int, default=0); ap.add_argument('--depth', action='store_true'); ap.add_argument('--scale', type=float, default=.9)
    ap.add_argument('--no-assets', action='store_true', help='ignore hero/logo (what a plugin without them would render)'); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'ref_view.jpg')); a = ap.parse_args()
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); over = json.loads(a.style) if a.style else {}; tiles = []
    for k in a.keys:
        meta, cap, assets = ref55.load(k, idx[k]); seed = idx[k]['appid'] + a.seed
        if a.no_assets: assets['hero'] = assets['logo'] = None
        if a.depth:
            dp = os.path.join(ref55.R55, f'{k}_depth.png')
            if not os.path.exists(dp):
                import depth_fx; depth_fx.depth_for(cap).save(dp)
            assets['depth'] = Image.open(dp).convert('L')
        st = replace(v.art_direct(cap, meta, seed, assets), pin='family' in over, **{kk: (tuple(x) if isinstance(x, list) else x) for kk, x in over.items()}); r = v.render(cap, meta, seed, st, assets); print(k, st.family, st.profile, 'logo' if assets.get('logo') else '-', 'cutout=' + str(st.cutout), v.LINT)
        tiles.append(r.resize((int(600 * a.scale), int(900 * a.scale)), Image.LANCZOS))
    S = Image.new('RGB', (sum(t.width + 6 for t in tiles), tiles[0].height), (24, 24, 26)); x = 0
    for t in tiles: S.paste(t, (x, 0)); x += t.width + 6
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=90); print(a.out)
if __name__ == '__main__': main()
