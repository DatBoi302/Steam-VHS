"""One record per cover family (codebase pass step 2, 2026-11-22). THE source of every per-family fact.

Before this file the same facts lived in ~22 tables / literals scattered through vhs_engine.py and wear_decals.py (OWN_TITLE_FAMS, FX_FAMS, FADE_CAP, KIND_BIAS_FAMILY, eff_frame's dict, ...); adding or changing a family meant
editing up to 22 places and missing one. Now: edit the family's record below. The legacy names still exist (the engine and the dev scripts read them) but are DERIVED from SPECS by the helpers at the bottom.
Order matters in two places and is kept: SPECS follows the AD's weight order (random.choices over it), and `title_safe` is a rank.
Rules: a field's default (False / None) = "this family has no entry in that table". Never put a function here (builders are attached in step 4). `tests/golden_family_tables.json` locks the derived tables to the pre-refactor values."""
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class FamilySpec:
    fx_ok: object = False      # may take a stylised art look (set_art_fx)
    hero_own: object = False      # own-title family whose picture goes through window_art / fit_window
    logo_print: object = False      # prints the official logo on the face
    needs_logo: object = False      # only shines with a real logo + key art (AD weight x noasset without one)
    own_title: object = False      # draws its own title (the baked capsule title is erased / replaced)
    rough: object = False      # may carry a crooked score stamp
    spine_typeset: object = False      # the spine title is typeset by the family, not copied from the face
    match_always: object = False      # designed-ground spine: always takes the cover colourway
    subject: object = False      # designed around a cut-out character
    title_safe: object = None      # rank in the title-safe fallback list (None = not in it)
    fade_cap: object = None      # sun-fade scale
    tags: object = None      # store tag -> weight toward this family (choose_family_scored)
    loud_off: object = None      # weight factor that switches a loud family off on a grim game
    noasset: object = None      # weight factor when no logo + hero were supplied
    playful: object = None      # loud / cheerful family multiplier on tone
    serious: object = None      # serious family multiplier on tone
    spine_base: object = None      # baseline number of spine marks
    face_base: object = None      # multiplier on face sticker count
    weight: object = None      # AD base draw weight = FAMILY_WEIGHTS (owner 2026-11-25: equal odds, 0.5 for the weaker kids / rental / arcs; the AD's rules then read the game)
    spine_stock: object = False      # spine never re-inked from the face
    frame: object = None      # frame colour the family forces
    wear_bias: object = None      # damage-kind weight multipliers (wear_decals.kind_bias)


