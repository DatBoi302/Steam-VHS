#!/usr/bin/env python3
"""Catalogue the owner's SGDB reference dump (Docs/Examples/Fan-VHS-Covers/SGDB-pack-1): drop duplicates (same picture at another size / format, '(1)' copies) by perceptual hash, keep the largest, then build numbered contact sheets
(Build/preview/sgdb_sheets/sheet_NN.jpg, 8 per sheet, big enough to read) + Docs/Examples/Fan-VHS-Covers/SGDB-pack-1_INDEX.json (id -> file, size, phash).
  python sgdb_catalog.py [--per 8]"""
import os, sys, json, argparse, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..')); FAN = os.path.join(ROOT, 'Docs', 'Examples', 'Fan-VHS-Covers')
def ph(im):
    g = np.asarray(im.convert('L').resize((9, 8), Image.LANCZOS), np.float32); return (g[:, 1:] > g[:, :-1]).flatten()
SGD = os.path.join(FAN, 'SGDB')
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--per', type=int, default=8); ap.add_argument('--sheet-dir', default='sgdb_sheets'); a = ap.parse_args(); per = a.per; cw, chh, cols = 330, 495, 4; fnt = ImageFont.load_default()
    out = os.path.join(ROOT, 'Build', 'preview', a.sheet_dir); os.makedirs(out, exist_ok=True)
    for f in os.listdir(out): os.remove(os.path.join(out, f))
    idx = {}; nsheet = 0
    for pk in '123':                                                                  # files are prefixed p1_ / p2_ / p3_ (the download pack); ids: 001.. = pack 1, 2-001.. = pack 2, 3-001.. = pack 3
        files = sorted(f for f in os.listdir(SGD) if f.startswith(f'p{pk}_') and f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))); items = []
        for f in files:
            try: im = Image.open(os.path.join(SGD, f)); items.append((f, im.size, ph(im)))
            except Exception as e: print('skip', f, e)
        keep = []; dups = {}
        for f, sz, h in sorted(items, key=lambda t: -(t[1][0] * t[1][1])):
            for k in keep:
                if int((k[2] != h).sum()) <= 5: dups.setdefault(k[0], []).append(f); break
            else: keep.append((f, sz, h))
        keep.sort(key=lambda t: t[0])
        for i, (f, sz, h) in enumerate(keep, 1): idx[(f'{i:03d}' if pk == '1' else f'{pk}-{i:03d}')] = dict(pack=pk, file=f'SGDB/{f}', size=list(sz), dups=dups.get(f, []))
    json.dump(idx, open(os.path.join(FAN, 'SGDB_INDEX.json'), 'w'), indent=1); ent = list(idx.items())
    for si in range(0, len(ent), per):
        chunk = ent[si:si + per]; rows = (len(chunk) + cols - 1) // cols; S = Image.new('RGB', (cols * (cw + 6), rows * (chh + 20)), (20, 20, 22)); d_ = ImageDraw.Draw(S)
        for j, (k, v) in enumerate(chunk):
            im = Image.open(os.path.join(FAN, v['file'])).convert('RGB'); im.thumbnail((cw, chh), Image.LANCZOS); x, y = (j % cols) * (cw + 6), (j // cols) * (chh + 20); S.paste(im, (x, y + 16)); d_.text((x + 2, y + 2), f"#{k}  {v['size'][0]}x{v['size'][1]}", fill=(255, 235, 120), font=fnt)
        S.save(os.path.join(out, f'sheet_{si // per + 1:02d}.jpg'), quality=88); nsheet += 1
    print(len(ent), 'unique covers,', nsheet, 'sheets in', out)
if __name__ == '__main__': main()
