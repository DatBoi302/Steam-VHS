"""Measured asset dependence: for each family, render with every piece (hero, logo, icon, studio avatar) and with each piece removed (and with none): does the cover change, and does the engine silently print a different family?
-> Build/rm2/asset_need.json    python asset_sweep.py [--workers 6]"""
import sys, os, json, argparse, multiprocessing
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Build', 'audit', 'asset_need.json')
PIECES = ['hero', 'logo', 'icon', 'studio_avatar']

def work(a):
    fam, game = a
    import numpy as np, card_games as cg, vhs_engine as v
    from dataclasses import replace
    meta, cap, assets = cg.load(game); SEED = int(meta.appid or 7)
    full = {k: assets.get(k) for k in PIECES}
    base = replace(v.art_direct(cap, meta, SEED, assets), family=fam, pin=True, profile='mint', wear=.3, tear=False, cutout='none', labels=(), busy=0.)
    def run(ass):
        try:
            img = np.asarray(v.render(cap, meta, SEED, base, ass).convert('RGB')).astype(np.int16); return img, v.LAYOUT.get('family') or fam, [f['type'] for f in v.LINT], None
        except Exception as e: return None, None, [], f'{type(e).__name__}: {e}'
    ref, rfam, rl, err = run(dict(assets))
    res = dict(ref_family=rfam, ref_lint=rl, ref_err=err, drop={})
    if ref is None: return fam, game, res
    for p in PIECES + ['all']:
        ass = dict(assets);
        for k in (PIECES if p == 'all' else [p]): ass[k] = None
        img, f2, l2, e2 = run(ass)
        res['drop'][p] = dict(err=e2, family=f2, changed=None if img is None else int((np.abs(img - ref).max(2) > 12).sum()), lint=l2)
    return fam, game, res

def _init():
    import cv2; cv2.setNumThreads(1)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--workers', type=int, default=6); a = ap.parse_args()
    import vhs_engine as v
    jobs = [(f, g) for f in v.BUILDERS for g in ('HellDivers2', 'FalloutNewVegas')]; out = {}
    with multiprocessing.get_context('spawn').Pool(a.workers, initializer=_init) as P:
        for fam, game, res in P.imap_unordered(work, jobs, chunksize=1): out.setdefault(fam, {})[game] = res; print(fam, game, flush=True)
    json.dump(out, open(OUT, 'w'), indent=1); print('done')
