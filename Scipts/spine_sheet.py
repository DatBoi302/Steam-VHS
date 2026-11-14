#!/usr/bin/env python3
"""Spine audit sheet: the left 128 px of N natural-draw covers side by side (python spine_sheet.py out.jpg [--offset 2700] [--n 48] [--scale .6])"""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.argv_saved = sys.argv; ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--offset', type=int, default=2700); ap.add_argument('--n', type=int, default=48); ap.add_argument('--scale', type=float, default=.6); a = ap.parse_args()
import review_sheet as rs, ref55
from PIL import Image, ImageDraw
keys = list(json.load(open(os.path.join(ref55.R55, 'index.json'))))[:a.n]; sw = 128; cols = []
for k in keys:
    im, fam = rs.render_item({'src': 'ref', 'key': k, 'seed': a.offset}); sp = im.crop((0, 0, sw, 900)); cols.append((sp, f'{k[:9]}'))
sc = a.scale; cw, ch = int(sw * sc), int(900 * sc); per = 24; rows = [cols[i:i + per] for i in range(0, len(cols), per)]
S = Image.new('RGB', (per * (cw + 4) + 4, len(rows) * (ch + 18) + 4), (24, 24, 26)); d = ImageDraw.Draw(S)
for r_, row in enumerate(rows):
    for c_, (sp, lab) in enumerate(row): x, y = 4 + c_ * (cw + 4), 4 + r_ * (ch + 18); S.paste(sp.resize((cw, ch), Image.LANCZOS), (x, y)); d.text((x, y + ch + 2), lab, fill=(255, 214, 120))
S.save(a.out, quality=90); print(a.out, S.size)
