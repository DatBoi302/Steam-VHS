"""The art director: family choice and art_direct() (every draw of a Style).
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import re
from dataclasses import replace
import numpy as np
from engine.family_tables import FACE_BASE, FAMILY_WEIGHTS, NOASSET, NEEDS_LOGO, OWN_TITLE_FAMS, LOGO_PRINT_FAMS, SUBJECT_FAMS, HERO_OWN_FAMS
from engine.ad_factors import tag_scores, ArtworkProfile
from engine.fit import QUIET
from engine.parts import find_logo
from engine.style import Style, PROFILES
from engine.families import BUILDERS
from engine.dice import stream
import engine.decide as DC
from engine.decide import Rule, pick, roll, amount, choose, split, note
from engine.state import AD_LOG

def choose_family_scored(art, st, plan, meta, logo=None):
    """(family, {tag family: score}): the best tag-driven family above the .55 cutoff, else 'budget' for busy edges + an extractable wordmark, else 'poster'"""
    if st.family != 'auto': return st.family, {}
    sc = tag_scores(meta); best, bs = None, .55
    for f, s_ in sc.items():
        if s_ >= bs: best, bs = f, s_
    if best: return best, sc
    if plan['et'] >= QUIET and plan['eb'] >= QUIET and (find_logo(art) if logo is None else logo()): return 'budget', sc
    return 'poster', sc

def choose_family(art, st, plan, meta): return choose_family_scored(art, st, plan, meta)[0]
TAG_P = (.15, .20, .40)     # a tag-driven family (horror for 'Horror' games ...) is used with probability min(.60, .20 + .25 * tag score) instead of always, and boosts its draw weight otherwise

WEAR_BANDS = {                                       # preset wear bands: (profile, wear lo, wear hi, weight) - Pristine = the top ~25 % of the quality range, Average the middle, Poor the bottom
    'pristine': (('sealed', .4, .7, .30), ('mint', .5, .9, .20), ('nearmint', .4, .8, .33), ('nearmint', 1.0, 1.5, .17)),      # ~50 % still in plastic, ~33 % unsleeved but perfect, the rest near-perfect (a soft corner, a hairline crease); never rental / sunned damage
    'average': (('rental', .6, 1.1, .50), ('sunned', .6, 1.1, .30), ('mint', .9, 1.1, .20)),
    'poor': (('rental', 1.1, 1.6, .35), ('basement', 1.2, 1.8, .35), ('sunned', 1.1, 1.5, .30))}

def title_doubles(f, P):
    """family f would print its own title (or the real logo) over a baked title that the render cannot paint out: the owner's hard
    rule 'a legible, non-doubled title' (AD1). Mirrors pipeline.render's paint-out / swap branch, cheapest test first"""
    if not (f in OWN_TITLE_FAMS or (f in LOGO_PRINT_FAMS and P.logo_on and not P.title_free_hero)): return False
    if f in HERO_OWN_FAMS and P.title_free_hero: return False         # its picture window shows the title-free hero instead
    if not P.title_baked or P.title_erasable: return False
    return not (f in SUBJECT_FAMS and P.logo_card)                     # a logo card is redrawn, not painted out

CUTOUT_ONLY = ('cutposter', 'atari')      # cut-out families that need a clean character (noirpanel is not here: it can ink a flat picture whole, its own redraw stays the net)

