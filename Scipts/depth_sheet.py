#!/usr/bin/env python3
"""Depth-effect contact sheet: rows = games, columns = effects (same family + seed, so only the effect differs).
  python depth_sheet.py --games 620 105600 1145360 --family wrap [--seed-offset 0] [--effects none plate halo shadow dof pop mix] [--scale .42] [--out Build/preview/depth_fx.jpg]
Needs the depth cache: python depth_fx.py --cache"""
import os, sys, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image, ImageDraw
import bench, depth_fx
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--games', nargs='+', type=int, required=True); ap.add_argument('--family', default='wrap'); ap.add_argument('--seed-offset', type=int, default=0)
    ap.add_argument('--effects', nargs='+', default=['none', 'plate', 'halo', 'shadow', 'dof', 'pop', 'mix']); ap.add_argument('--scale', type=float, default=.42); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'depth_fx.jpg')); a = ap.parse_args()
    import vhs_engine as v; cw, ch = int(600 * a.scale), int(900 * a.scale); S = Image.new('RGB', (len(a.effects) * (cw + 4) + 4, len(a.games) * (ch + 18) + 4), (24, 24, 26)); d = ImageDraw.Draw(S)
    for r, i in enumerate(a.games):
        cap, meta = bench.load(i); seed = i + a.seed_offset; st0 = replace(v.art_direct(cap, meta, seed), family=a.family); dep = Image.open(depth_fx.depth_path(i))
        for c, fx in enumerate(a.effects):
            im = v.render(cap, meta, seed, replace(st0, depth_fx=None if fx == 'none' else fx), dict(depth=dep)); S.paste(im.resize((cw, ch), Image.LANCZOS), (4 + c * (cw + 4), 4 + r * (ch + 18))); d.text((6 + c * (cw + 4), 4 + r * (ch + 18) + ch + 2), f'{i} {a.family} {fx}', fill=(210, 210, 214))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=88); print(a.out, S.size)
if __name__ == '__main__': main()
