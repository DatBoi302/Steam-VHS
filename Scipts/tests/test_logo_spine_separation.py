"""Visual-spine logo separation guardrails: title size, orphan frame fragments, and connected artwork slices."""
import numpy as np
from PIL import Image, ImageDraw

import logo_engine as LG


def _stroked_part(size, inset=8):
    """Sparse opaque glyph-like strokes; avoid relying on external Steam cache assets."""
    im = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    step = max(8, size[0] // 18)
    for x in range(inset, size[0] - inset, step):
        d.line((x, inset, x, size[1] - inset), fill=(20, 20, 20, 255), width=max(2, step // 3))
    d.line((inset, size[1] // 2, size[0] - inset, size[1] // 2), fill=(20, 20, 20, 255), width=max(2, step // 3))
    return im


def test_stack_finish_discards_orphan_frame_arc_without_shrinking_title_rows():
    # BPM candidate: a narrow arc (146x73) plus title (446x161) and tagline (308x97).
    # The arc is <.45 of the widest part and <.25 of the original logo height.
    arc = _stroked_part((146, 73))
    title = _stroked_part((446, 161))
    tagline = _stroked_part((308, 97))

    line = LG._stack_finish([arc, title, tagline], 347)

    assert line is not None
    assert line.width >= title.width + tagline.width
    assert line.height == title.height


def test_stack_finish_keeps_dense_sibling_title_rows():
    # Similar-width rows are both title text even when tightly cropped; do not mistake one for a slab accessory.
    title = Image.new('RGBA', (300, 200), (20, 20, 20, 255))
    row_a = Image.new('RGBA', (100, 90), (20, 20, 20, 255))
    row_b = Image.new('RGBA', (95, 80), (20, 20, 20, 255))

    line = LG._stack_finish([title, row_a, row_b], 300)

    assert line is not None
    assert line.width > title.width + row_a.width


def _connected_two_row_logo(crossing_width):
    """A mic-like vertical connector joining two text-row bands around the middle cut."""
    im = Image.new('RGBA', (254, 337), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Upper mic/head mass and two wide text rows; their narrow vertical stem is the only connector.
    d.rounded_rectangle((76, 8, 178, 176), radius=30, fill=(20, 20, 20, 255))
    x0 = 127 - crossing_width // 2
    d.rectangle((x0, 125, x0 + crossing_width, 278), fill=(20, 20, 20, 255))
    d.rectangle((8, 218, 246, 265), fill=(20, 20, 20, 255))
    d.rectangle((8, 280, 246, 328), fill=(20, 20, 20, 255))
    return im


def test_moderately_sparse_connector_can_be_sliced_for_comedy_night_class():
    logo = _connected_two_row_logo(crossing_width=45)
    h = logo.height
    alpha = np.asarray(logo.getchannel('A'), dtype=float) / 255
    profile = np.convolve((alpha > .5).mean(1), np.ones(5) / 5, 'same')
    cut = 196

    parts = LG._connected_slice_parts(logo, cut, profile[cut])

    assert parts is not None
    assert len(parts) == 2
    assert min(part.height for part in parts) >= .25 * h


def test_dense_ring_connector_does_not_get_a_rectangle_slice():
    logo = _connected_two_row_logo(crossing_width=120)
    h = logo.height
    alpha = np.asarray(logo.getchannel('A'), dtype=float) / 255
    profile = np.convolve((alpha > .5).mean(1), np.ones(5) / 5, 'same')
    cut = 196

    assert profile[cut] > .22
    assert LG._connected_slice_parts(logo, cut, profile[cut]) is None
