"""Wear on / off A/B (dev): the SAME design (one art-director draw per cover) rendered twice, wear OFF (profile 'mint': no damage) and wear ON (the given profile / wear), as two identical-layout sheets so you can flip between them (L / R keys) and see exactly what the wear layers add.
  python Scipts/wear_ab.py out_prefix PROFILE WEAR N [Game1 Game2 ...]      -> out_prefix_off.jpg  out_prefix_on.jpg
Only the wear profile / amount differ: art direction (family, stickers, glyphs, spine marks, cut-outs) is drawn once and reused. Sticker positions that follow the wear profile (rental label) are the only legitimate difference.
(wear_lab.py instead draws a fresh art direction per band, so glyphs / stickers differ between sheets.)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
from PIL import Image, ImageDraw
import review_sheet as rs
v = rs.v

def main():
    pre, prof, wear, n = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); games = sys.argv[5:] or ['HollowKnight', 'Hades', 'Celeste', 'DiscoElysium']
    import new8
    cw, ch = 300, 450; cells = {'off': [], 'on': []}
    for i in range(n):
        key = games[i % len(games)]; meta, cap, assets, ap = new8.load(key); seed = ap + 100 + i * 7
        st = v.art_direct(cap, meta, seed, assets, pool={'band': 'average'})
        for tag, (pf, wr) in dict(off=('mint', .5), on=(prof, wear)).items():
            s2 = replace(st, profile=pf, wear=wr, labels=tuple(l for l in st.labels if l != 'rental') if pf != 'rental' else st.labels)
            im = v.render(cap, meta, seed, s2, assets); fam = v.LAYOUT.get('family') or st.family
            cells[tag].append((im.convert('RGB').resize((cw, ch), Image.LANCZOS), '%s %s %s w%.2f' % (key[:9], fam[:8], pf, wr)))
        print(i, key, st.family)
    cols = 6; rows = (n + cols - 1) // cols
    for tag, L in cells.items():
        S = Image.new('RGB', (cols * (cw + 6) + 6, rows * (ch + 24) + 6), (24, 24, 26)); d = ImageDraw.Draw(S)
        for k, (im, lab) in enumerate(L):
            x = 6 + (k % cols) * (cw + 6); y = 6 + (k // cols) * (ch + 24); S.paste(im, (x, y)); d.text((x, y + ch + 4), lab, fill=(255, 214, 120))
        S.save('%s_%s.jpg' % (pre, tag), quality=90); print(pre + '_' + tag + '.jpg', S.size)

if __name__ == '__main__': main()
