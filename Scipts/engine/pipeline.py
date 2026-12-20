"""render(): the order of operations of one cover (see Docs/guides/PIPELINE.md).
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import wear_decals as WD
import random, re
from dataclasses import replace
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
from engine.state import ASSETS, NOTES, FOCUS, LINT, LAYOUT, ART_FX, TRACE, trace
from engine.base import W, H, yy, xx, RENTAL_STICKER
from engine.family_tables import FADE_CAP, SUBJECT_FAMS, HERO_OWN_FAMS, OWN_TITLE_FAMS, LOGO_PRINT_FAMS, _safe_pool
from engine.ad_factors import grim_level
from engine.draw import Noise, blur, palette
from engine.cutout import apply_cutout
from engine.fit import unletterbox, unletterbox_box, surround_crop, plan_fit
from engine.focus import drop_baked_rating, title_boxes_art, note, focus_reset, _area, _ov, subject_cov, obstacle_pen, lint_findings
from engine.art_look import FLAT_SHARE_T, ENGRAVE_FLAT_W, flat_share, set_art_fx
from engine.spine import spine_logo_fix, apply_spine_logo_treatment, spine_match
from engine.parts import eff_frame, title_only_art, hero_window, hero_ok, EXPOSED_TEX
from engine.title_erase import INPAINT_ON, inpaint_baked, crop_clear_title, trim_logo
from engine.subject import _logo_card, _subject_gate, DEPTH_ON, _find_subject
import engine.decide as DC

SPINE_EDGE_EASE = .45; STAIN_REACH = 70.; STAIN_LINE_LOSS = .06; STAIN_LINE_DARK = .22      # LT55 base water stain (basement): how far in from the edge it may reach (px, exp falloff), how much pale paper its tide line shows, how dark the line is (was: whole sheet, .22 and .40)
from engine.style import Meta, Style, PROFILES, FORCE_DAMAGE
from engine.labels import rental_sticker
from engine.families import build_ink
from engine.ad import choose_family
from engine.film import apply_film, FADE_LIFT, FADE_WARM, FADE_BASE, FADE_SLOPE, FADE_KEEP, FADE_COOL_KEEP, composite_over_film
from engine.wear import crease, fold_plan, noise1d, EDGE_STIP_S, EDGE_STIP_K, tear_masks, SPECK_S, SPECK_W, corner_wear

# The stages of render(), in order: name -> (what it does, reads, writes). Each name has exactly one trace() call in
# render() (it records what that stage saw and chose; `lab.py why` prints it). Docs/guides/PIPELINE.md section A is
# generated from this table plus the line of each trace() call (python Scipts/dev/engine_map.py). A new stage = one row
# here + one trace() call; tests/test_trace.py checks the two agree.
STAGES = {
    'ingest': ('copy `assets` into `ASSETS`, trim the logo, drop the hero unless `art_source=hero`, drop the logo for a plain-text title; `unletterbox` the capsule, find the baked title boxes, seed `Noise` and `rng`', 'assets, style.art_source, style.logo_title', '`ASSETS`, `NOTES`'),
    'depth': ('depth print effect: the supplied depth picture, else the optional depth model (fallback: none, noted)', 'style.depth_fx, `DEPTH_ON`', 'art'),
    'focus': ('`focus_reset` refills `FOCUS` (title boxes, faces, subject maps); a supplied depth picture gives the foreground masks', 'art, title boxes', '`FOCUS`'),
    'plan': ('`palette`, `plan_fit` (where the picture window sits), `choose_family` resolves `family=auto`; white-ground key art may be zoomed to its subject (`surround_crop`)', 'art, style', 'style.family, plan'),
    'title_erase': ('a family that prints its own title paints the baked one out (optional fill model, gated), else swaps to a title-safe family, else (pinned) crops the title off', '`FOCUS[title]`, `INPAINT_ON`', 'art, `FOCUS[inpainted]`, style.family'),
    'subject': ('`_find_subject`: saliency / optional cut-out model', 'art', '`FOCUS[fg*]`'),
    'art_look': ('`set_art_fx`: draw the printed-art look (stencil / engrave / riso / comic / pop / gradmap / none); gigposter draws its own', 'style.art_fx, art', '`ART_FX`'),
    'build': ('`build_ink` runs ONE of the family builders (title, spine, stickers, labels inside) and returns the ink sheet `T`; a redrawn family (`_subject_redraw`) becomes `style.family`', 'everything above', '`LAYOUT`, T, style.family'),
    'spine_match': ('re-ink the spine in the face colourway (match / contrast, drawn when unset), then a soft print-density grain', 'T, style.spine_match', 'T'),
    'sun_fade': ('sun profiles: cyan / magenta inks fade first, one smooth field over spine + face, detail keeps its contrast', "`pf['fade']`, `FADE_*`", 'T'),
    'base_wear': ('paper colour, creases and folds, water stain, height map + light, then edge fade, cracks, scuffs, rub, rim, seam, spine cap, corner loss into the ink-loss mask `Lm`', 'profile `pf`, wear', 'paper, shade, `Lm`, board, outside'),
    'exposed_paper': ('one exposed-paper texture for every lost-ink layer: leftover-ink streaks in `Lm`, `ink_shift` blotches in `T`', "seed, `pf['edge']`", '`Lm`, T'),
    'composite': ('subtractive print `paper * grime * (Lm + (1-Lm) * T) * shade + spec`, exposed fibre + dirt, water tint, light sweep, dust, grain, factory bevel for pristine', 'all of the above', 'out'),
    'tear_corners': ('torn hole (card + fibre lip), corner tips (board + lit rim), outside-corner cut', "style.tear, `pf['tear']`, `pf['corner']`", 'out'),
    'decals': ('`WD.apply`: the shared damage pool (kinds by profile x wear, `kind_bias` per family), placed off titles and faces; sleeved profiles have `dmg = 0`', "pf, wear, family, style.wear_kinds, `FORCE_DAMAGE`", 'out, `WD.LAST`'),
    'logo_fix': ('`spine_logo_fix`; cut-out figures over the face / spine', '`LAYOUT`, style.cutout', 'out'),
    'film': ('plastic wrap sheen (sleeved profiles)', "`pf['film']`", 'out'),
    'sticker': ('rental sticker (not on a small picture window); the tape-label sticker rides on top of the wrap', 'style.labels, `LAYOUT[box]`', 'out'),
    'lint': ('`lint_findings()`: checks read back off the finished layout (e.g. a missing title)', '`LAYOUT`', '`LINT`'),
}

def preflight(capsule, meta=None, assets=None):
    """v3: what this capsule + data can do, WITHOUT rendering (title detection + the subject cut-out only, a few hundred ms): the sidecar turns it into per-control / per-family availability so a UI never has to guess"""
    meta = meta or Meta(); cap = capsule.convert('RGB'); art = unletterbox(cap); focus_reset(cap, art, assets or {}); tb = list(FOCUS.get('title') or []); _find_subject(art); plan = plan_fit(art, Style())
    return dict(baked_title=bool(tb), subject=_subject_gate(art) is not None, grim=round(float(grim_level(art, meta)), 2), short_art=bool(plan['band'] == 'tape' and plan['slot'][1] < 560))

def render(capsule, meta=None, seed=1, style=None, assets=None):
    ASSETS.clear(); ASSETS.update({k: v for k, v in (assets or {}).items() if v is not None}); NOTES.clear(); TRACE.clear(); DC.at_render()
    if ASSETS.get('logo') is not None: ASSETS['logo'] = trim_logo(ASSETS['logo'].convert('RGBA'))
    meta = drop_baked_rating(capsule, meta or Meta()); style = style or Style()
    if style.art_source != 'hero': ASSETS.pop('hero', None)                  # v3: the cover is made from the capsule. The hero is an override the user chooses (art_source = 'hero'), never a hidden condition: a supplied-but-unchosen hero changes nothing, so the same seed + style gives the same cover whether or not one was downloaded
    elif ASSETS.get('hero') is None: note('artwork source', 'hero', 'capsule', 'no hero picture was supplied')
    if style.logo_title is False and ASSETS.get('logo') is not None: ASSETS.pop('logo')        # 'Plain text' title: no family prints the logo (v2: 8 families ignored the switch)
    ASSETS['_lt'] = ASSETS.get('logo') is not None; ASSETS['_title'] = (meta.title or '').upper(); ASSETS['_spine_logo_treatment'] = style._spine_logo_treatment; LG.TITLE_WORDS = len(re.findall(r"[A-Za-z0-9']+", re.split(r'[:–—\-]|\s™', meta.title or '')[0]))        # (round 12: how many words the game's own name has before any subtitle: LG.headline may only drop a subtitle when the name is ONE word)  v3: a supplied logo is the title wherever the family can print it (v2 tossed a hidden 80 % coin here; the art director now makes that draw openly, in style.logo_title)
    n = Noise(seed); rng = np.random.default_rng(seed); wr = style.wear
    art = unletterbox(capsule.convert('RGB')); tbx = title_boxes_art(capsule, art, assets)
    trace('ingest', given=sorted(k_ for k_ in ASSETS if not k_.startswith('_')), logo=ASSETS['_lt'], hero='hero' in ASSETS, title_boxes=len(tbx or []))
    if style.depth_fx and ASSETS.get('depth') is not None:        import depth_fx as DFX; dp = ASSETS['depth'].convert('L'); y0_ = (unletterbox_box(capsule.convert('RGB')) or (0, 0))[0]; art = DFX.apply(art, dp.crop((0, y0_, dp.width, y0_ + art.height)), style.depth_fx, seed, keep=tbx)
    elif style.depth_fx and DEPTH_ON:                                                                          # v3: no depth picture supplied: the shipped depth model makes one (when its file is present), so the depth print effects work for every game
        try:
            import depth_fx as DFX, vhs_models as VM; dm_ = VM.depth_map(np.asarray(art.convert('RGB')))
            if dm_ is not None: art = DFX.apply(art, dm_, style.depth_fx, seed, keep=tbx)
            else: note('depth effect', style.depth_fx, 'none', 'the depth model is not installed')
        except Exception: pass
    trace('depth', depth_fx=style.depth_fx, supplied=ASSETS.get('depth') is not None)
    focus_reset(capsule, art, assets, tbx)
    def _depth_fg():
        if ASSETS.get('depth') is not None:                                                                 # depth known: crops centre on the subject, not on the busiest texture
            import depth_fx as DFX; dp = ASSETS['depth'].convert('L'); y0_ = (unletterbox_box(capsule.convert('RGB')) or (0, 0))[0]; fg_ = DFX.fg_alpha(cv2.resize(np.asarray(dp.crop((0, y0_, dp.width, y0_ + art.height)), np.float32) / 255., (art.width, art.height), interpolation=cv2.INTER_CUBIC))
            if fg_ is not None: FOCUS['fg'] = fg_[0]; FOCUS['fg_main'] = fg_[1]; FOCUS['fg_comp'] = fg_[2]
    _depth_fg()
    trace('focus', title=len(FOCUS.get('title') or []), fg=FOCUS.get('fg') is not None)
    style_auto = style.family == 'auto'; pal = palette(art); plan = plan_fit(art, style); style = replace(style, family=choose_family(art, style, plan, meta)); pf = PROFILES[style.profile]
    sc_ = surround_crop(art, FOCUS.get('title') or []) if ASSETS.get('depth') is None else None                       # white-background key art with a small subject: zoom to the subject (what remains of a baked title is inpainted below)
    if sc_ is not None:
        own_ = style.family in OWN_TITLE_FAMS or (style.family in LOGO_PRINT_FAMS and ASSETS.get('logo') is not None); inside_ = all(_ov(b_, sc_) >= .9 * _area(b_) for b_ in FOCUS.get('title') or [])
        if own_ or inside_:
            nb_ = [(max(b_[0] - sc_[0], 0.), max(b_[1] - sc_[1], 0.), min(b_[2] - sc_[0], sc_[2] - sc_[0]), min(b_[3] - sc_[1], sc_[3] - sc_[1])) for b_ in FOCUS.get('title') or []]; nb_ = [b_ for b_ in nb_ if b_[2] - b_[0] > 4 and b_[3] - b_[1] > 4]
            art0_, ttl0_ = art, list(FOCUS.get('title') or []); art = art.crop(tuple(int(round(v_)) for v_ in sc_)); focus_reset(capsule, art, assets, nb_); pal = palette(art); plan = plan_fit(art, style)
            if style.family == 'poster' and plan['band'] == 'tape' and plan['slot'][1] < 600:                      # the zoomed subject is too wide for the poster's tall slot (it would leave a big black block under it): keep the whole capsule
                art = art0_; focus_reset(capsule, art, assets, ttl0_); pal = palette(art); plan = plan_fit(art, style)
    trace('plan', auto=style_auto, family=style.family, pinned=bool(style.pin), band=plan['band'], slot=plan['slot'], surround=sc_, art=art.size)
    def _title_free_hero():
        h_ = ASSETS.get('hero')
        try: return h_ is not None and hero_ok(hero_window(h_, 400, 600))
        except Exception: return False
    if FOCUS.get('title') and INPAINT_ON and not (style.family in SUBJECT_FAMS and _logo_card(art)) and (style.family in OWN_TITLE_FAMS or (style.family in LOGO_PRINT_FAMS and ASSETS.get('logo') is not None and not _title_free_hero())):       # (a family that prints the REAL logo on the capsule, with no title-free hero to use instead, doubles the title just the same)      # a family that prints its OWN title must not sit on a capsule that still shows its baked one (19% of covers): paint it out (MI-GAN, gated) or, if that fails, use a family whose title IS the artwork's
        art2 = None if title_only_art(art, FOCUS['title']) else inpaint_baked(art, FOCUS['title'])                   # a capsule that IS just its title (Undertale: white logo on black) would be painted into an empty black window
        if art2 is not None: art = art2; focus_reset(capsule, art, assets, []); FOCUS['inpainted'] = True; _depth_fg(); pal = palette(art); plan = plan_fit(art, style)
        elif not style.pin and _safe_pool(style) and not (style.family in HERO_OWN_FAMS and _title_free_hero()): style = replace(style, family=DC.choose('cover type (title)', random.Random(seed * 211 + 3), _safe_pool(style), "the baked title can't be painted out: a family whose title IS the artwork's", reads='title_baked, title_erasable')); plan = plan_fit(art, style)
        elif (style.pin or style.allowed) and not (style.family in HERO_OWN_FAMS and _title_free_hero()):                                  # the user pinned this family, so it cannot be swapped: crop the baked title off instead
            art3 = crop_clear_title(art, FOCUS['title']) or inpaint_baked(art, FOCUS['title'], .5)                     # last resort for a pinned family: a bigger fill (a title across the middle of the picture) rather than a doubled title
            if art3 is not None: art = art3; focus_reset(capsule, art, assets, []); FOCUS['inpainted'] = True; _depth_fg(); pal = palette(art); plan = plan_fit(art, style)      # (a family whose picture window can take the title-free hero keeps its look: window_art / fit_window swap the hero in)
    trace('title_erase', inpainted=bool(FOCUS.get('inpainted')), family=style.family, left=len(FOCUS.get('title') or []))
    _find_subject(art)
    trace('subject', fg=FOCUS.get('fg') is not None, raw=FOCUS.get('fg_raw') is not None)
    if style.family == 'gigposter' and style.art_fx is None: style = replace(style, art_fx=DC.pick('art look', random.Random(seed * 131 + 23), list(zip(['stencil', 'engrave', 'riso', 'comic', 'pop', 'gradmap'], [3, 2 * (ENGRAVE_FLAT_W if flat_share(art) > FLAT_SHARE_T else 1.), 2, 1, 1, 1])), why='a gig poster always prints its picture in its own inks'))        # the poster's inks ARE the picture's inks
    set_art_fx(style, seed, art, soft_only=bool(FOCUS.get('inpainted')))
    trace('art_look', kind=ART_FX.get('kind'), asked=style.art_fx)
    T = np.asarray(build_ink(art, meta, style, pal, plan, n, seed), np.float32) / 255
    if LAYOUT.get('family') and LAYOUT['family'] != style.family: style = replace(style, family=LAYOUT['family'])            # a redrawn family (see _subject_redraw): the spine match, fade and frame rules follow the family that was printed
    trace('build', printed=style.family, box=LAYOUT.get('box'), own_title=LAYOUT.get('own_title'))
    T = spine_match(T, style, seed, art)
    trace('spine_match', asked=style.spine_match)
    T = T * (.95 + .05 * n.hf(5, .6)[..., None])
    if pf['fade'] > 0:                                                                                  # sun: cyan/magenta ink fades first -> warm, pale; spine side worst
        sw = (FADE_BASE + FADE_SLOPE * (1 - xx / W) ** 1.5) * (.8 + .4 * n.lf(80, 90)); f = np.clip(pf['fade'] * min(wr, 2.2) * .55 * sw * FADE_CAP.get(style.family, 1.), 0, .85)[..., None]      # ONE smooth field across spine and face (a hard +.30 step at the seam, and a 62 % cut over the picture only, browned the flat grounds and the spine while the picture kept its colour: the owner's 2026-11-06 spine / face mismatch)
        g_ = T.mean(2); det_ = np.abs(g_ - cv2.GaussianBlur(g_, (0, 0), 7)); keep_ = cv2.GaussianBlur(cv2.dilate((det_ > .13).astype(np.float32), np.ones((5, 5), np.uint8)), (0, 0), 3.)       # sun fades the big flat grounds first; lettering and fine detail keep most of their contrast (the owner: 'make the sun-faded items more legible, across the board')
        fl = f * (1 - FADE_KEEP * keep_[..., None])                                                     # the lift (ink -> paper) is shielded by detail; the colour DRIFT below is not, so picture, grounds and spine all drift the same way
        cool_ = np.clip((T[..., 2:3] - T[..., 0:1]) / .30, 0, 1) * FADE_COOL_KEEP                      # blue / teal / violet inks: the uniform warm cast (B x .66) turned them olive green (Hades 63 layered); a cool ink keeps its hue and just pales, like a real faded dye (owner 2026-11-19: recurring odd-coloured titles under sun fade)
        T = T + (1 - T) * fl * FADE_LIFT; T = T * (1 + f * FADE_WARM * (1 - cool_)); gy_ = T.mean(2, keepdims=True); T = gy_ + (T - gy_) * (1 - .35 * f); T = np.clip(T, 0, 1)
    trace('sun_fade', fade=pf['fade'])
    paper = np.array([246, 242, 230], np.float32)[None, None, :] * (.95 + .08 * n.hf(2, .7)[..., None] + .03 * n.lf(8, 3)[..., None])
    paper = paper * (1 - np.array([0, .04, .14], np.float32) * pf['paper'])
    de = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]); cream = eff_frame(style) == 'cream'
    cr = [crease(n, (119, 0), (119, H), 2.4, 10, False, 1.6, True, True)] + [crease(n, p0, p1, amp, 20 + 10 * i, tp, w_, False, True) for i, (p0, p1, amp, tp, w_) in enumerate(fold_plan(rng, wr, pf))]
    wet = ring = None
    if pf['stain'] > 0:                                                                                 # water: tide-line contour + tint + cockled board
        fld = .65 * n.lf(110, 60) + .35 * n.lf(40, 61); fld = (fld - fld.min()) / (fld.max() - fld.min()); th = .60 - .08 * min(wr, 2)
        nearE_ = np.exp(-de / STAIN_REACH)                                                              # LT55 (owner 2026-11-28: 'hyper water damaged'): the old contour ran over the WHOLE sheet in closed loops like a topographic map; a real tide stains in from an edge and stops, so the stain and its line live only near the sheet edge
        wet = blur(fld > th, 4.0) * nearE_; ring = np.exp(-((fld - th) / .011) ** 2) * (.45 + .55 * n.hf(64, .8)) * nearE_
    Hm = np.zeros((H, W), np.float32)
    fk = pf['fold']                                                                                      # big folds / stray creases show by the profile's fold amount (0 under plastic); the spine hinge (cr[0]) is the sleeve's own structure and always stays
    for i_, c in enumerate(cr):
        if i_ == 0 or fk > 0: Hm[c[0]] += c[1] * (1. if i_ == 0 or fk == 1. else fk)                                # in place, in the same order as the old sum -> bit-identical
    Hm = Hm + 7 * n.lf(90, 7) + 1.5 * n.lf(20, 8)
    if wet is not None: Hm = Hm + 1.6 * wet * n.lf(24, 62)
    gy, gx = np.gradient(Hm); g = gx * .75 + gy * .65; shade = np.clip(1 + .42 * wr ** .5 * g, .45, 1.55)
    spec = np.clip(g - .30, 0, None) * 16 * wr ** .5                                                    # gloss catch-light on fold crests
    e = np.exp(-de / 6.); sc = e * (.4 + 1.1 * n.lf(25, 11)) + .5 * (n.hf(12, 1.1) - .5) + .1
    if pf['edge'] > 0:                                                                                  # worn edge = graded fade + fibre fuzz, not ink -> flat white in one pixel (owner 2026-11-20; constants in wear_decals.EDGE_*)
        EF_ = WD.edge_fields(seed); tb_ = np.minimum(yy, H - 1 - yy) < np.minimum(xx, W - 1 - xx); sc = sc + WD.EDGE_STREAK * np.where(tb_, EF_[0], EF_[1]) * np.exp(-de / 14.)
        sch_ = np.exp(-de / WD.EDGE_HALO_R) * (.4 + 1.1 * n.lf(25, 11)) + .5 * (n.hf(12, 1.1) - .5) + .1 + WD.EDGE_STREAK * np.where(tb_, EF_[0], EF_[1]) * np.exp(-de / 30.)
        edge = blur(WD.edge_grade(sc, .62 + (.10 if cream else 0) - .10 * (wr * pf['edge'] - 1), np.clip(.5 + (n.hf(13, EDGE_STIP_S) - .5) * EDGE_STIP_K, .1, 1.), sch_), .6) * min(1, .4 + pf['edge'])
    else: edge = np.zeros((H, W), np.float32)
    edge = edge * (1 - SPINE_EDGE_EASE * np.clip((124 - xx) / 10., 0, 1))      # LT64: the spine's own edges carry less of the pale fray (it read as left-over white wear on the spine)
    crack = np.zeros((H, W), np.float32); rub = np.zeros((H, W), np.float32)
    for i, c in enumerate(cr): np.maximum(crack[c[0]], c[2] * (1 if i == 0 else .9), out=crack[c[0]]); np.maximum(rub[c[0]], c[3], out=rub[c[0]])
    crack = blur(crack, .45) * min(.95, .6 * wr * pf['crack']); rub = rub * .30 * min(1.3, wr) * pf['rub']
    aniso = cv2.resize(cv2.resize(n.lf(3, 15), (W, H // 6), interpolation=cv2.INTER_CUBIC), (W, H), interpolation=cv2.INTER_CUBIC)
    scuff = blur(((aniso > .80) & (n.lf(40, 16) > .62)), .6) * (.15 + .85 * np.exp(-de / 70.)) * (.35 if cream else .6) * wr * pf['scuff']
    parts = [edge * (.7 if cream else 1.), crack, scuff, rub]
    wid = 2.0 + 4.5 * n.lf(12, 91); rimm = blur(((de < wid) * np.clip((n.hf(90, SPECK_S) - .40) / SPECK_W + .5, 0, 1)), .7) * min(1., pf['rim'] * wr); parts.append(rimm)
    gate = (noise1d(np.random.default_rng(seed + 5), H) > .36)[:, None]; seam = np.exp(-((xx - 120.5) / 1.4) ** 2) * gate * min(.9, pf['seam'] * wr * .75); parts.append(seam)
    capd = np.minimum(yy, H - 1 - yy); capm = np.exp(-capd / 15.) * (xx < 121) * np.clip((n.hf(92, SPECK_S) - .46) / SPECK_W + .5, 0, 1); parts.append(blur(capm, .5) * min(1., pf['cap'] * wr))
    if ring is not None: parts.append(ring * STAIN_LINE_LOSS * pf['stain'])
    corner_loss, board, outside = corner_wear(n, rng, pf['corner'], wr); parts.append(corner_loss)
    Lm = np.clip(np.maximum.reduce(parts), 0, 1)[..., None]
    trace('base_wear', profile=style.profile, wear=wr, keys={k_: pf[k_] for k_ in ('edge', 'crack', 'scuff', 'rub', 'rim', 'seam', 'cap', 'stain', 'corner', 'fold') if pf.get(k_)}, ink_lost=round(float(Lm.max()), 3))
    _exc = []
    def _ex():                                                                                          # ONE exposed paper (fibre grain, dirt tone, leftover-ink streaks) for the base edge / crease / tear / corner layers: the same felted texture `edgewear` shows (owner B2 2026-11-21)
        if not _exc: _exc.append(WD.exposed_paper(seed))
        return _exc[0]
    exb_ = (pf['edge'] > 0 or pf['tear'] > 0 or pf['corner'] > 0 or style.tear is True) and EXPOSED_TEX
    if exb_ and float(Lm.max()) > .05: Lm = Lm * (1 - WD.EXPOSED_REMNANT * _ex()[2][..., None] * np.clip((Lm - .30) / .5, 0, 1))      # a little of the old ink stays in streaks inside the exposed paper
    if pf['edge'] > 0: T = WD.ink_shift(T, seed, de, wr * pf['edge'])
    trace('exposed_paper', on=bool(exb_), ink_shift=pf['edge'] > 0)
    grime = 1 - .16 * wr * pf['grime'] * np.exp(-de / 30.)[..., None] * (.5 + n.lf(30, 17)[..., None])
    out = paper * grime * (Lm + (1 - Lm) * T) * shade[..., None] + spec[..., None]                      # subtractive print model
    if exb_ and float(Lm.max()) > .05: E_ = np.clip((Lm - .30) / .5, 0, 1); fb_, tn_, _ = _ex(); out = out * (1 + E_ * (tn_ - 1)) + E_ * fb_            # exposed paper: dirt / yellow patches (many shades of white) and fibre grain
    if pf['edge'] > 0 and WD.EDGE_LIP_BASE > 0: lipb_ = np.clip(blur(edge, .7) * (1 - blur(edge, .7)) * 4., 0, 1); out = out * (1 - WD.EDGE_LIP_BASE * lipb_[..., None])      # where the ink film ends on the worn edge: a thin dark line (the print has thickness): on a light cover the pale board alone would not show the edge at all (owner 2026-11-29)
    if wet is not None:
        k = pf['stain'] * min(wr, 2) / 1.3
        out = out * (1 - np.clip(wet * .30 * k, 0, .8)[..., None] * np.array([.10, .18, .34], np.float32))         # brown/yellow stain
        out = out * (1 - np.clip(ring * STAIN_LINE_DARK * k, 0, .8)[..., None] * np.array([.28, .40, .60], np.float32))        # darker tide line
        mold = (n.hf(65, .6) > .978) & (blur(wet, 3) > .3); out = out * (1 - .55 * blur(mold, .6)[..., None] * np.array([.5, .3, .6], np.float32))
    out += 255 * (np.clip(1 - np.abs(xx + yy * .55 - 430) / 230, 0, 1) ** 2 * .06 * (xx > 120))[..., None]
    out += 255 * .05 * (np.exp(-(W - 1 - xx) / 1.5) + np.exp(-yy / 1.5))[..., None]
    out *= (1 - .35 * pf['fold'] * (n.hf(33, .5) > .988)[..., None]); out += 40 * pf['fold'] * (n.hf(34, .5) > .99)[..., None]      # dust specks: none under plastic
    out += (n.hf(21, .5)[..., None] - .5) * 14
    if pf.get('pristine', 0) > 0:                                                                       # factory paper: crisp die-cut edge, a bevel catch-light on the top / left edges, fine fibre grain, faint satin sheen
        fib = (cv2.GaussianBlur(np.random.default_rng(seed + 31).standard_normal((H, W)).astype(np.float32), (0, 0), .7) * .5 + cv2.GaussianBlur(np.random.default_rng(seed + 32).standard_normal((H, W)).astype(np.float32), (0, 0), 2.2) * 1.3)
        out = out * (1 + .012 * fib[..., None]) + 255 * .035 * (np.exp(-np.minimum(xx, yy) / 1.1))[..., None] - 255 * .05 * (np.exp(-np.minimum(W - 1 - xx, H - 1 - yy) / 1.3))[..., None]
        out = out + 255 * .035 * np.clip(1 - np.abs(xx * .6 + yy - 520) / 190, 0, 1)[..., None] ** 2 * (xx > 123)[..., None]
    trace('composite', stain=wet is not None, pristine=pf.get('pristine', 0) > 0)
    torn_ = style.tear is True or (style.tear is None and DC.roll('tear', rng, min(.9, pf['tear'] * wr), 'profile tear x wear', reads='profile, wear'))      # (main render rng: tear_masks draws after it)
    if style.tear is not None: DC.note('tear', 'set by the style', result=bool(style.tear))
    if torn_ and pf.get('fold', 1) <= 0: torn_ = False; DC.note('tear', 'hard rule: a sleeved cover is never damaged (the pinned tear is refused)', result=False)
    if torn_:
        hole, lip, dist, dep, ins = tear_masks(rng, n, wr)
        card = np.array([158, 138, 108] if style.board else [238, 233, 218], np.float32) * (.8 + .35 * n.hf(50, 1.4)[..., None] + (n.hf(51, .5)[..., None] - .5) * .25) * (.72 + .28 * np.clip(dist / np.maximum(dep, 1), 0, 1))[..., None]
        fbt_, tnt_, _ = _ex() if EXPOSED_TEX else (0., 1., None); card = card * tnt_ + fbt_; out = out * (1 - lip[..., None]) + (np.array([250, 247, 238], np.float32) * (.93 + .07 * n.hf(53, .5)[..., None]) * tnt_ + fbt_) * lip[..., None]
        fr_ = np.clip(blur(hole, 4.2) * (1 - hole) * 1.6, 0, 1) ** 1.4 * .70 * np.clip(.5 + (n.hf(55, .6) - .5) * 2.4, .1, 1.)[...]; out = out * (1 - fr_[..., None]) + card * fr_[..., None]       # the torn hole fades out with ink flecks like the worn edge
        ha_ = hole * (1 - WD.EDGE_INK_KEEP * .9); out = out * (1 - ha_[..., None]) + card * ha_[..., None]
    if board.max() > 0:                                                                                 # corner tips: exposed board + thin lit rim
        bc = np.array([168, 146, 114] if style.board else [228, 222, 206], np.float32) * (.8 + .3 * n.hf(72, 1.2)[..., None] + (n.hf(73, .5)[..., None] - .5) * .3)
        rim = np.clip(blur(board, 1.4) - board, 0, 1)[..., None]
        if EXPOSED_TEX: fbc_, tnc_, _ = _ex(); bc = bc * tnc_ + fbc_
        out = out * (1 - board[..., None]) + bc * board[..., None]; out = out + 38 * rim
    if outside.max() > 0: out = out * (1 - outside[..., None]) + np.array([22, 22, 24], np.float32) * outside[..., None]
    trace('tear_corners', torn=bool(torn_), corner=float(board.max()) > 0, cut=float(outside.max()) > 0)
    WD.LAST.clear()
    if pf['dmg'] > 0 or FORCE_DAMAGE: out = WD.apply(out, seed, pf, wr, np.array([158, 138, 108] if style.board else [238, 233, 218], np.float32), FORCE_DAMAGE or ([k_ for k_ in style.wear_kinds if k_ in WD.FUNCS] if style.wear_kinds else None), paper=paper * grime, shade=shade, avoid=lambda r_: (obstacle_pen(r_), subject_cov(r_)), hooks=dict(crease=lambda p0, p1, amp, k, tp, w_: crease(n, p0, p1, amp, k, tp, w_, False, True), fold_plan=lambda r_: fold_plan(r_, wr, pf), wr=wr, pf=pf, family=style.family, bias=style.wear_bias is not False, pinned=not FORCE_DAMAGE))      # shared damage decals (every family, one pool)
    trace('decals', dmg=pf['dmg'], forced=bool(FORCE_DAMAGE), last={k_: v_ for k_, v_ in WD.LAST.items() if k_ in ('kinds', 'dmg', 'where')})
    out = spine_logo_fix(out); out = apply_spine_logo_treatment(out)
    trace('logo_fix', cutout=style.cutout if style.cutout in ('face', 'spine') and LAYOUT.get('cutout') is not None else None)
    if style.cutout in ('face', 'spine') and LAYOUT.get('cutout') is not None: out = apply_cutout(out, n, LAYOUT['cutout'], style.cutout, seed, .94)      # last of the paper layers: tears, torn corners and edge loss never print over the tape seen through the notch
    if pf.get('film', 0) > 0: out = apply_film(out, n, seed, pf['film'])
    trace('film', film=pf.get('film', 0))
    bxy = LAYOUT.get('box')
    stk_ = bool(RENTAL_STICKER and 'rental' in style.labels and not (bxy and bxy[2] - bxy[0] < 340))
    if stk_:     # a sticker would bury a small picture window
        srgb, sal = rental_sticker(n, rng, wr, pf['paper'], LAYOUT.get('box'), 'burst' in style.labels, LAYOUT.get('logo_band'), base=out); shd = blur(np.roll(np.roll(sal, 3, 0), 2, 1), 2.4) * .5 if not pf.get('film', 0) > 0 else blur(np.roll(np.roll(sal, 5, 0), 3, 1), 3.2) * .55
        out = out * (1 - shd[..., None] * (1.5 if pf.get('film', 0) > 0 else 1.)); sm = (1 + (shade - 1) * .6)[..., None]; out = out * (1 - sal[..., None]) + srgb * sm * sal[..., None]

    if LAYOUT.get('over_film') is not None and pf.get('film', 0) > 0: out = composite_over_film(out, LAYOUT['over_film'])      # the tape-label sticker rides on top of the wrap
    trace('sticker', rental=stk_, over_film=LAYOUT.get('over_film') is not None and pf.get('film', 0) > 0)
    LINT[:] = lint_findings()
    trace('lint', findings=len(LINT))
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
