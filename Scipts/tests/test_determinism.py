"""Same inputs -> the same pixels. The seed rule is the foundation of 'a saved cover can be rebuilt' and of every parity check."""
import numpy as np, pytest

@pytest.mark.parametrize('off', [0, 100])
def test_render_twice_gives_identical_pixels(render_cover, corpus_ids, off):
    i = corpus_ids[0]
    a, _ = render_cover(i, off); b, _ = render_cover(i, off)
    assert np.array_equal(np.asarray(a), np.asarray(b))

def test_art_direct_twice_gives_identical_style(v, load, corpus_ids):
    ld, _ = load; cap, meta = ld(corpus_ids[1])
    assert v.art_direct(cap, meta, 77) == v.art_direct(cap, meta, 77)

def test_different_seeds_give_different_covers(render_cover, corpus_ids):
    i = corpus_ids[2]
    a, _ = render_cover(i, 0); b, _ = render_cover(i, 1)
    assert not np.array_equal(np.asarray(a), np.asarray(b))

def test_pinning_one_choice_does_not_move_the_others(v, load, corpus_ids):
    """owner rule: a pin replaces ONE draw and never re-rolls another (every choice has its own draw, made even when pinned)"""
    ld, _ = load
    for i in corpus_ids[:6]:
        cap, meta = ld(i); base = v.art_direct(cap, meta, i + 5); pin = v.art_direct(cap, meta, i + 5, None, {'profiles': ['basement']})
        assert pin.profile == 'basement'
        assert (pin.frame, pin.spine) == (base.frame, base.spine), i          # labels may follow the profile on purpose (the 'rental' sticker needs a rental)

def test_locking_a_field_applies_it_and_nothing_else(v, load, corpus_ids):
    from dataclasses import fields
    ld, _ = load; cap, meta = ld(corpus_ids[0]); base = v.art_direct(cap, meta, 9); lock = v.art_direct(cap, meta, 9, None, {'lock': {'frame': 'cream'}})
    diff = [f.name for f in fields(v.Style) if getattr(base, f.name) != getattr(lock, f.name)]
    assert set(diff) <= {'frame', 'pin'}, diff