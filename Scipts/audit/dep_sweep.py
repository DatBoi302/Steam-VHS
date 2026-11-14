"""Control dependencies, measured: for each family, each family-specific control A and each other family-specific control B (and each value b of B), does A still change the pixels when B = b?
A control that is inert under some b but live under others 'requires' B in those values. -> Build/rm2/deps.json   python dep_sweep.py [--workers 6]"""
import sys, os, json, argparse, multiprocessing
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Build', 'audit', 'deps.json')
SKIP = {'family', 'labels', 'labels_max', 'busy', 'profile', 'wear', 'tear', 'meta_use', 'cutout', 'spine_match', 'logo_title', 'art_fx', 'frame', 'accent'}

def work(a):
    fam, A, B = a
    import numpy as np, card_games as cg, vhs_engine as v
    from dataclasses import replace
    from applic_sweep import values
    V = values(); meta, cap, assets = cg.load('HellDivers2'); SEED = int(meta.appid or 7)
    base = replace(v.art_direct(cap, meta, SEED, assets), family=fam, pin=True, profile='mint', wear=.3, tear=False, cutout='none', labels=(), busy=0.)
    res = {}
    for b in V[B]:
        outs = []
        for val in V[A]:
            try: outs.append(np.asarray(v.render(cap, meta, SEED, replace(base, **{B: b, A: val}), assets).convert('RGB')).astype(np.int16))
            except Exception as e: outs = None; break
        res[str(b)] = None if outs is None else any(int(np.abs(o - outs[0]).max()) > 0 for o in outs[1:])
    return fam, A, B, res

def _init():
    import cv2; cv2.setNumThreads(1)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--workers', type=int, default=6); a = ap.parse_args()
    import vhs_engine as v
    sc = {c['field']: c['families'].split() for c in v.STYLE_SCHEMA if c['families'] != '*' and c['field'] not in SKIP and isinstance(c.get('values'), list)}
    jobs = [(f, A, B) for f in v.BUILDERS for A in sc if f in sc[A] for B in sc if B != A and f in sc[B]]
    print(len(jobs), 'jobs', flush=True); res = {}; n = 0
    with multiprocessing.get_context('spawn').Pool(a.workers, initializer=_init) as P:
        for fam, A, B, r in P.imap_unordered(work, jobs, chunksize=1):
            n += 1; res.setdefault(fam, {}).setdefault(A, {})[B] = r
            if n % 20 == 0: print(n, flush=True)
    req = {}
    for fam, d in res.items():
        for A, gates in d.items():
            for B, r in gates.items():
                live = [b for b, x in r.items() if x]; dead = [b for b, x in r.items() if x is False]
                if live and dead: req.setdefault(A, {}).setdefault(fam, {})[B] = live
                if not live and dead and len(r) > 0: req.setdefault('_never_live', {}).setdefault(fam, []).append((A, B))
    json.dump(dict(raw=res, requires=req), open(OUT, 'w'), indent=1)
    for A, d in req.items(): print(A, json.dumps(d))
