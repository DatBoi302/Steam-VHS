"""Option preview cards for the plugin's Tune tab: one game (HellDivers 2, real hero + logo + icon), one seed, one pinned family per option - ONLY the option changes.
python make_option_cards.py [--only grade spine ...] [--workers 4]   writes <delivery>/preview-cards/options/<field>/<value>.jpg (+ .thumb.jpg) and options-manifest.json
Delivery folder: $VHS_DELIVERY_DIR or Delivery/VHS-Cover-Generator."""
import sys, os, json, argparse, multiprocessing
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.normpath(os.path.join(HERE, '..'))
D = os.environ.get('VHS_DELIVERY_DIR') or os.path.join(ROOT, 'Delivery', 'VHS-Cover-Generator'); OUT = os.path.join(D, 'preview-cards', 'options')
PLUGIN_COLOURS = ['e0a020', 'd8402c', '2a9d8f', '3a7bd5', 'b04ad0', 'e8e0cc']          # the plugin's 6 accent swatches
TRUE_FALSE = [True, False]
# field -> dict(fam = family the option is shown on, vals = values, note, base = pins applied to every card of the set (instead of the mint 0.3 default), meta = store-data fields filled in for the set, pin = how a value becomes style pins)
SETS = {
    'grade': dict(fam='collector', vals=['natural', 'film', 'dusk', 'matte', 'vivid']), 'spine_style': dict(fam='collector', vals=['black', 'art', 'glass']),
    'spine_hue': dict(fam='collector', vals=['deep', 'soft', 'sky'], base=dict(spine_style='art'), note='shown with spine_style=art (the control only does anything then on collector; on colorspine it always applies)'),
    'logo_mode': dict(fam='collector', vals=['auto', 'orig', 'mono', 'accent', 'duo']), 'lockup': dict(fam='collector', vals=['plain', 'tagline', 'studio', 'plate']),
    'emblem_src': dict(fam='collector', vals=['auto', 'icon', 'subject', 'monogram']), 'frame_style': dict(fam='collector', vals=['gold', 'double', 'rounded', 'ornate', 'none'], note='subtle: a thin line round the key art; compare the full-size images'),
    'spine_thumb': dict(fam='collector', vals=TRUE_FALSE), 'art_source': dict(fam='collector', vals=['hero', 'capsule']), 'cutout': dict(fam='collector', vals=['none', 'face', 'spine']),
    'spine': dict(fam='poster', vals=['classic', 'mono', 'tint', 'bone', 'stripe']), 'frame': dict(fam='poster', vals=['black', 'cream']), 'band': dict(fam='poster', vals=['tape', 'bleed']),
    'art_fx': dict(fam='poster', vals=['none', 'gradmap', 'posterize', 'riso', 'pop', 'stencil', 'engrave', 'comic']),
    'profile': dict(fam='poster', vals=['mint', 'rental', 'sunned', 'basement', 'sealed'], base=dict(wear=1.0), note='wear amount fixed at 1.0; only the wear style changes'),
    'tear': dict(fam='poster', vals=TRUE_FALSE, base=dict(profile='basement', wear=2.3), note='basement wear 2.3 so a torn edge is plausible; a tear is a small bite at an edge, so this control is subtle by nature (compare the full-size images; ~2k pixels differ)'),
    'labels': dict(fam='poster', vals=['rental', 'burst', 'new', 'rating', 'emblem', 'score', 'tape'], base=dict(profile='rental', wear=.5, busy=0.), meta=dict(rating='PEGI 16', score='89|CRITIC SCORE', badge='4 PLAYERS', year='2025'),
                   pin=lambda v: dict(labels=(v,)), note='one sticker type per card; the card game has a rating, score, badge and a 2025 year filled in so every sticker can print'),
    'logo_title': dict(fam='bars', vals=TRUE_FALSE), 'mirror': dict(fam='bars', vals=TRUE_FALSE), 'spine_match': dict(fam='bars', vals=['match', 'contrast']),
    'accent': dict(fam='bars', vals=PLUGIN_COLOURS, pin=lambda v: dict(accent=tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))), note='the plugin\'s six swatches (hex without #), on Bars'),
    'round_window': dict(fam='rental', vals=TRUE_FALSE), 'motif': dict(fam='sleeve', vals=['numeral', 'fan', 'ring']),
    'layout': dict(fam='ribbon', vals=['frame', 'full']), 'ground': dict(fam='ribbon', vals=['cream', 'black', 'charcoal', 'paper']), 'stripes': dict(fam='ribbon', vals=['rainbow', 'muted', 'sunset', 'cool'], note='also arcs, sleeve'),
    'strip': dict(fam='overprint', vals=['none', 'dark', 'tint', 'paper']), 'wrap_mode': dict(fam='wrap', vals=['overlay', 'extend'])}
BASE_DEFAULT = dict(profile='mint', wear=.3, tear=False, cutout='none', labels=(), busy=0.)

def vkey(v):
    return ('on' if v else 'off') if isinstance(v, bool) else str(v)

def pins_for(field, val):
    S = SETS[field]; p = S['pin'](val) if S.get('pin') else {field: val}; return p

def work(a):
    field, val = a; S = SETS[field]
    import card_games as cg, vhs_engine as v
    from dataclasses import replace
    meta, cap, assets = cg.load('HellDivers2'); SEED = int(meta.appid or 7)
    if S.get('meta'): meta = replace(meta, **S['meta'])
    base = replace(v.art_direct(cap, meta, SEED, assets), family=S['fam'], pin=True, **{**BASE_DEFAULT, **S.get('base', {})})
    img = v.render(cap, meta, SEED, replace(base, **pins_for(field, val)), assets).convert('RGB'); d = os.path.join(OUT, field); os.makedirs(d, exist_ok=True); k = vkey(val)
    img.save(os.path.join(d, f'{k}.jpg'), quality=88); t = img.copy(); t.thumbnail((240, 360)); t.save(os.path.join(d, f'{k}.thumb.jpg'), quality=82)
    return field, S['fam'], k

def _init():
    import cv2; cv2.setNumThreads(1)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*'); ap.add_argument('--workers', type=int, default=4); a = ap.parse_args()
    sets = {k: x for k, x in SETS.items() if not a.only or k in a.only}; jobs = [(k, v_) for k, S in sets.items() for v_ in S['vals']]; print(len(jobs), 'cards', flush=True)
    with multiprocessing.get_context('spawn').Pool(a.workers, initializer=_init) as P:
        for r in P.imap_unordered(work, jobs, chunksize=1): print(r, flush=True)
    mp = os.path.join(D, 'preview-cards', 'options-manifest.json'); man = json.load(open(mp)) if os.path.exists(mp) else {}
    for k, S in sets.items():
        pj = lambda p: {kk: (list(vv) if isinstance(vv, tuple) else vv) for kk, vv in p.items()}
        man[k] = dict(family=S['fam'], note=S.get('note', ''), same_as='Every image: HellDivers 2 (appid 553850, real hero + logo + icon), seed 553850, family pinned, '
                      + ('base pins ' + json.dumps(pj({**BASE_DEFAULT, **S['base']})) if S.get('base') else 'mint wear 0.3, no stickers') + '; only this option changes.',
                      values={vkey(v_): dict(image=f'options/{k}/{vkey(v_)}.jpg', thumb=f'options/{k}/{vkey(v_)}.thumb.jpg', style=pj({'family': S['fam'], **S.get('base', {}), **pins_for(k, v_)})) for v_ in S['vals']})
    json.dump(man, open(mp, 'w'), indent=1); print('manifest', len(man), 'options')
