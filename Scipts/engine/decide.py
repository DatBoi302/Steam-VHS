"""How every art-director choice is made, in one shape, and logged (codebase pass step 5):
base odds -> the rules that change them -> one roll of the choice's OWN named dice (engine/dice.py).

- pick()   weighted choice among options; `rules` multiply the odds, left to right; each rule that changed anything is logged
- roll()   a yes / no chance          amount()  a value in a range          choose()  one of a list, equal odds
- split()  one roll against thresholds (face 17 %, spine 7 %, else none)
- note()   a fixed outcome (no dice): a pin, a lock, a value taken from the artwork
The rr passed in may be a named stream or (render-time, legacy) a seeded Random / numpy Generator: roll / amount / split need
only .random() / .uniform(), pick / choose need random.Random. The log (AD_LOG, cleared by art_direct; render-time entries replaced each render) is what `lab.py why` prints; Docs/guides/AD-MAP.md is generated from the rule
tables and these call sites. Rules are dice (they multiply odds); a `hard` rule is one of the owner's hard rules (legible,
non-doubled title; sleeved = never damaged) and applies under every policy.
"""
from collections import namedtuple
from engine.state import AD_LOG

Rule = namedtuple('Rule', 'why reads fn hard', defaults=(False,))      # fn(option, profile) -> multiplier
AT = 'ad'       # who is choosing: 'ad' (art_direct sets it) or 'render' (render() sets it; its entries replace the previous render's, see at_render)
POLICY = 'art_director'       # dev / A-B only, set with vhs_engine.tune('POLICY', 'random'): 'random' = base odds, the AD's taste rules off (hard rules stay)


def _k(v): return v if isinstance(v, str) else repr(v)


def _log(**e): AD_LOG.append(dict(e, at=AT))


def _reads(own, rules=()):
    """'a, b' from a call's own `reads` plus its rules' (order kept, no repeats)"""
    names = [x.strip() for x in ', '.join([own or ''] + [r.reads for r in rules]).split(',') if x.strip()]
    return ', '.join(dict.fromkeys(names))


def at_render():
    """render() starts: drop the previous render's choices (the art director's stay) and log what follows as render-time"""
    global AT
    AT = 'render'; AD_LOG[:] = [e for e in AD_LOG if e.get('at') != 'render']


def pick(choice, rr, opts, rules=(), P=None, flat=False, why='', reads=''):
    """opts [(value, base weight)] -> the chosen value. flat = every option still possible gets equal odds (pool curve 'flat')
    reads: the measured factors (ArtworkProfile names) or Steam data the odds depend on; the rules' own `reads` are added (log + docs only)"""
    vals = [o for o, _ in opts]; w = [x for _, x in opts]; base = list(w); fired = []
    for r in rules:
        if POLICY == 'random' and not r.hard: continue
        m = [r.fn(v, P) for v in vals]; w = [a * b for a, b in zip(w, m)]
        hit = {_k(v): x for v, x in zip(vals, m) if x != 1}
        if hit: fired.append((r.why, hit))
    if flat: w = [1. if x > 0 else 0. for x in w]
    if w and sum(w) <= 0: w = [1.] * len(w); fired.append(('every option was ruled out: the allowed ones get equal odds', {}))
    v = rr.choices(vals, w)[0] if vals else None
    tot = sum(w) or 1.
    _log(choice=choice, kind='pick', why=why, reads=_reads(reads, rules), base={_k(a): b for a, b in zip(vals, base)}, odds={_k(a): b / tot for a, b in zip(vals, w)}, rules=fired, result=v)
    return v


def roll(choice, rr, p, why='', reads=''):
    """True with chance p"""
    v = bool(rr.random() < p); _log(choice=choice, kind='roll', why=why, reads=reads, chance=p, result=v); return v


def amount(choice, rr, lo, hi, why='', reads=''):
    v = rr.uniform(lo, hi); _log(choice=choice, kind='amount', why=why, reads=reads, range=(lo, hi), result=v); return v


def choose(choice, rr, seq, why='', reads=''):
    v = rr.choice(seq); _log(choice=choice, kind='choose', why=why, reads=reads, n=len(seq), result=v); return v


def split(choice, rr, bands, why='', reads=''):
    """one roll x in [0, 1) against cumulative thresholds: bands [(value, upto)], the last value takes the rest"""
    x = rr.random(); v = next((o for o, u in bands if x < u), bands[-1][0]); _log(choice=choice, kind='split', why=why, reads=reads, bands=bands, result=v); return v


def note(choice, why='', reads='', **facts):
    _log(choice=choice, kind='fixed', why=why, reads=reads, **facts)
