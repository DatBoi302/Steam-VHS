#!/usr/bin/env python3
"""Write a sidecar --batch jobs file for the whole corpus:  python corpus_jobs.py [OUT.json] [--outdir DIR] [--variants N]
then:  python vhs_sidecar.py --batch OUT.json --result r.json --progress p.json [--workers N]"""
import os, sys, glob, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import steam_meta as sm
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus')); B = os.path.normpath(os.path.join(HERE, '..', 'Build'))
a = sys.argv[1:]; outdir = a[a.index('--outdir') + 1] if '--outdir' in a else os.path.join(B, 'test_out', 'corpus'); var = int(a[a.index('--variants') + 1]) if '--variants' in a else 0
dst = a[0] if a and not a[0].startswith('--') else os.path.join(B, 'corpus_jobs.json'); jobs = []
for p in sorted(glob.glob(os.path.join(ROOT, 'capsules', '*.jpg'))):
    i = int(os.path.splitext(os.path.basename(p))[0]); md = sm.get_meta(i, os.path.join(ROOT, 'cache')); md['appid'] = i
    j = dict(id=str(i), capsule=p, out=os.path.join(outdir, f'{i}.png'), seed=i, meta=md, style='auto')
    if var: j['variants'] = var
    jobs.append(j)
json.dump(jobs, open(dst, 'w', encoding='utf8')); print(len(jobs), 'jobs ->', dst)
