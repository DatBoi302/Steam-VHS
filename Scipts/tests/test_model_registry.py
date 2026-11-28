"""The model registry (model_registry.py): roles, candidates, fallbacks, and the fill-model choice that used to be hard-wired in vhs_models.
Project rule under test: every model is optional, a missing one falls back (and says so), nothing here needs onnxruntime or a model file."""
import os, itertools, pytest
import model_registry as MR
SC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

def have(*keys): return lambda f: any(MR.spec(k).file == f for k in keys)

def test_every_model_file_in_the_models_folder_is_registered():
    d = os.path.join(SC, '..', 'Models'); files = [f for f in os.listdir(d) if f.endswith('.onnx')]
    assert not [f for f in files if MR.spec(f) is None], 'a model file with no registry row'

def test_every_spec_has_a_role_with_a_fallback():
    for m in MR.MODELS: assert m.role in MR.ROLES and MR.ROLES[m.role].fallback, m

def test_no_two_models_of_a_role_share_a_rank():
    for r in MR.ROLES: ranks = [m.rank for m in MR.candidates(r)]; assert len(ranks) == len(set(ranks)), r

def test_auto_picks_the_best_installed():
    assert MR.resolve('fill', have('lama', 'migan'))[0].key == 'lama'
    assert MR.resolve('fill', have('migan'))[0].key == 'migan'
    assert MR.resolve('cutout', have('u2netp'))[0].key == 'u2netp' and MR.resolve('cutout', have('u2netp', 'birefnet'))[0].key == 'birefnet'

def test_nothing_installed_is_a_fallback_not_an_error():
    m, note = MR.resolve('fill', have()); assert m is None and 'fallback' in note

def test_a_named_model_that_is_missing_falls_back_and_says_so():
    m, note = MR.resolve('fill', have('migan'), want='lama'); assert m.key == 'migan' and 'asked lama' in note

def test_an_unknown_name_is_auto_with_a_note():
    m, note = MR.resolve('fill', have('lama'), want='nonsense'); assert m.key == 'lama' and 'unknown' in note

FILL_CASES = list(itertools.product([None, '', 'auto', 'lama', 'migan', 'LAMA'], [(), ('migan',), ('lama',), ('lama', 'migan')]))
@pytest.mark.parametrize('want,inst', FILL_CASES)
def test_fill_model_is_unchanged_from_before_the_registry(monkeypatch, want, inst):
    """oracle = the vhs_models.fill_model() body before step 2b: EVERY case, including a named model that is not installed (it stays named; the registry resolver's fall-back-to-auto is a separate, proposed change)"""
    import vhs_models as VM
    monkeypatch.setattr(VM, 'available', have(*inst)); monkeypatch.setattr(VM, 'FILL_OVERRIDE', want); monkeypatch.delenv('VHS_FILLMODEL', raising=False)
    w = str(want or 'auto').lower()
    old = 'migan' if w == 'migan' else ('lama' if 'lama' in inst and w in ('auto', 'lama') else 'migan')
    assert VM.fill_model() == old

def test_vhs_models_constants_come_from_the_registry():
    import vhs_models as VM
    assert (VM.MIGAN, VM.LAMA, VM.U2NETP, VM.DEPTH, VM.HQ) == tuple(MR.file(k) for k in ('migan', 'lama', 'u2netp', 'depth_anything', 'birefnet'))

def test_facts_lists_every_role_and_candidate():
    f = MR.facts(have('migan'), in_use=dict(fill='migan'))
    assert set(f) == set(MR.ROLES) and f['fill']['in_use'] == 'migan'
    assert [c['installed'] for c in f['fill']['candidates']] == [False, True]
