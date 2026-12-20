"""The art director's decision log (engine/decide.py, step 5): every choice is logged, render-time choices replace the previous
render's, the random policy drops taste rules, and a pinned tear never lands on a sleeved cover (hard rule)."""
from dataclasses import replace


def test_every_choice_lands_in_the_log(v, load, corpus_ids):
    ld, assets_for = load; cap, meta = ld(corpus_ids[0])
    v.art_direct(cap, meta, 11, assets_for(corpus_ids[0]))
    names = {e['choice'] for e in v.AD_LOG}
    for c in ('family suggestion', 'wear profile', 'wear amount', 'frame', 'labels', 'crowding', 'cut-out', 'measured'): assert c in names, c
    v.art_direct(cap, meta, 12); assert sum(e['choice'] == 'measured' for e in v.AD_LOG) == 1       # cleared, not appended across calls


def test_random_policy_uses_base_odds_only(v, load, corpus_ids):
    ld, assets_for = load; cap, meta = ld(corpus_ids[0]); pool = {'families': ['poster', 'collector', 'noir', 'kids', 'horror']}
    old = v.tune('POLICY', 'random')
    try:
        v.art_direct(cap, meta, 5, None, pool); fam = next(e for e in v.AD_LOG if e['choice'] == 'family')
        assert all(w.startswith('hard rule') for w, _ in fam['rules'])                                  # only the hard rules survive the random policy
        out = {f for _, hit in fam['rules'] for f, x in hit.items() if x == 0}; tot = sum(b for f, b in fam['base'].items() if f not in out)
        assert all(abs(fam['odds'][f] - (0. if f in out else fam['base'][f] / tot)) < 1e-9 for f in fam['odds'])
    finally:
        v.tune('POLICY', old)
    v.art_direct(cap, meta, 5, None, pool); assert next(e for e in v.AD_LOG if e['choice'] == 'family')['rules']      # art_director: the logo rule fires (no logo supplied)


def test_render_time_choices_replace_the_previous_renders(v, load, corpus_ids):
    ld, assets_for = load; cap, meta = ld(corpus_ids[0]); st = v.art_direct(cap, meta, 3, assets_for(corpus_ids[0]))
    ad = list(v.AD_LOG); counts = []
    for _ in range(2):
        v.render(cap, meta, 3, st, assets_for(corpus_ids[0])); counts.append(sum(e['at'] == 'render' for e in v.AD_LOG))
    assert counts[0] and counts[0] == counts[1]                          # replaced, not appended
    assert v.AD_LOG[:len(ad)] == ad and {'spine colour', 'tear'} & {e['choice'] for e in v.AD_LOG[len(ad):]}


def test_pinned_tear_never_lands_on_a_sleeved_cover(v, load, corpus_ids):
    ld, assets_for = load; cap, meta = ld(corpus_ids[0]); st = v.art_direct(cap, meta, 4, assets_for(corpus_ids[0]))
    v.render(cap, meta, 4, replace(st, profile='sealed', tear=True), assets_for(corpus_ids[0]))
    t = [e for e in v.AD_LOG if e['choice'] == 'tear']
    assert t[-1]['result'] is False and 'hard rule' in t[-1]['why'] and not any(s_ == 'tear_corners' and f.get('torn') for s_, f in v.TRACE)


def test_title_rule_is_hard_and_mirrors_the_render():
    """AD1: a family that prints its own title (or the real logo) never gets drawn onto a baked title that cannot be painted out,
    under every policy; the escape hatches the render has (logo card for the subject families, a title-free hero) stay open"""
    import random
    from types import SimpleNamespace as NS
    import engine.ad as AD, engine.decide as DC
    from engine.family_tables import OWN_TITLE_FAMS, LOGO_PRINT_FAMS, SUBJECT_FAMS, HERO_OWN_FAMS, TITLE_SAFE_FAMS
    P = NS(logo_on=True, title_free_hero=False, title_baked=True, title_erasable=False, logo_card=False, tags={}, have_logo=True, logo=None, tone={}, short_art=False)
    hard = [r for r in AD.FAMILY_RULES if r.hard]; assert len(hard) == 1 and 'title_erasable' in hard[0].reads
    own = sorted(set(OWN_TITLE_FAMS) - set(SUBJECT_FAMS) - set(HERO_OWN_FAMS))[0]; safe = sorted(set(TITLE_SAFE_FAMS) - set(OWN_TITLE_FAMS) - set(LOGO_PRINT_FAMS))[0]
    assert AD.title_doubles(own, P) and not AD.title_doubles(safe, P)
    assert not AD.title_doubles(own, NS(**{**vars(P), 'title_erasable': True})) and not AD.title_doubles(own, NS(**{**vars(P), 'title_baked': False}))
    for f in set(SUBJECT_FAMS) & set(OWN_TITLE_FAMS): assert not AD.title_doubles(f, NS(**{**vars(P), 'logo_card': True}))
    for f in HERO_OWN_FAMS: assert not AD.title_doubles(f, NS(**{**vars(P), 'title_free_hero': True}))
    for f in set(LOGO_PRINT_FAMS) - set(OWN_TITLE_FAMS): assert not AD.title_doubles(f, NS(**{**vars(P), 'logo_on': False}))
    old = DC.POLICY
    try:
        for pol in ('art_director', 'random'):
            DC.POLICY = pol; DC.pick('family', random.Random(1), [(own, 1.), (safe, 1.)], AD.FAMILY_RULES, P)
            assert DC.AD_LOG[-1]['odds'][own] == 0 and DC.AD_LOG[-1]['result'] == safe, pol
    finally:
        DC.POLICY = old


def test_cutout_families_need_a_character_on_a_free_draw():
    """AD2: cutposter / atari are not drawn when no clean character can be cut out, unless the user narrowed the family set (then a looser cut-out prints)"""
    from types import SimpleNamespace as NS
    import engine.ad as AD
    r = next(r for r in AD.FAMILY_RULES if r.reads == 'subject'); assert not r.hard
    for f in AD.CUTOUT_ONLY:
        assert r.fn(f, NS(free_draw=True, subject=False)) == 0 and r.fn(f, NS(free_draw=True, subject=True)) == 1 and r.fn(f, NS(free_draw=False, subject=False)) == 1
    assert r.fn('poster', NS(free_draw=True, subject=False)) == 1


def test_reads_name_real_factors():
    """every `reads` a rule or a decide() call declares (AD-MAP + the process map show them) names a measured factor,
    a Steam field, or an earlier choice: a typo or a renamed factor fails here instead of drifting in the docs"""
    import ast, glob, os, engine.ad as AD
    from engine.ad_factors import ArtworkProfile
    ok_other = {'profile', 'family', 'wear', 'have_logo', 'logo_title', 'picture flatness'}
    def known(n): return n in ok_other or n.startswith('steam ') or hasattr(ArtworkProfile, n)
    names = [x.strip() for r in AD.FAMILY_RULES for x in r.reads.split(',')]
    here = os.path.dirname(AD.__file__)
    for p in glob.glob(os.path.join(here, '*.py')):
        for n in ast.walk(ast.parse(open(p, encoding='utf-8').read())):
            if isinstance(n, ast.Call):
                for kw in n.keywords:
                    if kw.arg == 'reads' and isinstance(kw.value, ast.Constant): names += [x.strip() for x in kw.value.value.split(',')]
    for row in AD.LABEL_ODDS: names += [x.strip() for x in AD._label_reads(row[3], row[4]).split(',') if x.strip()]
    bad = sorted({n for n in names if n and not known(n)}); assert not bad, bad

