"""Dump the Python metadata mapper's output for every cached app -> Delivery/.../plugin-ready/py_dump.json (the golden the TypeScript mapper steamMeta.ts is tested against: `bun run plugin-ready/parity_test.ts`). Re-run after ANY change to steam_meta.py."""
import os, sys, json, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import steam_meta as sm
ROOT = os.path.normpath(os.path.join(HERE, '..')); cache = os.path.join(ROOT, 'Docs', 'Corpus', 'cache'); out = {}
for f in sorted(glob.glob(os.path.join(cache, '*_details.json'))):
    i = int(os.path.basename(f).split('_')[0])
    try: out[str(i)] = sm.get_meta(i, cache)
    except Exception as e: print('skip', i, e)
dst = os.path.join(ROOT, 'Delivery', 'VHS-Cover-Generator', 'plugin-ready', 'py_dump.json'); json.dump(out, open(dst, 'w'), sort_keys=True); print(len(out), 'apps ->', dst)
