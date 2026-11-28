"""Wear lab (dev tool): what does a wear preset really produce?  Every cover is drawn by the art director from the preset band, so the sheet shows the real spread.
  python Scipts/wear_lab.py out.jpg BAND N [Game1 Game2 ...]     BAND = pristine | average | poor | none (no band: the art director's own spread)
Cells = N seeds cycled over the games (default 4 corpus games), each labelled  profile / wear  (the profile the band drew).  Scale .5, 6 columns."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image, ImageDraw
import review_sheet as rs
v = rs.v

def main():
    out, band, n = sys.argv[1], sys.argv[2], int(sys.argv[3]); games = sys.argv[4:] or ['HollowKnight', 'Hades', 'ObraDinn', 'DiscoElysium']
    import new8
    cells = []; cw, ch = 300, 450
    for i in range(n):
        key = games[i % len(games)]; meta, cap, assets, ap = new8.load(key); seed = ap + 100 + i * 7
        pool = {} if band == 'none' else {'band': band}
        st = v.art_direct(cap, meta, seed, assets, pool=pool); im = v.render(cap, meta, seed, st, assets)
        fam = v.LAYOUT.get('family') or st.family; import wear_decals as WD; ks = ','.join(k[:4] for k in WD.LAST.get('kinds', [])) if WD.LAST.get('dmg', 0) else '-'; lab = '%s %s %s w%.2f [%s]' % (key[:9], fam[:8], st.profile, st.wear, ks); print(lab, dict(WD.LAST))
        cells.append((im.convert('RGB').resize((cw, ch), Image.LANCZOS), lab))
    cols = 6; rows = (len(cells) + cols - 1) // cols; S = Image.new('RGB', (cols * (cw + 6) + 6, rows * (ch + 24) + 6), (24, 24, 26)); d = ImageDraw.Draw(S)
    for k, (im, lab) in enumerate(cells):
        x = 6 + (k % cols) * (cw + 6); y = 6 + (k // cols) * (ch + 24); S.paste(im, (x, y)); d.text((x, y + ch + 4), lab, fill=(255, 214, 120))
    S.save(out, quality=90); print(out, S.size)

if __name__ == '__main__': main()
