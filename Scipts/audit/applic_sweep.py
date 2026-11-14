"""Measured control applicability: for each Style field x family, render the family pinned at fixed seed / mint wear with each value of the field; the field 'applies' if any value changes the pixels.
python applic_sweep.py [--games 1245620 945360] [--workers 6]  -> Build/rm2/applic.json"""
import sys, os, json, argparse, multiprocessing
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Build', 'audit', 'applic.json')

def values():
    import vhs_engine as v
    return {'cutout': ['none', 'face', 'spine'], 'mirror': [True, False], 'layout': ['frame', 'full'], 'band': ['tape', 'bleed'], 'round_window': [True, False], 'motif': ['numeral', 'fan', 'ring'],
            'spine_style': ['black', 'art', 'glass'], 'spine_thumb': [True, False], 'emblem_src': ['auto', 'icon', 'subject', 'monogram'], 'spine': ['classic', 'mono', 'tint', 'bone', 'stripe'],
            'logo_title': [True, False], 'logo_mode': ['auto', 'orig', 'mono', 'accent', 'duo'], 'lockup': ['plain', 'tagline', 'studio', 'plate'], 'grade': list(v.GRADES), 'art_source': ['hero', 'capsule'],
            'ground': list(v.GROUNDS), 'stripes': list(v.STRIPES), 'accent': [(220, 40, 40), (40, 120, 220)], 'tear': [True, False], 'spine_match': ['match', 'contrast'],
            'art_fx': ['none', 'gradmap', 'posterize', 'riso', 'pop', 'stencil', 'engrave', 'comic'], 'frame': ['black', 'cream'], 'frame_style': ['gold', 'double', 'rounded', 'ornate', 'none'],
            'spine_hue': ['deep', 'soft', 'sky'], 'wrap_mode': ['overlay', 'extend'], 'overprint_layout': ['inset', 'bleed'], 'strip': ['none', 'dark', 'tint', 'paper'], 'invert': [True, False],
            'serif': [True, False], 'grid': [True, False], 'studio_style': ['plain', 'bar', 'box'], 'duo': [True, False], 'board': [True, False], 'read_down': [True, False]}

def work(a):
    gid, fam, field, vals = a
    import numpy as np, card_games as cg, vhs_engine as v
    from dataclasses import replace
    meta, cap, assets = cg.load(gid); ic = cap.crop((100, 150, 500, 550)).resize((184, 184)); assets = dict(assets, icon=ic); SEED = int(meta.appid or 7); base = replace(v.art_direct(cap, meta, SEED, assets), family=fam, pin=True, profile='mint', wear=.3, tear=False, cutout='none', labels=(), busy=0.)
    outs = []
    for val in vals:
        try:
            st = replace(base, **{field: val}); outs.append(np.asarray(v.render(cap, meta, SEED, st, assets).convert('RGB')))
        except Exception as e:
            return (gid, fam, field, None, f'{type(e).__name__}: {e}')
    ch = any(int(np.abs(o.astype(np.int16) - outs[0].astype(np.int16)).max()) > 0 for o in outs[1:])
    return (gid, fam, field, bool(ch), None)

def _init():
    import cv2; cv2.setNumThreads(1)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--games', nargs='*', default=['FalloutNewVegas', 'HellDivers2']); ap.add_argument('--workers', type=int, default=6); ap.add_argument('--fields', nargs='*'); a = ap.parse_args()
    import vhs_engine as v
    V = values(); fields = a.fields or list(V)
    jobs = [(g, f, fld, V[fld]) for fld in fields for f in v.BUILDERS for g in a.games]
    print(len(jobs), 'jobs', flush=True); res = {}; errs = []; n = 0
    with multiprocessing.get_context('spawn').Pool(a.workers, initializer=_init) as P:
        for gid, fam, fld, ch, err in P.imap_unordered(work, jobs, chunksize=1):
            n += 1
            if err: errs.append((gid, fam, fld, err))
            else: res.setdefault(fld, {}).setdefault(fam, []).append(ch)
            if n % 100 == 0: print(n, flush=True)
    out = {fld: sorted(f for f, c in fm.items() if any(c)) for fld, fm in res.items()}
    json.dump(dict(applies=out, errors=errs[:40]), open(OUT, 'w'), indent=1)
    for fld, fs in out.items(): print(f'{fld:17s} {len(fs):2d} {" ".join(fs)}')
    print('errors', len(errs))
