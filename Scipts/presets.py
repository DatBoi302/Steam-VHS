"""Preset catalogue: the three sub-presets the plugin shows (wear, style = family / group, busy-ness), each with an `all`.
`pool_for(wear='all', style='all', busy='all')` -> the `pool` dict a job sends to the art director (anything `all` leaves its key out, i.e. random).
  wear   -> pool['band']     (engine: WEAR_BANDS in vhs_engine.py picks profile + wear amount inside the band)
  style  -> pool['families'] (a family id = that one family; a group id = the group's families)
  busy   -> pool['busy'] + pool['labels_max']  ([lo, hi]: each cover draws its own busy-ness inside the range; labels_max caps the sticker count)
`catalogue()` is the JSON the sidecar prints under --options -> presets (ids, labels, descriptions, members), so the plugin hard-codes no list."""
WEAR = [
    dict(id='pristine', label='Pristine', desc='Sealed in plastic and mint, or out of the plastic but near-perfect.'),
    dict(id='average', label='Average', desc='Shelf-worn: edge rim, light creases, a little fade.'),
    dict(id='poor', label='Poor', desc='Beat up: torn edges, stains, heavy creasing, sun-bleached.'),
]
BUSY = [
    dict(id='clean', label='Clean', range=[0.0, 0.2], labels_max=1, extras_mult=0.4, desc='One label or glyph at most, nothing else.'),
    dict(id='balanced', label='Balanced', range=[0.35, 0.55], labels_max=2, extras_mult=1.0, desc='A sticker or two plus the spine marks.'),
    dict(id='loaded', label='Loaded', range=[0.85, 1.0], labels_max=5, extras_mult=2.2, desc='Bursts, price stickers, banners, seals: a rental-shop shelf.'),
]
GROUPS = [
    dict(id='retail-classic', label='Retail Classic', desc='What a shop shelf actually held: studio art, spine and chips.', families=['collector', 'rental', 'poster', 'wrap', 'colorspine', 'overprint', 'tsrposter']),
    dict(id='art-forward', label='Art-Forward', desc='The picture is the cover: cut-outs, depth, minimal chrome.', families=['cutposter', 'layered', 'paperprint', 'frostlabel']),
    dict(id='graphic-80s', label='Graphic 80s', desc='Flat colour, stripes and geometry: the generic VHS template look.', families=['arcs', 'bars', 'sunset', 'ribbon', 'memphis', 'kids', 'brandblock']),
    dict(id='paper-and-print', label='Paper & Print', desc='Typographic, editorial, printed-matter.', families=['paperback', 'typecard', 'gigposter', 'euro', 'obi', 'sleeve']),
    dict(id='pulp-and-dark', label='Pulp & Dark', desc='Grit, ink, horror and exploitation.', families=['grindhouse', 'horror', 'noir', 'noirpanel', 'budget']),
    dict(id='screen-and-tech', label='Screen & Tech', desc='Synthwave, LED dots, pixel art, arcade and Atari-logo looks.', families=['dotmatrix', 'pixelart', 'retro', 'grid80', 'atari']),
]
FAMILY_LABELS = dict(collector='Collector', rental='Rental', poster='Poster', wrap='Wrap', colorspine='Colour Spine', overprint='Overprint', tsrposter='TSR Poster', cutposter='Cut-out Poster', layered='Layered',
                     paperprint='Paper Print', frostlabel='Frost Label', arcs='Arcs', bars='Bars', sunset='Sunset', ribbon='Ribbon', memphis='Memphis', kids='Kids', brandblock='Brand Block', paperback='Paperback',
                     typecard='Type Card', gigposter='Gig Poster', euro='Euro', obi='Obi', sleeve='Sleeve', grindhouse='Grindhouse', horror='Horror', noir='Noir', noirpanel='Noir Panel', budget='Budget',
                     dotmatrix='Dot Matrix', pixelart='Pixel Art', retro='Retro', grid80='Grid 80', atari='Atari')

def family_group(fam):
    for g in GROUPS:
        if fam in g['families']: return g['id']
    return None

def pool_for(wear='all', style='all', busy='all'):
    """sub-preset ids -> art-director pool"""
    pool = {}
    if wear != 'all':
        assert wear in {w['id'] for w in WEAR}, wear; pool['band'] = wear
    if style != 'all':
        g = next((g for g in GROUPS if g['id'] == style), None); pool['families'] = list(g['families']) if g else [style]
    if busy != 'all':
        b = next(b for b in BUSY if b['id'] == busy); pool['busy'] = list(b['range']); pool['labels_max'] = b['labels_max']; pool['extras_mult'] = b['extras_mult']
    return pool

def catalogue(families):
    fam = [dict(id=f, label=FAMILY_LABELS.get(f, f.title()), group=family_group(f)) for f in families]
    return dict(wear=[dict(w) for w in WEAR] + [dict(id='all', label='All', desc='Any condition.')], busy=[dict(b) for b in BUSY] + [dict(id='all', label='All', desc='Any amount of stickers.')],
                groups=[dict(g) for g in GROUPS], families=fam, style_all=dict(id='all', label='All', desc='Any family.'))
