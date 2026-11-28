"""Sun-fade regression (dev): the SAME design rendered without and with sun fade across the corpus; prints per-cover colour / contrast shifts so a fade that washes, recolours or darkens a cover (the recurring odd-coloured-title bug) shows up as a number, not a hunch.
  python Scipts/fade_regress.py out.tsv PROFILE WEAR PART NPARTS [seeds_per_game]     PART 0..NPARTS-1 splits the game list so several runs can go at once
Columns: game seed family | dBR = shift of (mean B - mean R) over the face (fade is WARM, so it should be <= 0; > 0 = a cooler / blue wash) | dL = change of mean luminance | dC = change of mean chroma | dP5 / dP95 = change of the 5th / 95th luminance percentile in the title band (contrast squeeze) | dRGB = biggest per-channel mean shift.
Thumbnails land in Review/fade/ (off, on) for the sheet maker (fade_sheet.py)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import replace
import numpy as np
from PIL import Image
import review_sheet as rs
v = rs.v

def stats(a, b):
    a = a.astype(np.float32); b = b.astype(np.float32); fa = a[:, 121:]; fb = b[:, 121:]
    la = fa @ np.array([.299, .587, .114], np.float32); lb = fb @ np.array([.299, .587, .114], np.float32)
    ca = fa.max(2) - fa.min(2); cb = fb.max(2) - fb.min(2)
    ta, tb = la[20:210, 20:], lb[20:210, 20:]
    br = lambda x: float(x[..., 2].mean() - x[..., 0].mean())
    return dict(dBR=br(fb) - br(fa), dL=float(lb.mean() - la.mean()), dC=float(cb.mean() - ca.mean()), dP5=float(np.percentile(tb, 5) - np.percentile(ta, 5)), dP95=float(np.percentile(tb, 95) - np.percentile(ta, 95)), dRGB=float(np.abs(fb.mean((0, 1)) - fa.mean((0, 1))).max()))

def rect_stats(a, b, rects):
    # per printed title / logo / text rect: contrast (P95-P5 luminance) kept, mean-luminance change, hue shift of the mean colour; worst rect wins
    W_ = np.array([.299, .587, .114], np.float32); worst = dict(cK=9., dLm=0., name='-'); 
    for nm, rc in rects:
        if nm not in ('logo', 'text', 'title') or len(rc) != 4: continue
        x0, y0, x1, y1 = [int(round(t)) for t in rc]; x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, 600), min(y1, 900)
        if x1 - x0 < 24 or y1 - y0 < 12 or x0 < 121: continue
        pa = a[y0:y1, x0:x1].astype(np.float32) @ W_; pb = b[y0:y1, x0:x1].astype(np.float32) @ W_; ca = np.percentile(pa, 95) - np.percentile(pa, 5); cb = np.percentile(pb, 95) - np.percentile(pb, 5)
        if ca < 25: continue
        ck = cb / ca; dm = float(pb.mean() - pa.mean())
        if ck < worst['cK']: worst = dict(cK=float(ck), dLm=dm, name='%s@%d,%d' % (nm, x0, y0))
    return worst

def main():
    out, prof, wear, part, nparts = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]); per = int(sys.argv[6]) if len(sys.argv) > 6 else 2
    import new8
    os.makedirs(os.path.join(os.path.dirname(HERE), 'Review', 'fade'), exist_ok=True); tn = os.path.join(os.path.dirname(HERE), 'Review', 'fade')
    games = list(new8.GAMES)[part::nparts]
    with open(out, 'w') as fh:
        fh.write('game\tseed\tfamily\tcK\tdLm\trect\tdBR\tdL\tdC\tdP5\tdP95\tdRGB\n')
        for g in games:
            meta, cap, assets, ap = new8.load(g)
            for k in range(per):
                seed = ap + 100 + k * 13; st = v.art_direct(cap, meta, seed, assets, pool={'band': 'average'}); res = {}; rects = {}
                for tag, (pf, wr) in dict(off=('mint', .5), on=(prof, wear)).items():
                    s2 = replace(st, profile=pf, wear=wr, labels=tuple(l for l in st.labels if l != 'rental') if pf != 'rental' else st.labels); im = v.render(cap, meta, seed, s2, assets).convert('RGB'); res[tag] = np.asarray(im); rects[tag] = list(v.LAYOUT.get('rects', [])); fam = v.LAYOUT.get('family') or st.family
                    im.resize((200, 300), Image.LANCZOS).save(os.path.join(tn, '%s_%d_%s.jpg' % (g, seed, tag)), quality=85)
                s = stats(res['off'], res['on']); q = rect_stats(res['off'], res['on'], rects['off']); fh.write('%s\t%d\t%s\t%.2f\t%.1f\t%s\t%s\n' % (g, seed, fam, q['cK'], q['dLm'], q['name'], '\t'.join('%.2f' % s[c] for c in ('dBR', 'dL', 'dC', 'dP5', 'dP95', 'dRGB')))); fh.flush(); print(g, seed, fam, ' '.join('%s=%.1f' % kv for kv in s.items()), flush=True)

if __name__ == '__main__': main()
