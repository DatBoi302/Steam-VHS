"""Shared fixtures for the safety-net tests (codebase pass, step 0).
Run from the repo root:   python -m pytest Scipts/tests -q          (fast: contract + invariants + determinism)
                          python -m pytest Scipts/tests -q -m slow  (adds the every-family smoke test)
Pixel parity against the saved baselines is NOT here: it is `python Scipts/rebaseline.py --check` (full size, 3 seed offsets)."""
import os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); SCIPTS = os.path.normpath(os.path.join(HERE, '..'))
if SCIPTS not in sys.path: sys.path.insert(0, SCIPTS)
import numpy as np, pytest
from dataclasses import replace
CORPUS = os.path.normpath(os.path.join(SCIPTS, '..', 'Docs', 'Corpus', 'capsules'))

def pytest_configure(config): config.addinivalue_line('markers', 'slow: renders many covers (every family, models hidden)')

@pytest.fixture(scope='session')
def v():
    import vhs_engine; return vhs_engine

def _ids(): return sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(CORPUS, '*.jpg')))

@pytest.fixture(scope='session')
def corpus_ids(): return _ids()

@pytest.fixture(scope='session')
def load(v):
    import bench
    return bench.load, bench.assets_for

@pytest.fixture(scope='session')
def dark_light(load, corpus_ids):
    """(darkest corpus id, lightest corpus id) by mean luma: the two covers every family must survive"""
    ld, _ = load; lum = {}
    for i in corpus_ids:
        cap, _m = ld(i); lum[i] = float(np.asarray(cap.convert('L').resize((60, 90))).mean())
    return min(lum, key=lum.get), max(lum, key=lum.get)

@pytest.fixture
def render_cover(v, load):
    """render_cover(corpus_id, seed_offset=0, **style_overrides) -> (PIL image, Style): the same path bench.py takes"""
    ld, assets_for = load
    def go(i, off=0, **over):
        cap, meta = ld(i); seed = i + off; a = assets_for(i); st = v.art_direct(cap, meta, seed, a)                # the plugin's path: the same assets to both (Issues T1)
        if over: st = replace(st, pin='family' in over or st.pin, **over)
        return v.render(cap, meta, seed, st, a), st
    return go

@pytest.fixture(scope='session')
def ref55_set(v):
    """(keys, load(key) -> (cap, meta, assets, seed)): the 50 reference games WITH logo / hero / icon, offline (only cached files), as bench.py --set ref55"""
    import bench, ref55
    bench.offline(); idx = bench.ref55_index(); keys = sorted(k for k, e in idx.items() if e.get('capsule'))
    def ld(k):
        meta, cap, a = ref55.load(k, idx[k]); return cap, meta, a, idx[k]['appid']
    return keys, ld
