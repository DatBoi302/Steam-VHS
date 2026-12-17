"""Color preservation for small chromatic logos printed on unlike spine grounds."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

import logo_engine as LG
from engine.focus import legible_halo


def _color_logo():
    im = Image.new('RGBA', (120, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, 54, 56), radius=16, fill=(56, 88, 150, 255))
    d.rounded_rectangle((66, 8, 112, 56), radius=16, fill=(156, 80, 108, 255))
    d.rectangle((19, 28, 101, 36), fill=(94, 132, 168, 255))
    return im


def _mean_saturation(im):
    a = np.asarray(im.convert('RGBA'), np.float32)
    m = a[..., 3] > 128
    rgb = a[..., :3] / 255
    sat = (rgb.max(2) - rgb.min(2)) / np.maximum(rgb.max(2), 1e-6)
    return float(sat[m].mean())


def test_muted_spine_logo_applies_the_approved_saturation_and_value_recipe():
    logo = _color_logo()
    before = LG.logo_stats(logo)
    before_value = float(np.asarray(logo.convert('RGB'), np.float32).max(2).mean())

    muted = LG.muted_spine_logo(logo)

    after = LG.logo_stats(muted)
    after_value = float(np.asarray(muted.convert('RGB'), np.float32).max(2).mean())
    assert after['sat'] == pytest.approx(before['sat'] * .35, abs=.02)
    assert after_value == pytest.approx(before_value * .88, abs=1.5)


def test_spine_treatment_choice_is_seeded_and_ad_favors_after():
    from engine.ad import SPINE_LOGO_TREATMENTS, art_direct
    from engine.style import Meta

    assert SPINE_LOGO_TREATMENTS == (('after', .8), ('muted', .2))
    capsule = Image.new('RGB', (600, 900), (110, 125, 145))
    meta = Meta(title='Sample', dev='Studio', tags=())
    assets = {'logo': _color_logo()}

    from engine.state import AD_LOG
    pool = {'lock': {'logo_title': True}}
    first = art_direct(capsule, meta, 41, assets, pool)
    choice = next(row for row in AD_LOG if row.get('choice') == 'spine logo treatment')
    repeated = art_direct(capsule, meta, 41, assets, pool)

    assert first._spine_logo_treatment == repeated._spine_logo_treatment
    assert first._spine_logo_treatment in ('after', 'muted')
    assert choice['base'] == {'after': .8, 'muted': .2}


def test_ad_muted_treatment_is_applied_only_to_the_final_spine_logo(monkeypatch):
    import engine.focus as F
    import engine.spine as SP
    from engine.state import ASSETS, LAYOUT

    logo = _color_logo()
    canvas = Image.new('RGB', logo.size, (126, 126, 126))
    old_assets, old_layout = ASSETS.copy(), LAYOUT.copy()
    monkeypatch.setattr(F.CN, 'gate', lambda *_args, **_kwargs: (0, 0))
    monkeypatch.setattr(F, 'legible_halo', lambda _ink, im, _mask, _x, _y: im)
    try:
        ASSETS.clear(); ASSETS['_spine_logo_treatment'] = 'muted'
        LAYOUT.clear()
        F.stamp(canvas, logo.convert('RGB'), (0, 0), 'spine logo', logo.getchannel('A'), panel='spine')
        assert LAYOUT['spine_logo_treatment'] == 'muted'
        stamped = Image.fromarray(np.dstack((LAYOUT['spine_logo_rgb'].astype(np.uint8), np.uint8(np.clip(LAYOUT['spine_logo'][2], 0, 1) * 255))), 'RGBA')
        assert _mean_saturation(stamped) == pytest.approx(_mean_saturation(logo), abs=.02)
        finished = SP.apply_spine_logo_treatment(np.asarray(canvas, np.float32))
        mask = LAYOUT['spine_logo'][2]
        final_logo = Image.fromarray(np.dstack((np.uint8(np.clip(finished, 0, 255)), np.uint8(np.clip(mask, 0, 1) * 255))), 'RGBA')
        assert _mean_saturation(final_logo) == pytest.approx(_mean_saturation(logo) * .35, abs=.03)
        assert LG.legible(final_logo, LG.rgb_luminance((126, 126, 126)), .24)
    finally:
        ASSETS.clear(); ASSETS.update(old_assets)
        LAYOUT.clear(); LAYOUT.update(old_layout)


def test_internal_spine_treatment_is_not_a_caller_style_field():
    from vhs_sidecar import style_json, to_style
    from engine.style import Style

    auto = Style(_spine_logo_treatment='muted')
    style = to_style(auto, {'_spine_logo_treatment': 'after'})

    assert style._spine_logo_treatment == 'muted'
    assert '_spine_logo_treatment' not in style_json(style)


def test_spine_rgb_background_metric_uses_same_gamma_domain_as_logo_stats():
    rgb = (180, 118, 94)

    stats = LG.logo_stats(Image.new('RGBA', (1, 1), (*rgb, 255)))
    assert abs(LG.rgb_luminance(rgb) - stats['lum']) < .01


def test_hue_lift_reaches_contrast_without_washing_out_logo_color():
    logo = _color_logo()
    before = LG.logo_stats(logo)

    out = LG.hue_lift(logo, bg_lum=.70, need=.24)

    after = LG.logo_stats(out)
    assert after['sat'] >= before['sat'] * .9
    assert abs(after['lum'] - .70) >= .24


def test_legible_halo_does_not_retone_a_colorful_logo_to_near_black_or_white():
    logo = _color_logo()
    canvas = Image.new('RGB', logo.size, (126, 126, 126))
    mask = logo.getchannel('A')
    original_sat = _mean_saturation(logo)

    out = legible_halo(canvas, logo, mask, 0, 0)

    assert _mean_saturation(out) >= original_sat * .9


def test_final_spine_logo_correction_keeps_chroma_on_a_light_ground():
    from engine.state import LAYOUT
    from engine.spine import spine_logo_fix

    h, w = 64, 120
    mask = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((8, 8, 112, 56), radius=18, fill=255)
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:, :40] = (65, 145, 180)
    rgb[:, 40:80] = (165, 92, 152)
    rgb[:, 80:] = (176, 130, 62)
    alpha = np.asarray(mask, np.float32) / 255
    canvas = np.full((900, 600, 3), 194, np.float32)
    x, y = 40, 130
    base = canvas[y:y+h, x:x+w]
    canvas[y:y+h, x:x+w] = base * (1 - alpha[..., None]) + rgb * alpha[..., None]
    old = LAYOUT.copy()
    try:
        LAYOUT.clear()
        LAYOUT['spine_logo'] = (x, y, alpha)
        LAYOUT['spine_logo_rgb'] = rgb.astype(np.float32)
        out = spine_logo_fix(canvas)
    finally:
        LAYOUT.clear(); LAYOUT.update(old)

    before_sat = _mean_saturation(Image.fromarray(np.dstack((rgb, np.asarray(mask))), 'RGBA'))
    after = out[y:y+h, x:x+w]
    after_sat = _mean_saturation(Image.fromarray(np.dstack((np.uint8(np.clip(after, 0, 255)), np.asarray(mask))), 'RGBA'))
    assert after_sat >= before_sat * .95
