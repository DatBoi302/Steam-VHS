#!/usr/bin/env python3
"""Owner-facing review sheet: a few covers at ~.6 scale with a one-line 'what to look at' caption under each (images + words in one file).
  python review_sheet.py items.json out.jpg [--cols 5] [--scale .6]
items.json = [{"src":"ref"|"corp","key":"Hades"|620,"style":{...},"seed":0,"cap":"what changed"}, ...]"""
import os, sys, json, argparse, textwrap
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image, ImageDraw, ImageFont
import ref55, sgdb_assets as SG, bench
SG.fetch = lambda *a, **k: None; SG.fetch_icon = lambda *a, **k: None; ref55.steam_icon_hash = lambda a: None
import vhs_engine as v
def fnt(sz, bold=False):
    for p in (r'C:\Windows\Fonts\segoeuib.ttf' if bold else r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\arial.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()
def meta_seed(it):
    import card_games; return card_games.GAMES[it['key']]['appid']

def render_item(it):
    over = it.get('style') or {}; off = it.get('seed', 0)
    if it['src'] == 'game':
        import card_games; meta, cap, assets = card_games.load(it['key']); seed = meta_seed(it) + off
    elif it['src'] == 'new':
        import new8; meta, cap, assets, ap = new8.load(it['key']); seed = ap + off
    elif it['src'] == 'ref':
        idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); k = it['key']; meta, cap, assets = ref55.load(k, idx[k]); seed = idx[k]['appid'] + off
    else:
        i = int(it['key']); cap, meta = bench.load(i); assets = bench.assets_for(i); seed = i + off
    st = replace(v.art_direct(cap, meta, seed, assets), pin='family' in over, **{kk: (tuple(x) if isinstance(x, list) else x) for kk, x in over.items()})
    im = v.render(cap, meta, seed, st, assets); fam = v.LAYOUT.get('family') or st.family          # the family that was PRINTED: the engine swaps an unpinned family for a title-safe one, so st.family (the art director's plan) is often not what was drawn
    if fam != st.family: print('  [planned %s -> printed %s]' % (st.family, fam))
    return im, fam
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('items'); ap.add_argument('out'); ap.add_argument('--cols', type=int, default=5); ap.add_argument('--scale', type=float, default=.6); a = ap.parse_args()
    items = json.load(open(a.items)); cw, ch = int(600 * a.scale), int(900 * a.scale); capw = cw; f = fnt(15); fb = fnt(16, True); cells = []
    for it in items:
        im, fam = render_item(it); im = im.resize((cw, ch), Image.LANCZOS); lines = textwrap.wrap(it['cap'], width=int(cw / 7.6)); cells.append((im, it.get('label', str(it['key'])), lines)); print(it['key'], fam)
    rows = [cells[i:i + a.cols] for i in range(0, len(cells), a.cols)]; cap_h = 22 + 19 * max(len(c[2]) for c in cells) + 8; pad = 10
    S = Image.new('RGB', (a.cols * (cw + pad) + pad, len(rows) * (ch + cap_h + pad) + pad), (24, 24, 26)); d = ImageDraw.Draw(S)
    for ri, row in enumerate(rows):
        for ci, (im, lab, lines) in enumerate(row):
            x = pad + ci * (cw + pad); y = pad + ri * (ch + cap_h + pad); S.paste(im, (x, y)); d.text((x, y + ch + 3), lab, font=fb, fill=(255, 214, 120))
            for li, l in enumerate(lines): d.text((x, y + ch + 24 + 19 * li), l, font=f, fill=(222, 222, 222))
    S.save(a.out, quality=90); print(a.out, S.size)
if __name__ == '__main__': main()
