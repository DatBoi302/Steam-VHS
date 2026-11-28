"""Named dice (engine/dice.py): one name per choice, so no two choices can ever share a stream."""
import ast, os, glob

ENGINE = os.path.join(os.path.dirname(__file__), '..', 'engine')


def _names():
    """[(name, file:line)] of every literal stream name: stream('x', ...) anywhere, and D('x') in art_direct (prefix 'ad.')"""
    out = []
    for p in glob.glob(os.path.join(ENGINE, '**', '*.py'), recursive=True):
        for n in ast.walk(ast.parse(open(p, encoding='utf-8').read())):
            if isinstance(n, ast.Call) and getattr(n.func, 'id', getattr(n.func, 'attr', None)) in ('stream', 'D', 'item') and n.args and isinstance(n.args[0], ast.Constant):
                out.append((('ad.' if getattr(n.func, 'id', None) == 'D' else '') + n.args[0].value, f'{os.path.basename(p)}:{n.lineno}'))
    from engine.ad import LABEL_ODDS
    out += [('ad.' + row[1], 'ad.py LABEL_ODDS') for row in LABEL_ODDS]     # label dice are named in the table
    return out


def test_every_stream_name_is_used_at_one_call_site_only():
    seen = {}
    for name, site in _names(): seen.setdefault(name, []).append(site)
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    assert not dup, f'a stream name is shared by two call sites (two choices would roll the same dice): {dup}'
    assert len(seen) >= 20                                             # the art director's choices are all named


def test_stream_depends_only_on_name_and_seed():
    from engine.dice import stream
    assert stream('ad.frame', 7).random() == stream('ad.frame', 7).random()
    assert stream('ad.frame', 7).random() != stream('ad.frame', 8).random() != stream('ad.wear', 7).random()


def test_pinning_one_field_never_moves_an_unrelated_one(v, load, corpus_ids):
    """the owner's rule (2026-11-24): a pin must never move another roll. Linked fields (profile -> wear range and sticker set,
    busy -> sticker count, family -> its own extras / spine / ground) are allowed to follow; everything else must stay."""
    ld, assets_for = load
    for i in corpus_ids[:6]:
        cap, meta = ld(i)
        for s in range(3):
            base = v.art_direct(cap, meta, i + s, assets_for(i))
            for pool, free in (({'frames': ['cream']}, {'frame', 'ground'}), ({'wear': [1.0, 1.0]}, {'wear'}), ({'labels': ['rating']}, {'labels'}),
                               ({'profiles': ['sealed']}, {'profile', 'wear', 'labels', 'busy'})):
                st = v.art_direct(cap, meta, i + s, assets_for(i), pool)
                moved = [f for f in ('family', 'profile', 'wear', 'spine', 'frame', 'labels', 'busy', 'ground', 'cutout', 'logo_title') if f not in free and getattr(st, f) != getattr(base, f)]
                assert not moved, (i, s, pool, moved)
