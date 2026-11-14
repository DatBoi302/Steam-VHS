#!/usr/bin/env python3
"""See what the lint sees: renders covers and draws the protected boxes (magenta = baked title, cyan = face), the registered printed elements (yellow) and the picture window (green) on top.
  python lintview.py 105600:105603 646570:646577 ...   (appid:seed pairs)  [--scale .6] [--out Build/preview/lintview.jpg]"""
import os, sys, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image, ImageDraw
import bench
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('pairs', nargs='+'); ap.add_argument('--scale', type=float, default=.6); ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'lintview.jpg')); a = ap.parse_args()
    import vhs_engine as v; tiles = []
    for pr in a.pairs:
        i, seed = (int(x) for x in pr.split(':')); cap, meta = bench.load(i); st = v.art_direct(cap, meta, seed); im = v.render(cap, meta, seed, st, bench.assets_for(i)).convert('RGB'); d = ImageDraw.Draw(im)
        if v.LAYOUT.get('box'): d.rectangle(v.LAYOUT['box'], outline=(60, 255, 90), width=2)
        for r, w, kd in v.prot_out(): d.rectangle(r, outline=(255, 0, 255) if kd == 'title' else (0, 230, 255), width=3)
        for nm, r in v.LAYOUT.get('rects', []): d.rectangle(r, outline=(255, 220, 0), width=2); d.text((r[0] + 2, r[1] + 2), nm, fill=(255, 220, 0))
        print(pr, st.family, st.profile, v.LINT); tiles.append(im.resize((int(600 * a.scale), int(900 * a.scale))))
    S = Image.new('RGB', (sum(t.width + 4 for t in tiles), tiles[0].height), (20, 20, 20)); x = 0
    for t in tiles: S.paste(t, (x, 0)); x += t.width + 4
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=85); print(a.out)
if __name__ == '__main__': main()
