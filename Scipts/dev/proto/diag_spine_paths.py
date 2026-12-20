"""why does stack_line take/fail the path it takes on one logo? (owner 2026-12-15, logo-separation census)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, SC)
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo
sys.path.insert(0, os.path.dirname(HERE))
from logo_spine_sheet import logo_path


def diag(appid):
    p = logo_path(appid); raw = LG.load_logo(p) if p else None
    if raw is None: print(f"\n== {appid} no usable logo ({p})"); return
    lg = trim_logo(raw); a = np.asarray(lg.split()[3], np.float32) / 255; h, w = a.shape
    print(f"\n== {appid} {w}x{h} asp{w/h:.2f}")
    if h < 60: print(" small-h: stack_line None (h<60)"); return
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same'); lo, hi = int(.3 * h), int(.7 * h); cut = lo + int(np.argmin(prof[lo:hi]))
    up, dn = prof[:max(cut - 4, 1)].mean(), prof[cut + 4:].mean() if cut + 4 < h else 0.
    clear = not (min(up, dn) < .05 or prof[cut] > .62 * min(up, dn))
    print(f" gapcut={cut} ({cut/h:.2f}h) prof={prof[cut]:.3f} up={up:.3f} dn={dn:.3f} clear={clear}")
    if not clear:
        lo2, hi2 = int(.3 * h), int(.75 * h); jump = np.array([prof[min(i + 6, h - 1)] - prof[max(i - 6, 0)] for i in range(h)]); jcut = lo2 + int(np.argmax(jump[lo2:hi2]))
        bw_ = []
        for bx in ((0, 0, w, jcut), (0, jcut, w, h)):
            bb_ = lg.crop(bx).split()[3].point(lambda v: 255 if v > 24 else 0).getbbox(); bw_.append((bb_[2] - bb_[0]) if bb_ else 0)
        print(f" jumpcut={jcut} ({jcut/h:.2f}h) jump={jump[jcut]:.3f} widths={bw_} ratio={bw_[0]/max(bw_[1],1):.2f}")
    m_ = (a > .5).astype(np.uint8); n_, lab_, st_, _ = cv2.connectedComponentsWithStats(m_, 8)
    thru = []
    for i_ in range(1, n_):
        if st_[i_, 4] >= .01 * h * w and min(cut - st_[i_, 1], st_[i_, 1] + st_[i_, 3] - cut) > .25 * h: thru.append((i_, int(st_[i_, 4]), int(st_[i_, 1]), int(st_[i_, 3])))
    print(f" thru-cut big comps at gapcut: {thru[:4]}")
    cp = LG._cluster_parts(lg); print(f" _cluster_parts: {'2 parts ' + str([(q.width, q.height) for q in cp]) if cp else None}")
    if cp: print(f"  _stack_finish(cluster): {LG._stack_finish(cp, h)}")
    # what _stack_finish would say about the gapcut parts
    parts = []
    for box in ((0, 0, w, cut), (0, cut, w, h)):
        p_ = lg.crop(box); bb = p_.split()[3].point(lambda v: 255 if v > 24 else 0).getbbox(); parts.append(p_.crop(bb) if bb else None)
    if all(parts): print(f" gapcut parts: {[(q.width, q.height) for q in parts]} finish={LG._stack_finish(parts, h) is not None}")
    print(f" stack_line: {LG.stack_line(lg)}")


if __name__ == '__main__':
    for x in sys.argv[1:]: diag(x)
