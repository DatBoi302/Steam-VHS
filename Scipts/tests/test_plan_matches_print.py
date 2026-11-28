"""The family the art director plans is the family that prints (step 5 Phase B, AD1 + AD2 guard; marked slow: ~50 renders).
Path = the sidecar's: art_direct gets the assets too (bench.py / parity do not pass them to art_direct).
Before AD1 ~25 % of covers printed another family than planned (a silent swap for a baked title, or a cut-out redraw);
AD1 / AD2 moved both checks into the AD's own odds. Allowed exception, on purpose (owner 2026-11-25): noirpanel is not ruled
out up front (any picture can be inked), so its render-time redraw may still fire."""
import pytest
pytestmark = pytest.mark.slow
REDRAW_OK = {'noirpanel'}


def _check(v, cap, meta, seed, a, tag, bad):
    from engine.state import LAYOUT, AD_LOG
    st = v.art_direct(cap, meta, seed, a); v.render(cap, meta, seed, st, a)
    printed = LAYOUT.get('family') or st.family
    swaps = [e['choice'] for e in AD_LOG if e.get('at') == 'render' and e['choice'].startswith('cover type')]
    if 'cover type (title)' in swaps or (printed != st.family and st.family not in REDRAW_OK): bad.append((tag, st.family, printed, swaps))


def test_planned_family_prints(v, load, corpus_ids):
    """corpus capsules, no logo / hero (the plain-capsule path), two seeds"""
    ld, assets_for = load; bad = []
    for off in (0, 1):
        for i in corpus_ids:
            cap, meta = ld(i); _check(v, cap, meta, i + off, assets_for(i), (i, off), bad)
    assert not bad, bad


def test_planned_family_prints_with_logos(v, ref55_set):
    """the 50 reference games WITH logo / hero (the plugin's usual path: the logo feeds the title rule through logo_on)"""
    keys, ld = ref55_set; bad = []
    for k in keys:
        cap, meta, a, appid = ld(k); _check(v, cap, meta, appid, a, k, bad)
    assert not bad, bad
