"""The family registry (family_specs.py) is the ONE source of every per-family fact; the legacy table names are derived from it.
The golden file was captured from the tables BEFORE the refactor, so these tests prove the derivation changed nothing."""
import os, json, pytest
HERE = os.path.dirname(os.path.abspath(__file__))
GOLD = json.load(open(os.path.join(HERE, 'golden_family_tables.json'), encoding='utf-8'))
OWNER = {'KIND_BIAS_FAMILY': 'wear_decals'}          # every other table lives in vhs_engine

def _get(name):
    import importlib; return getattr(importlib.import_module(OWNER.get(name, 'vhs_engine')), name)

@pytest.mark.parametrize('name', sorted(GOLD))
def test_legacy_table_equals_its_pre_refactor_value(name):
    g = GOLD[name]; x = _get(name)
    if name == 'FAMILY_WEIGHTS': pytest.skip('equal odds on purpose since 2026-11-25 (owner); the draw order is checked below')
    if g['type'] == 'set': assert set(x) == set(g['value']) and len(x) == len(g['value'])
    elif g['type'] == 'tuple': assert set(x) == set(g['value']) and len(x) == len(g['value'])      # membership tests only (checked by grep, 2026-11-22)
    elif g['type'] == 'list': assert list(x) == g['value']                                          # order is behaviour (title-safe fallback)
    else:
        assert {k: x[k] for k in x} == g['value']
        assert list(x) == g['order'], 'iteration order of a legacy dict is behaviour (tie-breaks): it changed'

def test_raw_weights_keep_the_ads_draw_order():
    import family_specs as FS
    assert list(FS.values('weight')) == GOLD['FAMILY_WEIGHTS']['order']      # the values changed on purpose (owner 2026-11-25: equal odds); the order still feeds random.choices

def test_every_family_has_a_spec_and_a_builder(v):
    import family_specs as FS
    assert set(FS.SPECS) == set(v.BUILDERS)

def test_a_spec_never_names_an_unknown_family(v):
    import family_specs as FS
    for tbl in ('FX_FAMS', 'OWN_TITLE_FAMS', 'MATCH_ALWAYS', 'SUBJECT_FAMS', 'TITLE_SAFE_FAMS', 'SPINE_STOCK'): assert set(getattr(v, tbl)) <= set(v.BUILDERS), tbl
