#!/usr/bin/env python3
"""Engine timing / profiling / pixel-parity harness (corpus capsules, no network).
  python bench.py                         time every corpus cover (art_direct + render), print per-cover ms + total
  python bench.py --only 620 105600       subset            --seed-offset N  other seeds
  python bench.py --profile [--top 25]    cProfile the run, print top functions by cumulative / own time
  python bench.py --save DIR              write PNGs (parity baseline)
  python bench.py --compare DIR           render again and report max/mean abs pixel diff vs the PNGs in DIR (exit 1 if above --tol)
  python bench.py --workers 8             render the set in a process pool (wall time)
  python bench.py --set ref55             the 50 reference games WITH their logo / hero / icon / studio avatar, rendered the way the
                                          plugin does (art_direct and render both get the assets); offline: only what is cached locally
Parity rule: after a pure speed-up, `--compare` must show maxdiff <= --tol (default 1: float32 rounding flips of 1/255 on a handful of pixels are accepted; anything larger is a real change)."""
import os, sys, glob, time, argparse, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus'))

def load(i):
    import vhs_engine as v, steam_meta as sm
    md = sm.get_meta(i, os.path.join(ROOT, 'cache')); md['tags'] = tuple(md['tags']); md['all_tags'] = tuple(md['all_tags']); meta = v.Meta(**md)
    cap = Image.open(os.path.join(ROOT, 'capsules', f'{i}.jpg')).convert('RGB')
    if cap.size != (600, 900): cap = cap.resize((600, 900), Image.LANCZOS)
    return cap, meta

def load_scan(i):
    """cached RapidOCR scan for a corpus capsule (Docs/Corpus/scan/<id>.json) when VHS_OCRSCAN=1, else None so the engine detects titles itself"""
    p = os.path.join(ROOT, 'scan', f'{i}.json')
    return json.load(open(p)) if os.path.exists(p) and os.environ.get('VHS_OCRSCAN') == '1' else None      # default: the engine finds titles itself (shipping path); VHS_OCRSCAN=1 feeds the RapidOCR cache instead

def assets_for(i):
    """render() assets for a corpus capsule: scan (VHS_OCRSCAN=1) and, with VHS_DEPTH=1, the cached depth map (python depth_fx.py --cache)"""
    a = dict(scan=load_scan(i)); dp = os.path.join(ROOT, 'scan', f'{i}_depth.png')
    if os.environ.get('VHS_DEPTH') == '1' and os.path.exists(dp): a['depth'] = Image.open(dp).convert('L')
    return a

def offline():
    """no network for a parity run: every fetcher returns 'nothing', so a ref55 render uses only the files cached under Docs/Corpus (deterministic)"""
    import urllib.request, steam_meta as sm, sgdb_assets as SG, ref55
    def _none(*a, **k): return None
    def _refuse(*a, **k): raise OSError('bench: offline')
    sm._get = _none; SG._get = _none; urllib.request.urlopen = _refuse
    la_ = SG.list_assets; SG.list_assets = lambda kind, appid: la_(kind, appid) if os.path.exists(os.path.join(SG.ROOT, f'{appid}_{kind}.json')) else []      # cached lists only: never write an empty cache entry (it would hide a real logo from later online runs)
    def _hash(appid):
        p = os.path.join(ref55.R55, f'{appid}_iconhash.txt'); return (open(p).read().strip() or None) if os.path.exists(p) else None
    ref55.steam_icon_hash = _hash

def ref55_index():
    import ref55; return json.load(open(os.path.join(ref55.R55, 'index.json')))

def one(args):
    """one cover, on the plugin's path: the same assets go to art_direct and to render (Issues T1: art_direct used to get none here)"""
    i, off, set_ = (args + ('corpus',))[:3]; import vhs_engine as v
    if set_ == 'ref55':
        import ref55; offline(); idx = ref55_index()[i]; meta, cap, a_ = ref55.load(i, idx); seed = idx['appid'] + off
    else: cap, meta = load(i); a_ = assets_for(i); seed = i + off
    t0 = time.perf_counter(); st = v.art_direct(cap, meta, seed, a_); t1 = time.perf_counter(); r = v.render(cap, meta, seed, st, a_); t2 = time.perf_counter()
    return i, r, (t1 - t0) * 1000, (t2 - t1) * 1000

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*'); ap.add_argument('--seed-offset', type=int, default=0); ap.add_argument('--profile', action='store_true')
    ap.add_argument('--top', type=int, default=25); ap.add_argument('--save'); ap.add_argument('--compare'); ap.add_argument('--tol', type=float, default=1); ap.add_argument('--workers', type=int, default=0); ap.add_argument('--set', choices=('corpus', 'ref55'), default='corpus'); a = ap.parse_args()
    if a.set == 'ref55': ids = sorted(k for k, e in ref55_index().items() if e.get('capsule')); ids = [i for i in ids if not a.only or i in a.only]
    else:
        ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(ROOT, 'capsules', '*.jpg')))
        if a.only: ids = [i for i in ids if str(i) in a.only]
    import vhs_engine as v; one((ids[0], a.seed_offset, a.set))                               # warm caches (fonts, imports) so numbers are steady-state
    jobs = [(i, a.seed_offset, a.set) for i in ids]; t0 = time.perf_counter(); res = []
    if a.profile:
        import cProfile, pstats; pr = cProfile.Profile(); pr.enable(); res = [one(j) for j in jobs]; pr.disable()
        for key in ('cumulative', 'tottime'): print(f'--- by {key}'); pstats.Stats(pr).sort_stats(key).print_stats(a.top)
    elif a.workers:
        import multiprocessing as mp
        with mp.get_context('spawn').Pool(a.workers) as p: res = p.map(one, jobs, chunksize=1)
    else: res = [one(j) for j in jobs]
    wall = (time.perf_counter() - t0) * 1000
    for i, r, ad, rd in res: print(f'{i!s:>22}  art_direct {ad:6.0f} ms  render {rd:6.0f} ms')
    print(f'TOTAL wall {wall:.0f} ms for {len(res)} covers = {wall / len(res):.0f} ms/cover   (sum art_direct {sum(r[2] for r in res):.0f}, render {sum(r[3] for r in res):.0f})')
    if a.save:
        os.makedirs(a.save, exist_ok=True)
        for i, r, _, _ in res: r.save(os.path.join(a.save, f'{i}.png'))
    if a.compare:
        worst = 0; bad = []
        for i, r, _, _ in res:
            p = os.path.join(a.compare, f'{i}.png')
            if not os.path.exists(p): print(f'{i}: no baseline'); continue
            d = np.abs(np.asarray(r, np.int16) - np.asarray(Image.open(p).convert('RGB'), np.int16)); mx = int(d.max()); worst = max(worst, mx)
            if mx > a.tol: bad.append((i, mx, float(d.mean())))
        print(f'PARITY worst maxdiff={worst} tol={a.tol} ->', 'OK' if not bad else f'FAIL {bad}'); sys.exit(1 if bad else 0)

if __name__ == '__main__': main()
