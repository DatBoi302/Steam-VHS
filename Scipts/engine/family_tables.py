"""Family tables derived from family_specs.FamilySpec (the legacy names kept for readers).
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import family_specs as FS

# ART_FX (the printed-art look, set by set_art_fx) lives in engine/state.py
FX_FAMS = FS.flag_set('fx_ok')

MATCH_ALWAYS = FS.flag_tuple('match_always')      # designed-ground spines (the owner's 2026-11-05 sweep): the spine always speaks the face's colourway

SPINE_STOCK = FS.flag_tuple('spine_stock')      # families whose spine is never re-inked from the face (was a literal inside spine_match; see family_specs.LEGACY_NOTES)

# ---------------------------------------------------------------- families (template = layout + spine + type + palette roles)
FRAME_BY_FAMILY = FS.values('frame')      # frame colour a family forces (was a literal inside eff_frame)
FADE_CAP = FS.values('fade_cap')      # sun-fade scale per family: a black sleeve goes brown fast (owner 2026-11-05), the dot grid mildly
ROUGH_FAMS = FS.flag_set('rough')      # families that may carry a crooked score stamp
FACE_BASE = FS.values('face_base')      # round 6: per-family multiplier on the number of face stickers at a given busy (free space / what looks good); 1 = the general default

SUBJECT_FAMS = FS.flag_tuple('subject')      # families designed around a cut-out character
FAMILY_TAGS = FS.values('tags')      # tag -> weight toward a family. score = sum(weight / (1 + .35 * rank)) over the store's tags in vote order; family wins at >= .55

SPINE_BASE = FS.values('spine_base')      # round 6: how many extra spine marks a family carries at a medium busy (.45); every other family 1.2. Tuned by eye per family, scaled by `busy`

HERO_OWN_FAMS = FS.flag_set('hero_own')      # own-title families whose picture goes through window_art / fit_window (the title-free hero replaces a capsule with a baked title)
OWN_TITLE_FAMS = FS.flag_set('own_title')      # families that always print their own typeset title (measured: Docs/guides/CONSTRAINTS-AUDIT.md)
SPINE_TYPESET_FAMS = FS.flag_set('spine_typeset')      # the face never prints the official logo, so neither does the spine
LOGO_PRINT_FAMS = FS.flag_set('logo_print')      # families that print the official logo on the face
def _safe_pool(style):
    return [f for f in TITLE_SAFE_FAMS if f in style.allowed] if style.allowed else list(TITLE_SAFE_FAMS)      # a restricted draw (a group) swaps only inside it; none left -> crop the title off instead
TITLE_SAFE_FAMS = FS.rank_list('title_safe')      # full-art families: the baked title IS the title

FAMILY_WEIGHTS = FS.values('weight')
# (v3 2026-11-13 square-rooted the old hand-tuned spread; Phase B 2026-11-25 the owner asked for equal odds instead: 'there really isn't rare families')
PLAYFUL_F = FS.values('playful')      # loud / cheerful families: wrong tone for a grim dark game (the owner: bright yellow bars on Elden Ring)
SERIOUS_F = FS.values('serious')

LOUD_OFF = FS.values('loud_off')      # on a grim game these cartoon looks switch off completely (the owner: Dark Souls III on a children's-colouring-book cover)

NOASSET = FS.values('noasset')      # weight factor of the logo-hungry families when no logo + hero were supplied (was x.2 for all three)
NEEDS_LOGO = FS.flag_set('needs_logo')      # families that only really shine with a real logo + key art
