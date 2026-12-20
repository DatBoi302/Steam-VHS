import sys
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

def boxes_of(logo, parts_mask_fn):
    pass

for aid in [1222680, 282070, 2226800, 1806040, 636930, 1058370, 665360]:
    lg = LG.crisp(trim_logo(LG.load_logo(logo_path(aid))))
    cp = LG._cluster_parts(lg)
    print(aid, f'{lg.width}x{lg.height}', 'cluster:', [(q.width, q.height) for q in cp] if cp else None)
    # replicate cluster assignment to get boxes regardless of rejection
    arr = np.asarray(lg.convert('RGBA')); a = arr[...,3].astype(np.float32)/255; h, w = a.shape
    n, lab, st, cent = cv2.connectedComponentsWithStats((a > .5).astype(np.uint8), 8)
    if n < 2:
        print('  ncomp<2'); continue
    areas = st[1:,4].astype(float); cents = cent[1:,1]
    o = np.argsort(cents); cw = np.cumsum(areas[o]); cw /= cw[-1]
    c0, c1 = float(cents[o][np.searchsorted(cw, .1)]), float(cents[o][np.searchsorted(cw, .9)])
    top = None
    for _ in range(30):
        top = np.abs(cents - c0) <= np.abs(cents - c1)
        if not top.any() or top.all(): break
        nc0 = float((cents[top]*areas[top]).sum()/areas[top].sum()); nc1 = float((cents[~top]*areas[~top]).sum()/areas[~top].sum())
        if abs(nc0-c0) < .5 and abs(nc1-c1) < .5: c0, c1 = nc0, nc1; break
        c0, c1 = nc0, nc1
    if top is None or not top.any() or top.all():
        print('  cluster: empty side'); continue
    sep = abs(c1-c0)/h; share = areas[top].sum()/areas.sum()
    print(f'  sep={sep:.2f}h share={share:.2f} ncomp={n-1}')
    bb = []
    for sel in (top, ~top):
        m = np.isin(lab, np.where(sel)[0]+1); ys, xs = np.where(m)
        bb.append((int(ys.min()), int(ys.max())+1, int(xs.min()), int(xs.max())+1))
    (y0a,y1a,x0a,x1a),(y0b,y1b,x0b,x1b) = bb
    oy = max(0, min(y1a,y1b)-max(y0a,y0b)); ox = max(0, min(x1a,x1b)-max(x0a,x0b))
    inter = oy*ox; area_a = (y1a-y0a)*(x1a-x0a); area_b = (y1b-y0b)*(x1b-x0b)
    print(f'  boxes={bb} overlap/minarea={inter/min(area_a,area_b):.2f}')