# ---- the art director's odds, as data (Docs/guides/AD-MAP.md is generated from these tables) ----
FAMILY_RULES = (                     # multiply FAMILY_WEIGHTS[f], left to right, when the family is drawn from the library
    Rule('hard rule: the family prints its own title over a baked one that cannot be painted out', 'title_baked, title_erasable, logo_card, title_free_hero', lambda f, P: 0. if title_doubles(f, P) else 1., True),
    Rule('store tags point at this family', 'tags', lambda f, P: 1. + 2. * min(P.tags.get(f, 0), 1.)),
    Rule('the family prints the real logo and none was supplied', 'have_logo', lambda f, P: (1. if P.have_logo else NOASSET.get(f, .2)) if f in NEEDS_LOGO else 1.),
    Rule('budget: a clean wordmark was found in the capsule', 'logo', lambda f, P: 1.3 if f == 'budget' and P.logo else 1.),
    Rule('tone: grim art / tags favour serious families, mute playful ones', 'grim', lambda f, P: P.tone.get(f, 1.)),
    Rule('a cut-out family needs a clean character to cut out (a picked family set prints a looser cut-out instead)', 'subject', lambda f, P: 0. if f in CUTOUT_ONLY and P.free_draw and not P.subject else 1.),
    Rule('letterboxed art would leave a black block under the tall poster', 'short_art', lambda f, P: 0. if f == 'poster' and P.short_art else 1.),
)
PROFILE_ODDS = {'rental': .5, 'mint': .12, 'sunned': .22, 'basement': .16, 'sealed': .10, 'nearmint': .12}      # owner 2026-11-25: sealed and nearmint swapped (a sealed copy is the rarer treat)
WEAR_RANGE = {'mint': (.5, .9), 'rental': (.8, 1.3), 'sunned': (.8, 1.3), 'basement': (1.0, 1.5),     # 2026-11-28 (owner, live test: "EXTREME wear" at 1.5 / 1.78): the top of each range pulled in; the middle of the range is unchanged
 'sealed': (.4, .7), 'nearmint': (.4, 1.2)}
SPINE_ODDS = (('auto', .45), ('classic', .15), ('bone', .15), ('stripe', .13), ('mono', .12))       # poster family only
SPINE_LOGO_TREATMENTS = (('after', .8), ('muted', .2)) # spine-only treatment: keep the approved AFTER look as default; sometimes soften color/ink for a print variation
FRAME_DECK = ['black'] * 78 + ['cream'] * 22
LABEL_ODDS = (                       # (label, dice name, when it can appear, when(P, family, labels so far), chance(P)); this order feeds the shuffle
    ('rating', 'label.rating', 'the game has an age rating (always at 16+)', lambda P, f, lab: bool(P.meta.rating), lambda P: .5 if P.age >= 16 else .3),      # was 1.0 at 16+: the same 17+ box on every gen of a mature game (owner live test, DEATHLOOP)
    ('new', 'label.new', 'released 2024 or later', lambda P, f, lab: P.meta.year.isdigit() and int(P.meta.year) >= 2024, lambda P: .35),          # live test 2026-11-26: .7 put the corner ribbon on 7 of 12 covers of a new game
    ('burst', 'label.burst', 'a store badge other than 1 PLAYER', lambda P, f, lab: bool(P.meta.badge) and P.meta.badge != '1 PLAYER', lambda P: .45),
    ('burst', 'label.burst_grind', "grindhouse's own NOW ON VIDEO burst, when no badge burst", lambda P, f, lab: f == 'grindhouse' and 'burst' not in lab, lambda P: .5),
    ('score', 'label.score', 'the game has a review score', lambda P, f, lab: bool(P.meta.score), lambda P: .34),
    ('emblem', 'label.emblem', 'any game', lambda P, f, lab: True, lambda P: .3),
    ('tape', 'label.tape', 'any game', lambda P, f, lab: True, lambda P: .12),
    ('studio', 'label.studio', 'the developer or publisher is known', lambda P, f, lab: bool(P.meta.dev or P.meta.publisher), lambda P: .28),
)
BUSY_BASE = {'sealed': .75, 'mint': .65, 'nearmint': .6, 'rental': .45, 'sunned': .4, 'basement': .35}      # sticker crowding by wear profile
GLYPH_POOL = ['ntsc', 'diamond', 'laurel', 'vhsbox', 'credits', 'tagband']      # LT57 (owner: some marks spawn far more than others): vhsbox and credits were listed twice (20 % each vs 10 %); the banner is a claim and was filtered after the draw anyway; the laurel is drawn only when the game has a true award (below); LT63 (owner): the HIFI box is a spine mark, it no longer spawns on the face
from engine.labels import true_award as _true_award                 # printed with the art (owner's sort 2026-11-26, Review/Item4c)
CLAIM_LABELS = ('price', 'lowprice', 'seal', 'banner', 'stamp', 'holo')      # 2026-11-28 (owner): made-up claims about the game (a price, an edition, "rental only", "genuine"): never drawn by default; opt-in through pool.claims (control `invented_marks`) or by naming the label in pool.labels
STICKER_POOL = {'mint': ['seal', 'holo', 'price', 'barcode', 'gridbadge', 'globe', 'tile'], 'rental': ['price', 'lowprice', 'strip', 'stamp', 'barcode', 'gridbadge', 'globe', 'tile']}   # stuck on afterwards, by profile group (sleeved / near-new vs handled); grid badge / globe / tile moved here from the glyphs (owner's sort)

