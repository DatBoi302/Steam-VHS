"""Rules that must hold for EVERY cover, whatever the look: the owner's standing rules turned into checks."""
import numpy as np, pytest
DAMAGE_KEYS = ('edge', 'crack', 'scuff', 'rub', 'grime', 'tear', 'corner', 'fade', 'stain', 'paper', 'fold', 'rim', 'seam', 'cap')

@pytest.mark.parametrize('prof', ['mint', 'sealed'])
def test_sleeved_profiles_carry_no_damage(v, prof):
    """owner rule 6: a sleeved artwork (sealed / mint) can NEVER carry damage"""
    p = v.PROFILES[prof]
    assert all(p.get(k, 0) == 0 for k in DAMAGE_KEYS), {k: p.get(k) for k in DAMAGE_KEYS if p.get(k, 0)}
    assert p.get('dmg', 0) == 0

@pytest.mark.parametrize('prof', ['mint', 'sealed'])
def test_pinning_damage_kinds_on_a_sleeved_cover_changes_nothing(render_cover, corpus_ids, prof):
    """a user's pinned damage kinds (Style.wear_kinds) never reach a sleeved cover: the decal pool only runs when the profile has damage.
    (The dev switch vhs_engine.FORCE_DAMAGE bypasses that gate on purpose, for lab A/B only: it is not a caller flag.)"""
    i = corpus_ids[0]; plain, _ = render_cover(i, 0, profile=prof); pinned, _ = render_cover(i, 0, profile=prof, wear_kinds=['creases', 'edgewear', 'fray'])
    assert np.array_equal(np.asarray(plain), np.asarray(pinned))
def test_every_kind_in_the_bias_table_is_a_real_decal(v):
    import wear_decals as WD
    bad = [(f, k) for f, row in WD.KIND_BIAS_FAMILY.items() for k in row if k not in WD.FUNCS]
    assert not bad, bad

def test_no_family_is_forced_clean(v):
    """owner 2026-11-22: no family stays always clean. A family's wear bias may multiply a kind but never to zero for all of them"""
    import wear_decals as WD
    for f, row in WD.KIND_BIAS_FAMILY.items(): assert any(w > 0 for w in row.values()), f

def test_render_is_a_finite_rgb_cover_of_the_standard_size(render_cover, corpus_ids):
    im, _ = render_cover(corpus_ids[4]); a = np.asarray(im)
    assert im.mode in ('RGB', 'RGBA') and im.size[0] >= 600 and im.size[1] >= 900
    assert np.isfinite(a.astype(float)).all() and a.std() > 5

def test_every_model_is_optional(v, render_cover, corpus_ids, monkeypatch):
    """project rule: a missing model is a fallback, never a crash. Hide every model file and render"""
    import vhs_models as VM
    monkeypatch.setattr(VM, '_find', lambda name: None)
    try: VM.unload()
    except Exception: pass
    im, _ = render_cover(corpus_ids[5]); assert im.size[0] > 0
