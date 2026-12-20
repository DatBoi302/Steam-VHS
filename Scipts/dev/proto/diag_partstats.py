import sys
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

orig = LG._stack_finish
def spy(parts, h):
    print(f'  LOGO_H={h}')
    for q in parts:
        a = np.asarray(q.convert('RGBA'), np.float32)
        m = a[..., 3] > 128
        fill = m.mean()
        lum = (a[...,:3] * np.array([.2126,.7152,.0722], np.float32)).sum(2)
        dl = lum[m].mean()/255 if m.any() else 0
        dist = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5)
        stroke = 2 * dist[m].mean() if m.any() else 0
        n, lab, st, cent = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        print(f'   part {q.width}x{q.height} fill={fill:.2f} domlum={dl:.2f} stroke={stroke:.1f}px ncomp={n-1}')
    return orig(parts, h)
LG._stack_finish = spy

for aid, name in [(2427410,'STALKER'), (594650,'Hunt'), (1222680,'NFS'), (495420,'SoD2'), (3240220,'GTA'), (813780,'AoE'), (534380,'DL2')]:
    lg = LG.crisp(trim_logo(LG.load_logo(logo_path(aid))))
    print(aid, name, f'{lg.width}x{lg.height}')
    ln = LG.stack_line(lg)
    print('   ->', (ln.width, ln.height) if ln else None)