def _label_reads(when, chance):
    """what a LABEL_ODDS row reads, from its two lambdas' code: measured factors by name, Steam fields as 'steam <field>' (log + docs only)"""
    from engine.ad_factors import ArtworkProfile
    out = []
    for n in when.__code__.co_names + chance.__code__.co_names:
        if n in ('rating', 'year', 'badge', 'score', 'dev', 'publisher'): out.append('steam ' + n)
        elif hasattr(ArtworkProfile, n): out.append(n)
    return ', '.join(dict.fromkeys(out))

def art_direct(capsule, meta, seed, assets=None, pool=None):
    """the 'art director': picks family, wear profile, spine, frame and which labels to print, from the art + metadata, deterministic per seed (use the appid).
    Every choice is weighted, not random-uniform, so output stays plausible while neighbours on the shelf differ. Each choice rolls its own named
    dice (engine/dice.py) and is logged (engine/decide.py -> AD_LOG, `lab.py why`).
    `pool` narrows / steers the draw (all keys optional; anything left out stays random):
        families: [..] allowed families | profiles: [..] | wear: [lo, hi] | labels: [..] allowed labels | labels_max: int | frames: [..] | lock: {Style field: value} applied last (user's fixed choices)"""
    AD_LOG.clear(); DC.AT = 'ad'; pool = pool or {}; D = lambda name: stream('ad.' + name, seed); lock = pool.get('lock') or {}
    P = ArtworkProfile(capsule, meta, assets, hero_on=lock.get('art_source') == 'hero')
    # 0 title source first (its own dice, so the order changes no other draw): the title rule needs to know whether the real logo is printed
    lt_ = roll('logo as title', D('logo_title'), .8, "the game's logo on ~80 % of covers, a period typeface on the rest (only when a logo is supplied)", reads='have_logo') if P.have_logo else None
    P.logo_on = P.have_logo and lock.get('logo_title', lt_) is not False; P.free_draw = not pool.get('families')
    spine_logo_treatment = pick('spine logo treatment', D('spine_logo_treatment'), SPINE_LOGO_TREATMENTS,
                                why='AFTER is the normal treatment; occasionally print a muted spine-logo variant', reads='have_logo, logo_title') if P.logo_on else 'after'
    # 1 family: a tag-driven family (or budget) is suggested by the art + tags, kept only sometimes; else a weighted draw from the library
    fam, SC = choose_family_scored(P.art, Style(), P.plan, meta, logo=lambda: P.logo); note('family suggestion', 'store tags (score >= .55) or busy edges + a findable wordmark (budget), else poster', reads='tags, plan, logo', suggested=fam)
    allowed = [f for f in (pool.get('families') or list(FAMILY_WEIGHTS)) if f in BUILDERS]
    rf = D('family')
    if fam == 'budget' and not roll('keep budget', rf, .15, "choose_family's budget rule fires on many busy capsules: keep it only now and then"): fam = 'poster'
    elif fam not in ('poster', 'budget') and not roll('keep the tag family', rf, min(TAG_P[2], TAG_P[0] + TAG_P[1] * min(SC.get(fam, 0), 1.)), 'tag-driven family: theme-leaning, not a lock (Subnautica was 100 % horror)', reads='tags'): fam = 'poster'
    if fam != 'poster' and title_doubles(fam, P): note('family suggestion', 'hard rule: it would print its own title over a baked one that cannot be painted out; drawn from the library instead', reads='title_baked, title_erasable, logo_card, title_free_hero', dropped=fam); fam = 'poster'
    if fam == 'poster' or pool.get('families'):      # no tag-driven family (or the user restricted the set): weighted draw from the allowed library
        fam = pick('family', rf, [(f, FAMILY_WEIGHTS.get(f, .05)) for f in allowed], FAMILY_RULES, P, flat=pool.get('curve') == 'flat', why='library draw: FAMILY_WEIGHTS x rules (pool curve flat = equal odds)') if allowed else 'poster'
    # 2-4 wear: profile, amount in its range; a preset band (Pristine / Average / Poor) replaces both
    profiles = [p for p in (pool.get('profiles') or ['rental', 'mint', 'sunned', 'basement', 'sealed', 'nearmint']) if p in PROFILES]
    profile = pick('wear profile', D('profile'), [(p, PROFILE_ODDS[p]) for p in profiles], why='fixed odds (PROFILE_ODDS), narrowed by pool.profiles')
    lo, hi = WEAR_RANGE[profile]
    if pool.get('wear'): lo, hi = float(pool['wear'][0]), float(pool['wear'][1])
    wear = amount('wear amount', D('wear'), lo, hi, "uniform in the profile's range (WEAR_RANGE) or pool.wear", reads='profile')
    if pool.get('band') in WEAR_BANDS:                                                                          # preset wear band: its own draw, so every other choice of the seed stays put
        rw_ = D('band'); ops_ = [o_ for o_ in WEAR_BANDS[pool['band']] if not pool.get('profiles') or o_[0] in pool['profiles']] or list(WEAR_BANDS[pool['band']])      # the band's choices narrowed to the pool's profiles (when any remain)
        pk_ = pick('wear band', rw_, [(o_, o_[3]) for o_ in ops_], why=f"preset band '{pool['band']}' (WEAR_BANDS): profile + amount range"); profile = pk_[0]; w0_, w1_ = pk_[1], pk_[2]
        if pool.get('wear'): a_, b_ = max(w0_, float(pool['wear'][0])), min(w1_, float(pool['wear'][1])); w0_, w1_ = (a_, b_) if a_ <= b_ else (w0_, w1_)      # ... and its amount to the overlap with the pool's wear range (no overlap: the band's own)
        wear = amount('wear amount (band)', rw_, w0_, w1_, "uniform in the band's range")
    # 5-6 spine style (poster only), frame
    spine = pick('spine style', D('spine'), list(SPINE_ODDS), why='poster family only (SPINE_ODDS)') if fam == 'poster' else 'auto'
    frame = choose('frame', D('frame'), pool.get('frames') or FRAME_DECK, why='78 % black, 22 % cream (FRAME_DECK) or pool.frames')
    # 7-8 labels (LABEL_ODDS, shuffled, at most labels_max), then the rental sticker
    lab = []
    for l_, dn_, why_, when_, p_ in LABEL_ODDS:
        if when_(P, fam, lab) and roll('label ' + l_, D(dn_), p_(P), why_, reads=_label_reads(when_, p_)): lab.append(l_)
    rental_on = profile == 'rental' and roll('rental sticker', D('rental'), .4, 'rolled for every profile, used on rental only; added after the shuffle, so it never displaces another label')
    if pool.get('labels') is not None: lab = [l for l in lab if l in pool['labels']] + [l for l in pool['labels'] if l not in lab and roll('label from pool ' + l, D('label.extra.' + l), .25, 'a label the user allowed but the AD did not draw')]
    D('labels.order').shuffle(lab); labels = tuple(lab[:int(pool.get('labels_max', 3))]); note('labels', 'shuffled, cut to labels_max', kept=labels, dropped=tuple(lab[len(labels):]))
    if rental_on and (pool.get('claims') or (pool.get('labels') is not None and 'rental' in pool['labels'])): labels = labels + ('rental',)      # 2026-11-29 (owner): the peeling RENTAL / DUE BACK sticker is a made-up mark: opt-in only (pool.claims = the Made-up marks control, or a pool that names the label)
    # 9 crowding: stickers follow the wear profile; glyphs / badges / spine marks never move with it (owner 2026-11-18)
    rb = D('busy'); rg_ = D('glyphs'); busy = pool.get('busy'); base_b = BUSY_BASE.get(profile, .45)
    g_ = rb.gauss(0, .22) if busy is None else 0.                                                          # ONE gauss shared by both crowding values below
    busy_s = float(np.clip(base_b + g_, 0, 1)) if busy is None else (float(rb.uniform(busy[0], busy[1])) if isinstance(busy, (list, tuple)) else float(busy))
    busy = float(np.clip(.5 + g_, 0, 1)) if pool.get('busy') is None else busy_s
    stick_pool = STICKER_POOL['mint'] if profile in ('mint', 'sealed', 'nearmint') else STICKER_POOL['rental'] if profile in ('rental', 'sunned', 'basement') else []
    gp_ = [g_ for g_ in GLYPH_POOL if g_ != 'laurel' or _true_award(P.meta)]      # no award, no laurel slot: it would be a wasted draw that thinned the other glyphs
    rs_ = D('stickers'); mult_ = FACE_BASE.get(fam, 1.) * float(pool.get('extras_mult', 1.))
    n_g = max(0, int(round(busy * 2.2 * mult_ + rg_.uniform(-.5, .5)))); n_s = max(0, int(round(busy_s * 1.0 * mult_ + rs_.uniform(-.4, .4)))); extras = (tuple(rg_.sample(gp_, min(n_g, len(gp_)))) if n_g else ()) + (tuple(rs_.sample(stick_pool, min(n_s, len(stick_pool)))) if n_s and stick_pool else ()); labels = labels + tuple(e_ for e_ in dict.fromkeys(extras) if e_ not in labels and (e_ not in CLAIM_LABELS or pool.get('claims') or e_ in (pool.get('labels') or ())))      # filtered AFTER the draw, so no other die moves
    note('crowding', 'busy = .5 + gauss(.22) (glyphs); stickers = BUSY_BASE[profile] + the same gauss; counts x the family face budget (FACE_BASE)', reads='profile, family', busy=round(busy, 2), stickers_busy=round(busy_s, 2), glyphs=n_g, stickers=n_s, extras=extras)
    # 10 frame / ground follow the art's brightness
    ra = D('frame_fix'); la = P.luma
    if not pool.get('frames'):
        if la < .30 and frame == 'cream' and roll('frame: dark art -> black', ra, .8, 'mean brightness < .30', reads='luma'): frame = 'black'
        elif la > .62 and frame == 'black' and roll('frame: light art -> cream', ra, .4, 'mean brightness > .62', reads='luma'): frame = 'cream'
    gnd = 'black' if (la < .30 and fam in ('ribbon', 'sleeve', 'rental') and roll('black ground', D('ground'), .8, 'dark art (< .30) on ribbon / sleeve / rental', reads='luma')) else None
    # 11-12 cut-out, title source
    cutout = split('cut-out', D('cutout'), [('face', .17), ('spine', .24), ('none', 1.)], "face 17 %, spine 7 %, none 76 %: ~24 % of covers (owner: 'be careful not to overdo their usage')")
    fam_pool = tuple(f_ for f_ in (pool.get('families') or ()) if f_ in BUILDERS)
    st = Style(logo_title=lt_, _spine_logo_treatment=spine_logo_treatment, allowed=fam_pool, pin=len(set(fam_pool)) == 1, frame=frame, spine=spine, wear=round(wear, 2), profile=profile, labels=labels, family=fam, cutout=cutout, ground=gnd, busy=round(busy, 2))
    # 13 lock: the user's fixed fields, applied last
    names = {name for name in Style.__dataclass_fields__ if not name.startswith('_')}; lk_ = {k: (tuple(v) if k == 'labels' else v) for k, v in lock.items() if k in names}
    if lk_: note('lock', "the user's fixed fields override the draws", fields=lk_)
    note('measured', 'what the AD measured about this artwork', **P.facts())
    return replace(st, **lk_)

def nice_title(stem):
    toks = []
    for t in re.split(r'[_-]', stem):
        if t.lower() in ('before', 'after') or t.isdigit(): break
        toks.append(t)
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', ' '.join(toks)).strip()