F = FamilySpec
SPECS = {
    'collector': F(fx_ok=True, logo_print=True, needs_logo=True, title_safe=2, noasset=0.35, serious=1.5, weight=1.0, frame='black', wear_bias={'residue': 1.6, 'ring': 1.2, 'strip': 1.3}),
    'rental': F(fx_ok=True, rough=True, weight=0.5, frame='black', wear_bias={'residue': 1.7, 'ring': 1.2, 'strip': 1.4}),
    'colorspine': F(fx_ok=True, spine_base=1.5, weight=1.0, spine_stock=True, frame='black'),
    'noir': F(logo_print=True, needs_logo=True, own_title=True, noasset=0.5, serious=1.6, weight=1.0, frame='black', wear_bias={'scratches': 1.4, 'edgewear': 1.2, 'residue': 0.7}),
    'sleeve': F(fx_ok=True, hero_own=True, own_title=True, match_always=True, spine_base=1.8, weight=1.0, frame='cream', wear_bias={'scratches': 1.3, 'edgewear': 1.2, 'residue': 0.7}),
    'paperprint': F(fx_ok=True, logo_print=True, needs_logo=True, noasset=0.5, weight=1.0, frame='cream', wear_bias={'creases': 1.4, 'edgewear': 1.2}),
    'overprint': F(fx_ok=True, title_safe=3, serious=1.3, weight=1.0, spine_stock=True, frame='black'),
    'tsrposter': F(hero_own=True, own_title=True, spine_typeset=True, match_always=True, playful=0.5, weight=1.0, frame='cream'),
    'memphis': F(hero_own=True, own_title=True, rough=True, match_always=True, loud_off=0.55, playful=0.3, weight=1.0, frame='cream', wear_bias={'tide': 0.4, 'ring': 0.5}),
    'brandblock': F(hero_own=True, own_title=True, match_always=True, loud_off=0.6, playful=0.3, spine_base=1.5, weight=1.0, frame='cream', wear_bias={'tide': 0.4, 'ring': 0.5}),
    'arcs': F(fx_ok=True, hero_own=True, own_title=True, match_always=True, spine_base=1.8, weight=0.5, frame='cream', wear_bias={'tide': 0.5, 'ring': 0.6}),
    'gigposter': F(fx_ok=True, hero_own=True, own_title=True, rough=True, spine_typeset=True, match_always=True, weight=1.0, frame='cream', wear_bias={'creases': 1.4, 'edgewear': 1.2}),
    'paperback': F(fx_ok=True, hero_own=True, own_title=True, spine_typeset=True, spine_base=1.5, weight=1.0, frame='cream', wear_bias={'creases': 1.4, 'edgewear': 1.2}),
    'typecard': F(fx_ok=True, hero_own=True, own_title=True, spine_typeset=True, match_always=True, spine_base=1.6, weight=1.0, frame='cream'),
    'poster': F(fx_ok=True, title_safe=4, serious=1.15, weight=1.0),
    'wrap': F(fx_ok=True, title_safe=0, serious=1.2, weight=1.0, spine_stock=True, frame='black', wear_bias={'scratches': 1.3, 'edgewear': 1.2}),
    'ribbon': F(fx_ok=True, hero_own=True, own_title=True, match_always=True, weight=1.0, frame='cream', wear_bias={'edgewear': 1.2}),
    'bars': F(hero_own=True, own_title=True, match_always=True, playful=0.35, face_base=0.7, weight=1.0, frame='black', wear_bias={'edgewear': 1.2}),
    'grid80': F(fx_ok=True, hero_own=True, own_title=True, match_always=True, playful=0.5, weight=1.0, frame='cream'),
    'sunset': F(fx_ok=True, hero_own=True, own_title=True, match_always=True, playful=0.45, weight=1.0, frame='black', wear_bias={'edgewear': 1.2, 'tide': 0.8}),
    'budget': F(own_title=True, rough=True, weight=1.0, frame='black'),
    'retro': F(own_title=True, spine_typeset=True, match_always=True, tags={'synthwave': 1, 'vaporwave': 1, 'cyberpunk': 0.8, 'retro': 0.5, 'arcade': 0.6, 'outrun': 1, 'neon': 0.6, 'rhythm': 0.35}, playful=0.5, weight=1.0, frame='black', wear_bias={'edgewear': 1.2, 'creases': 1.1}),
    'euro': F(own_title=True, spine_typeset=True, tags={'minimalist': 1, 'abstract': 0.8, 'relaxing': 0.6, 'walking simulator': 0.6, 'puzzle': 0.45, 'architecture': 0.6}, weight=1.0, frame='cream', wear_bias={'creases': 1.4, 'fray': 0.8, 'edgewear': 1.2}),
    'kids': F(own_title=True, rough=True, match_always=True, tags={'family friendly': 1, 'kids': 1, 'cartoon': 0.7, 'cute': 0.5, 'colorful': 0.3, 'casual': 0.25, 'cozy': 0.3}, loud_off=0.45, playful=0.2, weight=0.5, frame='cream', wear_bias={'creases': 0.8, 'tide': 0.35, 'ring': 0.4, 'scratches': 0.7}),
    'horror': F(own_title=True, rough=True, spine_typeset=True, tags={'horror': 1, 'survival horror': 1, 'psychological horror': 1, 'zombies': 0.8, 'gore': 0.35, 'lovecraftian': 0.8, 'cosmic horror': 0.8}, serious=1.5, weight=1.0, frame='black', wear_bias={'tide': 1.8, 'scratches': 1.4, 'ring': 1.3, 'edgewear': 1.2}),
    'grindhouse': F(own_title=True, rough=True, spine_typeset=True, tags={'gore': 0.6, 'violent': 0.55, 'blood': 0.5, 'beat em up': 0.7, 'hack and slash': 0.45, 'bullet hell': 0.3, 'grindhouse': 1, 'exploitation': 1, 'b-movie': 1}, serious=1.2, weight=1.0, spine_stock=True, frame='cream', wear_bias={'creases': 1.6, 'scratches': 1.5, 'residue': 1.3, 'tide': 0.5, 'ring': 0.5}),
    'obi': F(own_title=True, spine_typeset=True, tags={'anime': 1, 'jrpg': 0.9, 'visual novel': 1, 'otome': 1, 'manga': 1, 'japanese': 0.6, 'dating sim': 0.7}, playful=0.75, weight=1.0, frame='cream'),
    'layered': F(fx_ok=True, title_safe=1, serious=1.3, weight=1.0),
    'cutposter': F(fx_ok=True, rough=True, subject=True, weight=1.0),
    'atari': F(fx_ok=True, own_title=True, rough=True, subject=True, spine_base=2.2, face_base=1.3, weight=1.0, spine_stock=True),
    'frostlabel': F(fx_ok=True, weight=1.0, spine_stock=True),
    'noirpanel': F(own_title=True, spine_typeset=True, subject=True, fade_cap=0.28, weight=1.0, spine_stock=True),
    'dotmatrix': F(own_title=True, spine_typeset=True, fade_cap=0.6, weight=1.0, spine_stock=True),
    'pixelart': F(own_title=True, fade_cap=0.6, spine_base=1.0, weight=1.0, spine_stock=True),
}

