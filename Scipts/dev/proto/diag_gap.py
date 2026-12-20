"""_gap_parts sub-part sizes for census parts: when does the recursive split help (Hunt/STALKER) vs garble (TWoM)?"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, SC); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

def cuts(logo):
    a = np.asarray(logo.split()[3], np.float32) / 255; h, w = a.shape
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same')
    lo, hi = int(.3 * h), int(.7 * h); gap = lo + int(np.argmin(prof[lo:hi]))
    lo2, hi2 = int(.3 * h), int(.75 * h); jump = np.array([prof[min(i + 6, h - 1)] - prof[max(i - 6, 0)] for i in range(h)])
    return gap, lo2 + int(np.argmax(jump[lo2:hi2]))

def part_boxes(logo, cut):
    """source-space bboxes of _cut_parts sides"""
    arr = np.asarray(logo.convert('RGBA')); m8 = (arr[..., 3] > 128).astype(np.uint8)
    n, lab, st, cent = cv2.connectedComponentsWithStats(m8, 8)
    out = []
    for sel in (cent[1:, 1] < cut, cent[1:, 1] >= cut):
        m = np.isin(lab, np.where(sel)[0] + 1); ys, xs = np.where(m)
        out.append((int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1) if len(ys) else None)
    return out

for aid in [1286350, 665360, 3240220, 744900, 1058370, 636930]:
    lg = LG.crisp(trim_logo(LG.load_logo(logo_path(aid))))
    gap, jmp = cuts(lg)
    for nm, cut in [('gap', gap), ('jmp', jmp)]:
        parts = LG._cut_parts(lg, cut)
        if not parts: print(aid, nm, 'no parts'); continue
        boxes = part_boxes(lg, cut)
        print(f"{aid} {nm}cut={cut} parts={[(p.width, p.height) for p in parts]} srcboxes={boxes}")
        for i, p in enumerate(parts):
            gp = LG._gap_parts(p)
            print(f"   part{i} {p.width}x{p.height} gap_split={[(q.width, q.height) for q in gp] if gp else None}")
