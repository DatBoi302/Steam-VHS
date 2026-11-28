"""Outside code SETS engine attributes and the engine must see it (codebase pass, guard for step 3 / 4).
The contract test only proves a name exists. Once code moves into other modules, a write such as
`vhs_engine.FORCE_DAMAGE = [...]` or a monkeypatch of `vhs_engine.apply_labels` can silently stop reaching
the code that reads it (a stale copy in the new module). These tests fail in that case.
Real writers found 2026-11-23: vhs_sidecar (CUTOUT_MODEL, vhs_models.FILL_OVERRIDE), cutout_sheet (NOTCH_FORCE),
symbol_audit / weights_audit (patch apply_labels, build_ink, spaced, find_logo, plan_fit), dev/lab.py set_tunable.
Since step 4 every such write goes through vhs_engine.tune(name, value); test_no_script_writes_engine_names_directly
keeps it that way."""
import numpy as np, pytest


def test_force_damage_set_from_outside_changes_the_cover(v, render_cover, corpus_ids):
    i = corpus_ids[0]
    base, _ = render_cover(i)
    old = v.tune('FORCE_DAMAGE', ['scratches', 'ring'])
    try: forced, _ = render_cover(i)
    finally: v.tune('FORCE_DAMAGE', old)
    assert not np.array_equal(np.asarray(base), np.asarray(forced))


def test_fill_override_set_from_outside_reaches_fill_model():
    import vhs_models as vm
    old = vm.FILL_OVERRIDE
    try:
        for want in ('migan', 'lama'):
            vm.FILL_OVERRIDE = want
            got = vm.fill_model()
            got = got[0] if isinstance(got, tuple) else got
            assert got in ('migan', 'lama')
            if want == 'migan': assert got == 'migan'
    finally: vm.FILL_OVERRIDE = old


@pytest.mark.parametrize('name', ['apply_labels', 'spaced', 'plan_fit'])
def test_tuned_engine_function_is_called_by_render(v, render_cover, corpus_ids, name):
    real = getattr(v, name); calls = []
    def spy(*a, **k):
        calls.append(1); return real(*a, **k)
    v.tune(name, spy)
    try: render_cover(corpus_ids[0])
    finally: v.tune(name, real)
    assert getattr(v, name) is real
    assert calls, f'render() no longer calls vhs_engine.{name} through the module (a patch from outside would not reach it)'


def test_no_script_writes_engine_names_directly():
    """a plain `vhs_engine.X = ...` (or setattr) in a script would silently stop reaching the module that reads X"""
    import ast, os, glob
    scipts = os.path.normpath(os.path.join(os.path.dirname(__file__), '..')); bad = []
    for p in glob.glob(os.path.join(scipts, '*.py')) + glob.glob(os.path.join(scipts, 'dev', '*.py')) + glob.glob(os.path.join(scipts, 'tests', '*.py')):
        t = ast.parse(open(p, encoding='utf-8').read())
        al = {a.asname or a.name for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names if a.name == 'vhs_engine'}
        al |= {tg.id for n in ast.walk(t) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Attribute) and n.value.attr in ('v', 'vhs_engine') for tg in n.targets if isinstance(tg, ast.Name)}   # v = review_sheet.v
        for n in ast.walk(t):
            tg = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AugAssign) else []
            for x in tg:
                for e in (x.elts if isinstance(x, ast.Tuple) else [x]):
                    if isinstance(e, ast.Attribute) and e.attr != '_audit_on' and ((isinstance(e.value, ast.Name) and e.value.id in al) or (isinstance(e.value, ast.Attribute) and e.value.attr in ('v', 'vhs_engine'))): bad.append(f'{os.path.basename(p)}:{n.lineno} {ast.unparse(e)} =')
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'setattr' and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id in al: bad.append(f'{os.path.basename(p)}:{n.lineno} setattr({n.args[0].id}, ...)')
    assert not bad, 'use vhs_engine.tune(name, value) instead: ' + '; '.join(bad)


def test_subject_redraw_runs_its_call_time_import(v, load):
    """_subject_redraw imports BUILDERS at call time (the only non-verbatim line of the step-4 split); this AD draw reaches it
    (corpus 620, seed 652 since the named dice of 2026-11-24: an auto atari draw redrawn as another family). If the art director changes, find another case."""
    ld, assets_for = load
    cap, meta = ld(620); st = v.art_direct(cap, meta, 652)
    if st.family not in v.SUBJECT_FAMS: pytest.skip('case drifted: the AD no longer draws a cut-out family here')
    real = v._subject_redraw; calls = []
    def spy(*a, **k):
        calls.append(1); return real(*a, **k)
    v.tune('_subject_redraw', spy)
    try: v.render(cap, meta, 652, st, assets_for(620))
    finally: v.tune('_subject_redraw', real)
    if not calls: pytest.skip('case drifted: no redraw on this cover any more')
    assert v.LAYOUT.get('family') not in v.SUBJECT_FAMS
