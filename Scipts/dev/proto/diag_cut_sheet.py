"""candidate splits for stub/garble census cases: source | _cut_parts(gapcut) | _cut_parts(jumpcut) | cluster, each finished + fit_spine(spine size) + spine_ready on cream. Look sheet."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

IDS = [3240220, 744900, 665360, 1058370, 636930, 282070, 1286350, 530700]
CW, CH = 300, 300
try: font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 13)
except Exception: font = ImageFont.load_default()

def cuts(logo):
    a = np.asarray(logo.split()[3], np.float32) / 255; h, w = a.shape
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same')
    lo, hi = int(.3 * h), int(.7 * h); gap = lo + int(np.argmin(prof[lo:hi]))
    lo2, hi2 = int(.3 * h), int(.75 * h); jump = np.array([prof[min(i + 6, h - 1)] - prof[max(i - 6, 0)] for i in range(h)])
    jmp = lo2 + int(np.argmax(jump[lo2:hi2]))
    return gap, jmp

def spine_png(line):
    if line is None: return None
    # scale+rotate like fit_spine's rot path (fit_spine on the line itself would re-cut)
    s = min(520 / line.width, 91 / line.height)
    sl = line.resize((max(1, round(line.width * s)), max(1, round(line.height * s))), Image.LANCZOS).rotate(-90, expand=True)
    return LG.spine_ready(sl, .9, (30, 26, 24), ground=(240, 234, 216))

rows = len(IDS)
sheet = Image.new('RGB', (4 * CW + 3 * 96, rows * (CH + 18)), (240, 234, 216))
d = ImageDraw.Draw(sheet)
for i, aid in enumerate(IDS):
    lg0 = trim_logo(LG.load_logo(logo_path(aid))); lg = LG.crisp(lg0)
    gap, jmp = cuts(lg); h = lg.height
    cands = [('src', lg0), (f'gap{gap}', LG._cut_parts(lg, gap)), (f'jmp{jmp}', LG._cut_parts(lg, jmp)), ('clust', LG._cluster_parts(lg))]
    y = i * (CH + 18)
    d.text((4, y + 2), f"{aid} {lg.width}x{lg.height} gap={gap} jmp={jmp}", font=font, fill=(20, 20, 20))
    x = 0
    for name, cand in cands:
        t = lg0.copy() if name == 'src' else cand
        if t is None:
            d.text((x + 6, y + 30), f"{name}: None", font=font, fill=(160, 30, 30))
        else:
            fin = t if name == 'src' else LG._finish(t, h)
            show = fin if fin is not None else t
            th = show.copy(); th.thumbnail((CW - 8, CH - 24))
            sheet.paste(th, (x + (CW - th.width) // 2, y + 20), th)
            d.text((x + 6, y + CH - 14), f"{name} {show.width}x{show.height} fin={fin is not None}", font=font, fill=(20, 20, 20))
        x += CW
    # spine results strip at far right: three mini columns
    for j, (name, cand) in enumerate(cands[1:]):
        fin = LG._finish(cand, h) if cand is not None else None
        if fin is None: continue
        sp = spine_png(fin)
        th = sp.copy(); th.thumbnail((90, CH - 24))
        sheet.paste(th, (4 * CW + j * 96 + (90 - th.width) // 2, y + 20), th)
out = os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'cut_candidates.png')
sheet.save(out); print(out, sheet.size)