# the comments that sat beside / inside each legacy table (the WHY travels with the data)
LEGACY_NOTES = {
 "FX_FAMS": [],
 "HERO_OWN_FAMS": [
  "own-title families whose picture goes through window_art / fit_window (the title-free hero replaces a capsule with a baked title)"
 ],
 "LOGO_PRINT_FAMS": [
  "families that print the official logo on the face"
 ],
 "NEEDS_LOGO": [
  "families that only really shine with a real logo + key art"
 ],
 "OWN_TITLE_FAMS": [
  "families that always print their own typeset title (measured: Docs/guides/CONSTRAINTS-AUDIT.md)"
 ],
 "ROUGH_FAMS": [
  "families that may carry a crooked score stamp"
 ],
 "SPINE_TYPESET_FAMS": [
  "the face never prints the official logo, so neither does the spine"
 ],
 "MATCH_ALWAYS": [
  "designed-ground spines (the owner's 2026-11-05 sweep): the spine always speaks the face's colourway"
 ],
 "SUBJECT_FAMS": [
  "families designed around a cut-out character"
 ],
 "TITLE_SAFE_FAMS": [
  "full-art families: the baked title IS the title"
 ],
 "FADE_CAP": [
  "sun-fade scale per family: a black sleeve goes brown fast (owner 2026-11-05), the dot grid mildly"
 ],
 "FAMILY_TAGS": [
  "tag -> weight toward a family. score = sum(weight / (1 + .35 * rank)) over the store's tags in vote order; family wins at >= .55"
 ],
 "LOUD_OFF": [
  "on a grim game these cartoon looks switch off completely (the owner: Dark Souls III on a children's-colouring-book cover)"
 ],
 "NOASSET": [
  "weight factor of the logo-hungry families when no logo + hero were supplied (was x.2 for all three)"
 ],
 "PLAYFUL_F": [
  "loud / cheerful families: wrong tone for a grim dark game (the owner: bright yellow bars on Elden Ring)"
 ],
 "SERIOUS_F": [],
 "SPINE_BASE": [
  "round 6: how many extra spine marks a family carries at a medium busy (.45); every other family 1.2. Tuned by eye per family, scaled by `busy`"
 ],
 "FACE_BASE": [
  "round 6: per-family multiplier on the number of face stickers at a given busy (free space / what looks good); 1 = the general default"
 ],
 "FAMILY_WEIGHTS": [
  "owner 2026-11-05: 'sold on both' - drawn at the same weight as atari / frostlabel (noirpanel falls back to layered when the capsule has no clean character)      # 2026-11-03: the owner asked for more of the game's own artwork: low-picture families (ribbon .49, budget, bars, grid80) down, full-art ones (layered, wrap, overprint) up; session 4: the owner's focus = full-artwork covers (wrap, layered, overprint, collector, full-bleed ribbon/grid80/sunset); small inlaid pictures down"
 ],
 "KIND_BIAS_FAMILY": [],
 "SPINE_STOCK": [
  "spine_match(): families whose spine is NEVER re-inked from the face (mode stays contrast / stock); the literal tuple used to sit inline in spine_match"
 ],
 "FRAME_BY_FAMILY": [
  "eff_frame(): the frame colour a family prints on regardless of the AD frame draw; the literal dict used to sit inline in eff_frame"
 ]
}


def names(): return list(SPECS)
def flag_set(field): return {n for n, s in SPECS.items() if getattr(s, field)}
def flag_tuple(field): return tuple(n for n, s in SPECS.items() if getattr(s, field))
def rank_list(field): return [n for n, s in sorted(((n, s) for n, s in SPECS.items() if getattr(s, field) is not None), key=lambda t: getattr(t[1], field))]
# a few legacy dicts are ITERATED, so their original insertion order is kept (tie-breaks): field -> the names in the order the old table had
DICT_ORDER = {"tags": ["horror", "obi", "retro", "kids", "grindhouse", "euro"], "loud_off": ["kids", "memphis", "brandblock"], "playful": ["kids", "memphis", "brandblock", "bars", "grid80", "sunset", "retro", "tsrposter", "obi"], "serious": ["collector", "noir", "layered", "overprint", "wrap", "horror", "grindhouse", "poster"], "spine_base": ["atari", "pixelart", "typecard", "paperback", "brandblock", "colorspine", "arcs", "sleeve"], "face_base": ["atari", "bars"], "wear_bias": ["grindhouse", "horror", "noir", "wrap", "sleeve", "collector", "rental", "kids", "memphis", "brandblock", "arcs", "euro", "paperprint", "paperback", "gigposter", "sunset", "retro", "ribbon", "bars"], "frame": ["memphis", "brandblock", "arcs", "gigposter", "paperback", "typecard", "tsrposter", "overprint", "paperprint", "noir", "sleeve", "rental", "colorspine", "collector", "wrap", "ribbon", "bars", "grid80", "sunset", "euro", "grindhouse", "kids", "obi", "budget", "retro", "horror"]}

def values(field):
    d = {n: getattr(s, field) for n, s in SPECS.items() if getattr(s, field) is not None}
    o = DICT_ORDER.get(field)
    return {n: d[n] for n in o} if o else d
