#!/usr/bin/env python3
"""Verification sheet: one cover per notch archetype (A..F), same game (or --games a,b,c cycled), so the owner can check every cut-out shape in place.
  python cutout_sheet.py [--games Cairn,Tunic] [--per 1] [--seed 3] [--out Build/preview/cutout_types.jpg]"""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image, ImageDraw, ImageFont
import ref55, sgdb_assets as SG
SG.fetch = lambda *a, **k: None; SG.fetch_icon = lambda *a, **k: None; ref55.steam_icon_hash = lambda a: None
import vhs_engine as v
NAMES = {'A': 'A  V-wedge (one rounded tip)', 'B': 'B  flared trapezoid (deep)', 'C': 'C  flared trapezoid (shallow)', 'D': 'D  shallow slot (centred)', 'E': 'E  deep narrow slot', 'F': 'F  rounded bell-mouth slot'}
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--games', default='Cairn,Tunic,Portal2,OuterWilds,DaveTheDiver,SlayTheSpire'); ap.add_argument('--per', type=int, default=1); ap.add_argument('--seed', type=int, default=3); ap.add_argument('--scale', type=float, default=.55)
    ap.add_argument('--family', default='wrap'); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'cutout_types.jpg')); a = ap.parse_args()
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); games = a.games.split(','); tiles = []; f = ImageFont.load_default()
    for ai, aid in enumerate('ABCDEF'):
        for j in range(a.per):
            k = games[(ai * a.per + j) % len(games)]; meta, cap, assets = ref55.load(k, idx[k]); seed = idx[k]['appid'] + a.seed + j
            v.tune('NOTCH_FORCE', aid)
            try:
                st = replace(v.art_direct(cap, meta, seed, assets), cutout='face', family=a.family, pin=True, profile='mint' if j % 2 else 'rental'); r = v.render(cap, meta, seed, st, assets)
                M = v.LAYOUT.get('cutout'); import numpy as np; ys, xs = np.nonzero(M > .5) if M is not None else ([0], [0])
                lab = f"{aid} {NAMES[aid][3:]} | {int(v.W - xs.min())}x{int(ys.max() - ys.min())}px @{((ys.min() + ys.max()) / 2 / v.H):.2f}"
            finally: v.tune('NOTCH_FORCE', None)
            t = r.resize((int(600 * a.scale), int(900 * a.scale)), Image.LANCZOS); T = Image.new('RGB', (t.width, t.height + 26), (24, 24, 26)); T.paste(t, (0, 26)); ImageDraw.Draw(T).text((4, 6), lab[:int(t.width / 6.2)], fill=(235, 235, 235), font=f); tiles.append(T)
    S = Image.new('RGB', (sum(t.width + 6 for t in tiles[:3]), (tiles[0].height + 6) * ((len(tiles) + 2) // 3)), (14, 14, 16))
    for i, t in enumerate(tiles): S.paste(t, ((i % 3) * (t.width + 6), (i // 3) * (t.height + 6)))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=90); print(a.out)
if __name__ == '__main__': main()
