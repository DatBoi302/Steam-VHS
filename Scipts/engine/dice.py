"""Named dice: every random choice draws from its OWN stream, seeded by (stream name, seed) (codebase pass step 5, owner 2026-11-24).

Why: with one shared stream, a pin (or one extra draw anywhere) shifted every later roll, so pinning the frame
changed the labels. A named stream depends only on its name and the seed: a pin, a new label or a new rule can never
move another choice.

Rules (tests/test_dice.py enforces the first):
- One literal name per call site; a name is never reused for a second choice. A new choice gets a NEW name.
- After the first PUBLIC build a seed must keep its cover: never rename a stream or change the order / kind of its
  draws (choices vs random vs uniform). Change odds by changing weights, which keeps the stream untouched.
- Names: 'ad.<choice>' for art_direct, 'render.<choice>' for choices made while printing.
"""
import random


def stream(name, seed):
    """the random.Random of one choice for this seed (str seeding: stable across runs and Python 3 versions)"""
    return random.Random(f'{name}/{int(seed)}')


def item(name, seed, key):
    """the stream of ONE item inside a named choice (e.g. each sticker's own tilt): adding or dropping a sticker never moves another's roll"""
    return random.Random(f'{name}/{int(seed)}/{key}')
