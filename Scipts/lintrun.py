#!/usr/bin/env python3
"""Corpus lint: render covers (process pool) and list what the engine's lint saw (v.LINT): covered faces / baked titles, art clipped by its window, elements too close to the trim.
  python lintrun.py [--only IDS] [--variants 8] [--seed-offset N] [--focus 0] [--no-scan] [--show 40]
--focus 0 = avoidance off (VHS_FOCUS=0): the 'before' number for A/B.  --no-scan = ignore cached baked-title boxes (what a plugin without OCR sees: faces only).
Prints counts per type, covers affected, then the first --show findings (id, seed, family, finding)."""
import os, sys, glob, argparse, collections, multiprocessing
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bench
def _init():
    import cv2; cv2.setNumThreads(1)
def work(a):
    i, seed = a; import vhs_engine as v
    cap, meta = bench.load(i); st = v.art_direct(cap, meta, seed)
    if os.environ.get('VHS_LINT_LABELS'): from dataclasses import replace as _rp; st = _rp(st, busy=.95, labels=('rating', 'burst', 'score', 'emblem', 'studio', 'new', 'hifi', 'laurel', 'vhsbox', 'credits'))      # label-heavy stress: every sticker the cover may carry
    if os.environ.get('VHS_LINT_FAMILY'): from dataclasses import replace as _rf; st = _rf(st, family=os.environ['VHS_LINT_FAMILY'], pin=True)                  # stress one family across the whole corpus (VHS_LINT_FAMILY=atari)
    v.render(cap, meta, seed, st, bench.assets_for(i)); return i, seed, st.family, [dict(f) for f in v.LINT], len(v.prot_out()), len(v.FOCUS.get('title', [])) + sum(len(x[1]) for x in v.FOCUS.get('faces', {}).values())
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*', type=int); ap.add_argument('--variants', type=int, default=4); ap.add_argument('--seed-offset', type=int, default=0)
    ap.add_argument('--focus', default='1'); ap.add_argument('--labels', action='store_true', help='stress: busy .95 + every label'); ap.add_argument('--no-scan', action='store_true'); ap.add_argument('--ocr', action='store_true', help='use the RapidOCR cache instead of the in-engine detector'); ap.add_argument('--show', type=int, default=40); ap.add_argument('--workers', type=int, default=0); a = ap.parse_args()
    os.environ['VHS_FOCUS'] = a.focus
    if a.labels: os.environ['VHS_LINT_LABELS'] = '1'
    if a.no_scan: os.environ['VHS_TITLE_DETECT'] = '0'
    if a.ocr: os.environ['VHS_OCRSCAN'] = '1'
    ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(bench.ROOT, 'capsules', '*.jpg')))
    if a.only: ids = [i for i in ids if i in a.only]
    jobs = [(i, i + a.seed_offset + k) for i in ids for k in range(a.variants)]; w = a.workers or min((os.cpu_count() or 2) - 1, 10)
    with multiprocessing.get_context('spawn').Pool(w, initializer=_init) as p: res = p.map(work, jobs, chunksize=1)
    cnt = collections.Counter(); bad = 0; lines = []
    cov = collections.defaultdict(lambda: [0, 0])                                            # family -> [covers that have something to protect, of which the lint could map it onto the print]
    for i, seed, fam, lint, nmap, nraw in res:
        if nraw: cov[fam][0] += 1; cov[fam][1] += bool(nmap)
        bad += bool(lint)
        for f in lint: cnt[f['type'] + ':' + f.get('what', f.get('by', ''))] += 1; lines.append(f"{i} s{seed} {fam}: " + ' '.join(f'{k}={v}' for k, v in f.items()))
    print(f'{len(res)} covers, {bad} with findings ({100 * bad / max(len(res), 1):.0f}%), {sum(cnt.values())} findings   [focus={a.focus} scan={"off" if a.no_scan else "on"}]')
    for k, n in cnt.most_common(): print(f'  {n:4d}  {k}')
    for l in lines[:a.show]: print('  ' + l)
    tot = [sum(c[k] for c in cov.values()) for k in (0, 1)]; print(f'lint reach: {tot[1]}/{tot[0]} covers with a face / baked title had it mapped onto the print;  unmapped families (no crop/fit through the shared helpers): ' + ', '.join(f'{f} {c[1]}/{c[0]}' for f, c in sorted(cov.items()) if c[0] and c[1] < c[0]))
if __name__ == '__main__': multiprocessing.freeze_support(); main()
