#!/usr/bin/env python3
"""Fast look-at-it tool: render covers in a process pool and write ONE labelled, downscaled contact sheet (JPG) - cheap to view, quick to iterate.
  python preview.py                                   all corpus games, seed = appid               -> Build/preview/sheet.jpg
  python preview.py --only 620 1145360 --variants 6   6 seeds per game (seed, seed+1 ...): judge how much the family/profile/layout varies
  python preview.py --seed-offset 500                 same games, different dice
  python preview.py --style '{"family":"ribbon"}'     pin Style fields (any key of Style; others stay art-directed) - e.g. check ONE family / preset over many games
  python preview.py --cols 6 --scale .5 --out X.jpg --workers 8     (scale .5 = 300x450 cells; .4 is plenty to judge composition, use 1 to inspect detail)
Each cell is captioned appid / seed / family / profile (+ ' !CWM' in red = lint: C covered face/title, W clipped by the window, M too close to the trim; details: lintrun.py) so a critique can name the exact cover; re-render one at full size with --only ID --variants 1 --scale 1."""
import os, sys, glob, argparse, json, multiprocessing
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image, ImageDraw, ImageFont
import bench
CLEAN = [945360, 264710, 1245620, 413150, 504230, 367520]; BUSY = [1145360, 1687950, 632470, 553850, 105600]
ROOT = bench.ROOT; OUT = os.path.normpath(os.path.join(HERE, '..', 'Build', 'preview'))

def _init():
    import cv2; cv2.setNumThreads(1)

def work(a):
    i, seed, style_over = a; import vhs_engine as v
    cap, meta = bench.load(i); st = v.art_direct(cap, meta, seed)
    if style_over: st = replace(st, **{k: (tuple(x) if isinstance(x, list) else x) for k, x in style_over.items()})
    r = v.render(cap, meta, seed, st, bench.assets_for(i)); lint = list(v.LINT); code = ''.join(sorted({dict(covered='C', margin='M').get(f['type'], 'W') for f in lint}))
    return i, seed, r, f'{i} s{seed} {st.family}/{st.profile}' + (f' !{code}' if code else '')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*', type=int); ap.add_argument('--set', choices=['clean', 'busy', 'all'], help='clean = calm art (Among Us, Subnautica, Elden Ring, Stardew, Celeste, Hollow Knight) so a misplaced sticker / emblem is easy to see; busy = Hades, Persona 5, Disco Elysium, Helldivers, Terraria (stress test)'); ap.add_argument('--variants', type=int, default=1); ap.add_argument('--seed-offset', type=int, default=0)
    ap.add_argument('--style'); ap.add_argument('--cols', type=int, default=6); ap.add_argument('--scale', type=float, default=.5); ap.add_argument('--out', default=os.path.join(OUT, 'sheet.jpg'))
    ap.add_argument('--workers', type=int, default=0); ap.add_argument('--quality', type=int, default=84); a = ap.parse_args()
    ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(ROOT, 'capsules', '*.jpg')))
    if a.set in ('clean', 'busy'): a.only = CLEAN if a.set == 'clean' else BUSY
    elif not a.only and a.variants > 1: a.only = CLEAN[:1]                       # a variety sheet of ONE game defaults to a calm one (Among Us); pass --only / --set busy for the stress test
    if a.only: ids = [i for i in ids if i in a.only]
    over = json.loads(a.style) if a.style else None; jobs = [(i, i + a.seed_offset + k, over) for i in ids for k in range(a.variants)]
    w = max(1, min(a.workers or min((os.cpu_count() or 2) - 1, 10), len(jobs)))
    res = list(map(work, jobs)) if w == 1 else multiprocessing.get_context('spawn').Pool(w, initializer=_init).imap(work, jobs, chunksize=1)
    cw, ch = int(600 * a.scale), int(900 * a.scale); cap_h = 16; cols = min(a.cols, len(jobs)); rows = -(-len(jobs) // cols); pad = 6
    sheet = Image.new('RGB', (cols * (cw + pad) + pad, rows * (ch + cap_h + pad) + pad), (24, 24, 26)); d = ImageDraw.Draw(sheet)
    try: f = ImageFont.truetype('arial.ttf', 12)
    except Exception: f = ImageFont.load_default()
    for k, (i, seed, r, label) in enumerate(res):
        x, y = pad + (k % cols) * (cw + pad), pad + (k // cols) * (ch + cap_h + pad); sheet.paste(r.resize((cw, ch), Image.LANCZOS) if a.scale != 1 else r, (x, y)); d.text((x + 2, y + ch + 1), label, fill=(255, 120, 100) if ' !' in label else (200, 200, 205), font=f)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); sheet.save(a.out, quality=a.quality); print(f'{len(jobs)} covers -> {a.out}  ({sheet.width}x{sheet.height})')

if __name__ == '__main__': multiprocessing.freeze_support(); main()
