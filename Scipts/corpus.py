#!/usr/bin/env python3
"""Render the capsule corpus: Docs/Corpus/capsules/<appid>.jpg + cached metadata -> art-directed VHS covers + contact sheets.
usage: python corpus.py [--out DIR] [--per-sheet 4] [--seed-offset 0] [--only APPID ...] [--workers N]   (N processes; default min(cpu-1, 8); --workers 1 = serial)   (fetch first:  python steam_meta.py <ids> --capsules Docs/Corpus/capsules)"""
import os, sys, glob, argparse, json, multiprocessing
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import vhs_engine as v, steam_meta as sm
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus'))

def render_one(args):
    """one cover (module-level so a spawn pool can pickle it). returns (id, PIL image, log line)"""
    i, off = args; md = sm.get_meta(i, os.path.join(ROOT, 'cache')); md['tags'] = tuple(md['tags']); md['all_tags'] = tuple(md['all_tags']); meta = v.Meta(**md)
    cap = Image.open(os.path.join(ROOT, 'capsules', f'{i}.jpg')).convert('RGB')
    if cap.size != (600, 900): cap = cap.resize((600, 900), Image.LANCZOS)
    st = v.art_direct(cap, meta, i + off); r = v.render(cap, meta, i + off, st)
    return i, meta.title, r, f'{i:>8} {meta.title[:26]:<26} fam={st.family:<7} prof={st.profile:<8} wear={st.wear:<4} frame={st.frame:<5} spine={st.spine:<7} labels={",".join(st.labels)}'

def _init():
    import cv2; cv2.setNumThreads(1)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=os.path.join(ROOT, 'out')); ap.add_argument('--per-sheet', type=int, default=4)
    ap.add_argument('--seed-offset', type=int, default=0); ap.add_argument('--only', nargs='*', type=int); ap.add_argument('--workers', type=int, default=0); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(ROOT, 'capsules', '*.jpg')))
    if a.only: ids = [i for i in ids if i in a.only]
    workers = max(1, min(a.workers or min((os.cpu_count() or 2) - 1, 8), len(ids))); outs = []; log = []; jobs = [(i, a.seed_offset) for i in ids]
    if workers == 1: results = map(render_one, jobs)
    else: results = multiprocessing.get_context('spawn').Pool(workers, initializer=_init).imap(render_one, jobs, chunksize=1)          # imap keeps corpus order
    for i, title, r, line in results:
        r.save(os.path.join(a.out, f'{i}_{title.replace(" ", "_")}.png'), compress_level=3); outs.append((i, r)); log.append(line); print(line)
    n = a.per_sheet
    for k in range(0, len(outs), n):
        chunk = outs[k:k + n]; s = Image.new('RGB', (610 * len(chunk), 900), (30, 30, 30))
        for j, (_, r) in enumerate(chunk): s.paste(r, (j * 610, 0))
        s.save(os.path.join(a.out, f'sheet_{k // n + 1:02d}.png'))
    open(os.path.join(a.out, 'directions.txt'), 'w', encoding='utf8').write('\n'.join(log))

if __name__ == '__main__': multiprocessing.freeze_support(); main()
