"""Per-render state: the eight containers one render() fills and later steps read.

Rules (codebase pass step 3, Docs/CODEBASE-PASS.md):
- Mutate in place only (.clear() / .update() / [k] = / LINT[:] =). Never rebind a name: vhs_engine, the sidecar and
  the dev tools hold references to these exact objects (vhs_engine.NOTES is this NOTES).
- The resets stay where they are in vhs_engine.py (listed below). focus_reset also runs mid-render when a cover is
  redrawn as another family, so merging the resets into one call would change the art.
- Caches that live ACROSS renders (_LTB, _RAW, _LOGO_GM, _GLY, _STEAM in vhs_engine, wear_decals._CACHE / _C) and
  debug sinks (LAYOUT_DBG, SLAT_DBG, wear_decals.LAST) are NOT state and stay in their modules.
- Order of operations and who reads what: Docs/guides/PIPELINE.md.
"""

__all__ = ['ASSETS', 'NOTES', 'FOCUS', 'LINT', 'ART_FX', 'LAYOUT']

# per-render extras: 'logo' (RGBA PIL), 'hero' (RGB PIL, wide key art WITHOUT the title).
# reset + filled: start of render(). Also written by build_budget.
ASSETS = {}

# every place the engine could not do what was asked and did something else: [{what, asked, did, why}].
# The sidecar returns it as used.fallbacks. reset: start of render(). written: note().
NOTES = []

# what a crop / sticker must not cut or cover: YuNet faces + baked-title boxes ('art', 'faces', 'maps', 'title', ...).
# reset: focus_reset() (runs again on a redraw). written by the subject / cut-out helpers, build_atari, build_noirpanel, render().
FOCUS = {}

# findings of the last render: dicts(type covered|clip-window|margin, ...).
# reset: focus_reset(); final value: LINT[:] = lint_findings() at the end of render().
LINT = []

# the printed-art look every large picture goes through: {'kind', 'ramp', 'seed'}.
# reset + set: set_art_fx(). also written by treat_art, ink_treat, window_gmask.
ART_FX = {}

# filled by each family builder: visible art box, family, own_title, rects for the label pass (~58 writers, ~76 readers).
# reset: build_ink() before the family builder runs.
LAYOUT = {}

# what each render() stage saw and chose, in order: [(stage, {fact: value})]. Read by `lab.py why`; dev only, never in
# the sidecar result. reset: render() start. writer: trace() in engine/pipeline.py only. A trace call records values
# already computed and never draws a random number, so it cannot change a cover.
TRACE = []


def trace(stage, **facts):
    TRACE.append((stage, facts))

# the art director's decision log of the last art_direct(): one dict per choice (odds, the rules that changed them,
# the roll). reset: art_direct() start. writers: engine/decide.py only. Dev only (lab.py why), never in the sidecar result.
AD_LOG = []
