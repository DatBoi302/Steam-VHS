"""What the art director measures about a capsule: ArtworkProfile (every factor, each computed once, on first use), plus the
factors families read too: how grim the game is (grim_level), the family tone multipliers (tone_mult), store-tag scores (tag_scores).
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
from functools import cached_property
import numpy as np
from engine.family_tables import PLAYFUL_F, SERIOUS_F, LOUD_OFF, FAMILY_TAGS

GRIM_TAGS = {'souls-like', 'soulslike', 'dark fantasy', 'horror', 'survival horror', 'psychological horror', 'gore', 'post-apocalyptic', 'war', 'military', 'zombies', 'dark', 'grimdark', 'blood', 'cyberpunk', 'noir'}
def grim_level(art, meta):
    """0..1: how grim the game is (dark + muted art and/or grim tags)"""
    g = np.asarray(art.convert('RGB').resize((60, 90)), np.float32) / 255; la = float(g.mean()); sat = float((g.max(2) - g.min(2)).mean())
    tags = {t.lower() for t in tuple(meta.all_tags) + tuple(meta.tags)}; gr = float(np.clip((.34 - la) / .18, 0, 1)) * .55 + (.45 if tags & GRIM_TAGS else 0.) + (.15 if sat < .16 else 0.); return min(gr, 1.)
def tone_mult(art, meta, gr=None):
    """{family: draw-weight factor}: grim = dark + muted art and/or grim tags -> serious families up, playful ones down (0 = no effect)"""
    gr = grim_level(art, meta) if gr is None else gr
    if gr < .45: return {}
    gr = min(1., gr * 1.35); out = {**{f: 1 - gr * (1 - k * .6) for f, k in PLAYFUL_F.items()}, **{f: 1 + gr * (k - 1) for f, k in SERIOUS_F.items()}}
    for f, th in LOUD_OFF.items():
        if gr >= th: out[f] = 0.
    return out

def tag_scores(meta):
    """{family: score}: how strongly the game's store tags point at each tag-driven family (earlier tags count more)"""
    tags = [t.lower() for t in (tuple(meta.all_tags) or tuple(meta.tags))][:10]
    return {f: sum(tb.get(t, 0) / (1 + .35 * i) for i, t in enumerate(tags)) for f, tb in FAMILY_TAGS.items()}


class ArtworkProfile:
    """Everything the art director measures about one capsule (+ its Steam data and supplied assets). Each factor is
    computed once, the first time a decision asks for it, so a slow one (the logo search, the title paint-out test)
    costs nothing when no rule needs it. A new factor = one property here; rules cite it by name (codebase pass step 5)."""

    def __init__(self, capsule, meta, assets=None, hero_on=False):
        from engine.focus import drop_baked_rating
        self.capsule, self.meta, self.assets = capsule, drop_baked_rating(capsule, meta), assets or {}
        self.art = capsule.convert('RGB')
        self.have_logo = self.assets.get('logo') is not None                     # v3: the logo alone (the hero is an override, not a condition)
        self.hero_on = bool(hero_on) and self.assets.get('hero') is not None     # the user chose art_source 'hero' (the render drops a hero otherwise)
        self.logo_on = self.have_logo                                            # the logo will be printed (art_direct sets it once 'logo as title' is rolled)
        self.free_draw = True                                                    # the family is drawn from the whole library (art_direct: False when pool.families narrows it)

    @cached_property
    def plan(self):
        """where the picture window would sit for the default Style (band, slot, edge quietness et / eb)"""
        from engine.fit import plan_fit
        from engine.style import Style
        return plan_fit(self.art, Style())

    @cached_property
    def tags(self): return tag_scores(self.meta)

    @cached_property
    def grim(self): return grim_level(self.art, self.meta)

    @cached_property
    def tone(self): return tone_mult(self.art, self.meta, self.grim)

    @cached_property
    def short_art(self):
        """a letterboxed / wide capsule (Prototype: 600x280): the tall poster would leave a black block under it"""
        return self.plan['band'] == 'tape' and self.plan['slot'][1] < 560

    @cached_property
    def luma(self): return float(np.asarray(self.art.convert('L').resize((60, 90)), np.float32).mean()) / 255

    @cached_property
    def age(self):
        """the age rating as a number (0 = none / unreadable)"""
        import re
        try: return int(re.search(r'\d+', self.meta.rating).group(0)) if self.meta.rating else 0
        except Exception: return 0

    @cached_property
    def logo(self):
        """a white wordmark found in the capsule's top or bottom third (find_logo), or None"""
        from engine.parts import find_logo
        return find_logo(self.art)

    # ---- the baked title, seen the way the render sees it (pipeline.render: unletterbox -> title_boxes_art -> paint-out) ----
    @cached_property
    def title_frame(self):
        """(art, baked-title boxes) in the render's frame: the unletterboxed capsule and its title boxes
        (title_boxes_art also matches the logo's glyph mask on THIS art object, which the paint-out test reads, so the verdict is the render's)"""
        from engine.fit import unletterbox
        from engine.focus import title_boxes_art
        art = unletterbox(self.capsule.convert('RGB')); return art, list(title_boxes_art(self.capsule, art, self.assets) or [])

    @cached_property
    def title_baked(self):
        """the capsule carries a baked title (the job's scan or the in-engine text detector found one)"""
        return bool(self.title_frame[1])

    @cached_property
    def title_erasable(self):
        """the render can paint the baked title out (MI-GAN through vhs_models, gated); True when there is no baked title
        (the fill is cached on disk, so the render's own paint-out of the same picture costs nothing)"""
        if not self.title_baked: return True
        import engine.title_erase as TE
        from engine.parts import title_only_art
        art, bx = self.title_frame
        return bool(TE.INPAINT_ON) and not title_only_art(art, bx) and TE.inpaint_baked(art, bx) is not None

    @cached_property
    def logo_card(self):
        """the capsule is a logo card (the subject families redraw it rather than paint the title out)"""
        from engine.subject import _logo_card
        return self._on_focus(lambda art: bool(_logo_card(art)), False)

    @cached_property
    def subject(self):
        """a clean character can be cut out of the capsule (the cut-out families' own gate, as preflight() measures it)"""
        from engine.subject import _find_subject, _subject_gate
        def _t(art): _find_subject(art); return _subject_gate(art) is not None
        return self._on_focus(_t, True)

    def _on_focus(self, test, default):
        """run a render-side test that reads the per-render FOCUS, on this capsule's art; FOCUS is cleared after (render() rebuilds it)"""
        from engine.focus import focus_reset
        from engine.state import FOCUS
        art, bx = self.title_frame
        try: focus_reset(self.capsule.convert('RGB'), art, self.assets, bx); return test(art)
        except Exception: return default
        finally: FOCUS.clear()

    @cached_property
    def title_free_hero(self):
        """the user chose the hero picture and it is title-free (hero-window families then show it instead of the capsule)"""
        if not self.hero_on: return False
        from engine.parts import hero_ok, hero_window
        try: return bool(hero_ok(hero_window(self.assets['hero'], 400, 600)))
        except Exception: return False

    def facts(self):
        """the factors measured so far, for the AD log (`lab.py why`)"""
        return {k: v for k, v in self.__dict__.items() if k not in ('capsule', 'meta', 'assets', 'art', 'title_frame')}
