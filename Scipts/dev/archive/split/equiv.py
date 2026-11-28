"""Step-4 equivalence check: the frozen monolith (dev/split/monolith.py) and the split engine (vhs_engine facade)
render the same pixels for EVERY family pinned on several corpus games, plus the art director's own draws.
Each engine runs in its OWN process (they share constraints.PRINT hooks and engine.state), and the monolith is run
from a temporary copy inside Scipts/ so its HERE / resource paths are the real ones.
  python Scipts/dev/archive/split/equiv.py [n_games=3]"""
import os, sys, subprocess, shutil, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); SCIPTS = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
MONO = os.path.normpath(os.path.join(SCIPTS, '..', 'Docs', 'history', 'vhs_engine-monolith-2026-11-23.py'))      # archived 2026-11-23

def dump(which, out, n):
    sys.path.insert(0, SCIPTS)
    if which == 'old':
        import importlib.util
        spec = importlib.util.spec_from_file_location('vhs_engine', os.path.join(SCIPTS, '_monolith_tmp.py'))
        E = importlib.util.module_from_spec(spec); sys.modules['vhs_engine'] = E; spec.loader.exec_module(E)
    import vhs_engine as E, bench, numpy as np
    from dataclasses import replace
    corpus = os.path.join(SCIPTS, '..', 'Docs', 'Corpus', 'capsules')
    ids = sorted(int(os.path.splitext(f)[0]) for f in os.listdir(corpus) if f.endswith('.jpg'))
    games = ids[::max(1, len(ids) // n)][:n]; res = {}; calls = [0]
    real = E._subject_redraw
    def spy(*a, **k): calls[0] += 1; return real(*a, **k)
    (E.tune if hasattr(E, 'tune') else (lambda nm, v: setattr(E, nm, v)))('_subject_redraw', spy)
    for i in games:
        cap, meta = bench.load(i); assets = bench.assets_for(i)
        for fam in [None] + list(E.BUILDERS):
            st = E.art_direct(cap, meta, i + 7)
            if fam: st = replace(st, family=fam, pin=True)
            im = np.asarray(E.render(cap, meta, i + 7, st, assets))
            res[f'{i}|{fam or "AD"}'] = im; res[f'{i}|{fam or "AD"}|meta'] = np.frombuffer((repr(st) + repr(list(E.NOTES))).encode(), np.uint8)
    print(which, '_subject_redraw calls:', calls[0], file=sys.stdout); np.savez_compressed(out, **res)

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--dump': dump(sys.argv[2], sys.argv[3], int(sys.argv[4])); sys.exit(0)
    import numpy as np
    n = sys.argv[1] if len(sys.argv) > 1 else '3'; tmp = tempfile.mkdtemp(); tmpmono = os.path.join(SCIPTS, '_monolith_tmp.py')
    shutil.copy(MONO, tmpmono)
    try:
        for w in ('old', 'new'): subprocess.run([sys.executable, __file__, '--dump', w, os.path.join(tmp, w + '.npz'), n], check=True, stderr=subprocess.DEVNULL)
    finally: os.remove(tmpmono)
    A, B = np.load(os.path.join(tmp, 'old.npz')), np.load(os.path.join(tmp, 'new.npz'))
    keys = sorted(k for k in A.files if not k.endswith('|meta')); bad = []
    for k in keys:
        a, b = A[k], B[k]
        if a.shape != b.shape or not np.array_equal(a, b) or not np.array_equal(A[k + '|meta'], B[k + '|meta']):
            bad.append((k, int(np.abs(a.astype(int) - b.astype(int)).max()) if a.shape == b.shape else 'shape'))
    print(f'{len(keys)} renders compared (old monolith vs split engine, separate processes); differences: {bad if bad else "NONE"}')
    shutil.rmtree(tmp, ignore_errors=True); sys.exit(1 if bad else 0)
