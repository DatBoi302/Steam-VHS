#!/usr/bin/env python3
"""VHS print-sheet engine v3 (capsule 600x900 only).
Pure function:  render(capsule: PIL.Image, meta: Meta, seed: int, style: Style) -> PIL.Image  (opaque RGB)
CLI:  python vhs_engine.py capsule.png [more...] -o OUT [--seed N] [--wear W] [--frame black|cream] [--profile mint|rental|sunned|basement] [--spine auto|classic|mono|tint|bone|stripe]
                           [--band auto|tape|bleed] [--family auto|poster|budget|retro|euro|kids|horror|obi] [--slogan TXT] [--duo on|off] [--labels rental,burst,new,rating,emblem] [--badge TXT] [--title T] [--dev D] [--year Y] [--tags "A,B,C"] [--sheet]
deps: pillow numpy opencv-python. Fonts (OFL) live in ../Resources/fonts (auto-downloaded if missing)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Facade: every engine name, re-exported from Scipts/engine/ (where each lives: the module docstrings, Docs/guides/PIPELINE.md).
# SET a tunable / switch / function only through tune(name, value): a plain vhs_engine.X = ... no longer reaches the module that reads X.
from engine import tune
from engine.base import (
    FS, WD, random, argparse, math, os, re, sys, urllib, zlib, dataclass, field, replace, lru_cache, np, cv2, Image, ImageDraw, ImageFont, ImageFilter,
    XL, LG, VS, CN, W, H, HERE, FROZEN, RES_DIR, ASSET_DIR, FONT_DIR, FONTS, yy, xx, CREAM, BLACK, GREY, AX0, AX1, AY0, ASSETS, NOTES, FOCUS, LINT,
    ART_FX, LAYOUT, FRONT0, MARGIN, RENTAL_STICKER, SLOP, TITLE_DETECT, SUBJECT_ON, FOCUS_ON, FACE_W, TITLE_W)
from engine.family_tables import (
    FX_FAMS, MATCH_ALWAYS, SPINE_STOCK, FRAME_BY_FAMILY, FADE_CAP, ROUGH_FAMS, FACE_BASE, SUBJECT_FAMS, FAMILY_TAGS, SPINE_BASE, HERO_OWN_FAMS,
    OWN_TITLE_FAMS, SPINE_TYPESET_FAMS, LOGO_PRINT_FAMS, _safe_pool, TITLE_SAFE_FAMS, FAMILY_WEIGHTS, PLAYFUL_F, SERIOUS_F, LOUD_OFF, NOASSET, NEEDS_LOGO)
from engine.ad_factors import GRIM_TAGS, grim_level, tone_mult
from engine.draw import (
    font, _unit, Noise, blur, lum, contrast, readable, spaced, swidth, fit_font, NAME_SUFFIX, fit_name, ellipsize, palette, hsv_to_rgb, hue_stats,
    subject_edges, mask_to_window)
from engine.cutout import NOTCH_ARCH, NOTCH_FORCE, cutout_geom, notch_label, CUT_SHADOW, cut_shadow_params, cut_shadow, apply_cutout
from engine.fit import BLEED_Y0, BLEED_Y1, MAX_EXT, QUIET, unletterbox, unletterbox_box, surround_crop, edge_energy, plan_fit, extend_art
from engine.focus import (
    _LTB, _RAW, MATCH_ENERGY, logo_title_box, LAYOUT_DBG, _LOGO_GM, _logo_gm, _merge_logo_gm, title_boxes_art, EXTENT_HP, _logo_extent_box, _po, note,
    title_free, focus_reset, focus_prot, _area, _ov, _cut, title_clip_risk, note_map, prot_win, win_boxes, prot_out, subject_out, subject_cov, PRINT,
    _mirror, reg, obstacle_pen, lint_findings, stamp, shift_tone, legible_halo, mark_mask)
from engine.art_look import (
    STENCIL_LOCAL, EXACT_BLEED, EXACT_TEX, EXACT_KEEP, EXACT_SOFT, FX_TITLE_KEEP, FX_FACE_KEEP, FX_KINDS, FX_KIND_W, FX_RAMPS, ring_ground, dom_ground,
    MARK_KEEP, FLAT_SHARE_T, ENGRAVE_FLAT_W, flat_share, fx_weights, set_art_fx, gen_ramp, _keep_mask, _screen, _lines, art_look, _off_plateau,
    window_gmask, _glyph_contrast, ink_treat, treat_art)
from engine.spine import (
    LOGO_CHROMA_MIN, LOGO_LIFT_CR, LOGO_LIFT_MAX, spine_logo_fix, _logo_keyline, spine_contrast, SEAM_MIN, SEAM_MAX, SEAM_TOL, SPINE_SAME_PALETTE,
    spine_match, _STEAM, platform_mark, _GLY, glyph_mask, glyph_mark, SPINE_STEAM, SPINE_FMT, spine_patch, mark_groups, spine_marks)
from engine.parts import (
    put_logo, vtext, reg_spine_title, initials, fit_dev_short, smart_title, catno, an, credit, spine_classic, tags_fit, tagtxt, tagline, starburst,
    eff_frame, one_colour_ink, find_logo, crop_window, pan_protect, wrap2, barcode, corner_pick, vhs_box, credits_block, TAGBAND_LINES, tagband,
    peak_hue_rgb, retint, wide_art, is_wide, fit_extend_raw, fit_extend, ss_layer, put, fit_window, paste_arr, text_shadow, frosted_spine, GROUNDS,
    STRIPES, hsv_hue, stripe_set, ell, vhs_code, rings_logo, boxed, grid_bg, vspine_text, logo_title, paste_masked, title_only_art, window_art, code_chip,
    rec_mins, rec_table, ultra_chip, hq_chip, layout_flags, darken_rows, MOODS, MOOD_FONTS, mood_of, studio_slug, studio_asset, studio_roundel,
    studio_mark, hero_window, hero_ok, title_logo, GRADES, grade_hero, dominant_hue_colour, soft_spine_colour, subject_crop, make_emblem, front_art,
    overlay_logo, paper_ground, stripe_bands, stripe_layer, VHS_COMBOS, vhs_stack, stamp_stack, _text_mask, EXPOSED_TEX, VHS_SWAP, ground_fill, vhs_pass)
from engine.families.arcs import build_arcs
from engine.title_erase import INPAINT_ON, _glyph_hole, inpaint_baked, crop_clear_title, trim_logo
from engine.subject import _flat_ground, _logo_card, _loose_subject, _subject_redraw, _subject_art, _subject_gate, mask_edge_ratio, CUTOUT_MODEL, DEPTH_ON, _find_subject
from engine.families.atari import ATARI_SETS, atari_loop, build_atari
from engine.families.bars import split_title, barcode_v, BAR_SETS, build_bars
from engine.families.brandblock import build_brandblock
from engine.families.budget import duo_map, paste_tint, build_budget
from engine.families.collector import rounded_thumb, chip_text_fit, flat_spine_panel, art_spine_panel, lockup_extras, FX_PLATE, face_cover_place, build_collector
from engine.style import Meta, Style, PROFILES, _k, _v, _d, FORCE_DAMAGE
from engine.labels import (
    emblem, EMBLEMS, rating_box, label_col, meld, with_halo, ribbon_colors, new_ribbon, score_stamp, _corners, slot, pic_stickers, SYMBOL_KINDS,
    _clear_of_type, _slot_box, apply_labels, _apply_labels, MELD_K, EXTRA_W, EXTRA_PHYS, EXTRA_PREF, corner_detail, place_extras, rental_sticker)
from engine.families.colorspine import spine_colour, build_colorspine
from engine.families.cutposter import build_cutposter
from engine.families.dotmatrix import DOT_SPINE_PLATE, build_dotmatrix
from engine.families.euro import build_euro
from engine.families.frostlabel import build_frostlabel
from engine.families.gigposter import build_gigposter
from engine.families.grid80 import grid80_spine, GRID80_INKS, grid80_ink, build_grid80_full, build_grid80
from engine.families.grindhouse import build_grindhouse
from engine.families.horror import blood, build_horror
from engine.families.kids import build_kids
from engine.families.layered import quiet_place, build_layered
from engine.families.memphis import memphis_shapes, build_memphis
from engine.families.noir import light_leak, build_noir
from engine.families.noirpanel import build_noirpanel
from engine.families.obi import build_obi
from engine.families.overprint import _title_free_pic, left_content, build_overprint
from engine.families.paperback import build_paperback
from engine.families.paperprint import edge_feather, outlined, build_paperprint
from engine.families.pixelart import build_pixelart
from engine.families.poster import spine_mono, spine_tint, spine_bone, spine_stripe, build_poster
from engine.families.rental import circle_crop, label_box, build_rental
from engine.families.retro import build_retro
from engine.families.ribbon import ribbon_corner, tube, tail_row, build_ribbon
from engine.families.sleeve import stripes_text, ink_on, build_sleeve
from engine.families.sunset import PAPER_CREAM, sunset_art_ramp, sunset_cut, sunset_stripes, sunset_spine, build_sunset_full, slats_collide, SLAT_BUSY, SLAT_DBG, build_sunset
from engine.families.tsrposter import build_tsrposter
from engine.families.typecard import stack_fit, build_typecard
from engine.families.wrap import build_wrap
from engine.families import BUILDERS, build_ink
from engine.ad import tag_scores, choose_family_scored, choose_family, TAG_P, WEAR_BANDS, art_direct, nice_title
from engine.film import apply_film, FADE_LIFT, FADE_WARM, FADE_BASE, FADE_SLOPE, FADE_KEEP, FADE_COOL_KEEP, composite_over_film
from engine.wear import (
    crease_full, CREASE_MARGIN, _XX, _YY, crease, _edge_pt, fold_plan, noise1d, EDGE_STIP_S, EDGE_STIP_K, TEAR_JIT, tear_masks, SPECK_S, SPECK_W,
    CORNER_ROI, CORNER_JIT, corner_wear)
from engine.pipeline import preflight, render
from engine.state import TRACE, trace, AD_LOG       # (step 6) per-stage trace of the last render; (step 5) the AD decision log; both read by lab.py why
from engine.decide import POLICY, Rule            # (pick / roll / amount / choose / note stay in engine.decide: `note` here is the render NOTES one)
from engine.ad import FAMILY_RULES, PROFILE_ODDS, WEAR_RANGE, SPINE_ODDS, FRAME_DECK, LABEL_ODDS, BUSY_BASE, GLYPH_POOL, STICKER_POOL
from engine.ad_factors import ArtworkProfile
from engine.schema import _S, _LOGO_T, _FX_FAMS, STYLE_SCHEMA, _REQ, _c
import argparse, os
from PIL import Image

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('inputs', nargs='+'); ap.add_argument('-o', '--out', default='vhs_out')
    ap.add_argument('--seed', type=int, default=1); ap.add_argument('--title'); ap.add_argument('--dev', default='Studio Name'); ap.add_argument('--year', default='2026')
    ap.add_argument('--tags', default='Action,Adventure'); ap.add_argument('--badge', default=''); ap.add_argument('--slogan', default=''); ap.add_argument('--mirror', choices=['on', 'off']); ap.add_argument('--layout', choices=['frame', 'full']); ap.add_argument('--rating', default=''); ap.add_argument('--emblem', default=''); ap.add_argument('--family', default='auto', choices=['auto', 'typecard', 'paperback', 'poster', 'budget', 'retro', 'euro', 'kids', 'horror', 'grindhouse', 'obi', 'wrap', 'ribbon', 'bars', 'grid80', 'sunset', 'collector', 'rental', 'colorspine', 'noir', 'sleeve', 'paperprint', 'overprint', 'tsrposter', 'memphis', 'brandblock', 'arcs', 'layered', 'cutposter', 'atari', 'frostlabel', 'noirpanel', 'dotmatrix', 'pixelart']); ap.add_argument('--duo', choices=['on', 'off']); ap.add_argument('--wear', type=float, default=1.3, help='0.5 light .. 2.5 wrecked')
    ap.add_argument('--profile', default='rental', choices=list(PROFILES)); ap.add_argument('--labels', default='', help='comma list: rental,burst,new,rating,emblem')
    ap.add_argument('--frame', default='black', choices=['black', 'cream']); ap.add_argument('--spine', default='auto', choices=['auto', 'classic', 'mono', 'tint', 'bone', 'stripe'])
    ap.add_argument('--band', default='auto', choices=['auto', 'tape', 'bleed']); ap.add_argument('--sheet', action='store_true'); ap.add_argument('--board', action='store_true', help='thick card stock (box sets)'); ap.add_argument('--tear', choices=['on', 'off'])
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); outs = []
    for p in a.inputs:
        stem = os.path.splitext(os.path.basename(p))[0]
        m = Meta(title=(a.title or nice_title(stem)).upper(), dev=a.dev, year=a.year, tags=tuple(t.strip() for t in a.tags.split(',')), badge=a.badge, slogan=a.slogan, rating=a.rating, emblem=a.emblem)
        st = Style(frame=a.frame, spine=a.spine, band=a.band, wear=a.wear, profile=a.profile, tear=None if a.tear is None else a.tear == 'on', labels=tuple(x for x in a.labels.split(',') if x),
                   board=a.board, mirror=None if a.mirror is None else a.mirror == 'on', layout=a.layout, family=a.family, pin=a.family != 'auto', duo=None if a.duo is None else a.duo == 'on')
        r = render(Image.open(p), m, a.seed, st); fp = os.path.join(a.out, stem + '_vhs.png'); r.save(fp); outs.append(r); print('wrote', fp)
    if a.sheet or len(outs) > 1:
        s = Image.new('RGB', (610 * len(outs), 900), (30, 30, 30))
        for i, r in enumerate(outs): s.paste(r, (i * 610, 0))
        s.save(os.path.join(a.out, 'contact_sheet.png'))
