#!/usr/bin/env python3
"""Edge-extension lab sheet: for some corpus games take the middle of the art, ask every extension mode (extend_lab.MODES + the critic's pick) to invent EXT rows above and below, show them side by side.
  python extend_sheet.py [--games 413150 264710 ...] [--ext 170] [--out Build/preview/extend_modes.jpg] [--modes detail quilt soft stat reflect]"""
import os, sys, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw
import bench, extend_lab as XL, vhs_engine as v
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--games', nargs='+', type=int, default=[413150, 264710, 367520, 1551360, 105600, 620]); ap.add_argument('--ext', type=int, default=170); ap.add_argument('--modes', nargs='+', default=list(XL.MODES))
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'Build', 'preview', 'extend_modes.jpg')); a = ap.parse_args(); cw, ch = 234, 450; cols = ['source'] + a.modes + ['auto']
    S = Image.new('RGB', (len(cols) * (cw + 4), len(a.games) * (ch + 16)), (20, 20, 20)); d = ImageDraw.Draw(S)
    for r, i in enumerate(a.games):
        cap, _ = bench.load(i); art = v.unletterbox(cap); A = np.asarray(art.resize((468, round(468 * art.height / art.width))), np.float32) / 255; hh = A.shape[0]; mid = A[int(hh * .22):int(hh * .22) + min(hh - int(hh * .22), 540)]      # a window that needs rows above and below
        for c, mode in enumerate(cols):
            if mode == 'source': img = np.concatenate([np.ones((a.ext, 468, 3), np.float32) * .12, mid, np.ones((a.ext, 468, 3), np.float32) * .12], 0)
            else:
                m_ = 'auto' if mode == 'auto' else mode; top = XL.extend_side(mid, a.ext, i, 'top', m_); bot = XL.extend_side(mid, a.ext, i + 1, 'bottom', m_); img = np.concatenate([top, mid, bot], 0)
            im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((cw, int(cw * img.shape[0] / 468))); S.paste(im, (c * (cw + 4), r * (ch + 16))); d.text((c * (cw + 4) + 3, r * (ch + 16) + ch + 1), f'{i} {mode}', fill=(220, 220, 100))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); S.save(a.out, quality=88); print(a.out, S.size)
if __name__ == '__main__': main()
