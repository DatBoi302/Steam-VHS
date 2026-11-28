"""Film / sun-fade finish: apply_film and the FADE_* tunables.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from engine.base import W, H, yy, xx
from engine.draw import blur

def apply_film(out, n, seed, k=1.):
    """shrink-wrap over a never-opened copy. It is sold by its corners (tight, crinkled heat-shrink folds), the ridged heat-seal seam and a window-light glimmer (a broad sheen plus a narrow bright streak with star glints); the face stays almost clean: a few faint, short wrinkles at the edges only"""
    r = np.random.default_rng(seed + 977); sp = np.zeros((H, W), np.float32); sh = np.zeros((H, W), np.float32); ang = np.deg2rad(r.uniform(52, 70)); ca, sa = np.cos(ang), np.sin(ang)
    patch = .6 + .4 * n.lf(6, 96); proj = xx * ca + yy * sa; dmax = W * ca + H * sa
    sp += .11 * np.exp(-((proj - r.uniform(.25, .6) * dmax) / r.uniform(110, 170)) ** 2) * patch                       # broad sheen
    c1 = r.uniform(.3, .75) * dmax; w1 = r.uniform(9, 15); sp += .20 * np.exp(-((proj - c1) / w1) ** 2) * patch; sp += .09 * np.exp(-((proj - c1 - r.uniform(26, 40)) / (w1 * .55)) ** 2) * patch      # the glimmer streak + a thin echo
    for _ in range(int(r.integers(2, 4))):                                                                           # star glints sitting on the streak
        t_ = r.uniform(-500, 500); gx, gy = c1 * ca - t_ * sa, c1 * sa + t_ * ca
        if 12 < gx < W - 12 and 12 < gy < H - 12: ln_ = int(r.uniform(10, 22)); cv2.line(sp, (int(gx) - ln_, int(gy)), (int(gx) + ln_, int(gy)), .55, 1, cv2.LINE_AA); cv2.line(sp, (int(gx), int(gy) - ln_), (int(gx), int(gy) + ln_), .55, 1, cv2.LINE_AA)
    def wrinkle(x, y, th, ln, bend, a_=1.):
        pts = []; cx, cy = x, y
        for i in range(10): pts.append((cx, cy)); th += bend * r.normal(0, .12); cx += np.cos(th) * ln / 10; cy += np.sin(th) * ln / 10
        P = np.array(pts, np.int32).reshape(-1, 1, 2); cv2.polylines(sp, [P], False, float(r.uniform(.5, .8) * a_), 1, cv2.LINE_AA); cv2.polylines(sh, [P + np.array([[[2, 1]]], np.int32)], False, float(r.uniform(.45, .75) * a_), 1, cv2.LINE_AA)
    for _ in range(int(r.integers(3, 6))):                                                                           # a few faint, SHORT wrinkles, only at the very edges, running inward
        e = int(r.integers(0, 4)); x = r.uniform(0, W) if e < 2 else (r.uniform(0, 14) if e == 2 else W - r.uniform(0, 14)); y = (r.uniform(0, 14) if e == 0 else H - r.uniform(0, 14)) if e < 2 else r.uniform(0, H)
        th = np.arctan2((H / 2 - y), (W / 2 - x)) + r.normal(0, .3); wrinkle(x, y, th, r.uniform(22, 60), .8, .32)
    rl = np.zeros((H, W), np.float32)                                                                                # ridge layer: every crease also refracts the print beneath it
    def ridge(P, al, th_=2):
        pt_ = P.reshape(-1, 2); mg = th_ + 10; x0_, x1_ = max(int(pt_[:, 0].min()) - mg, 0), min(int(pt_[:, 0].max()) + mg + 1, W); y0_, y1_ = max(int(pt_[:, 1].min()) - mg, 0), min(int(pt_[:, 1].max()) + mg + 1, H)      # one crease only touches its own bounding box (+ the blur reach): work on that, not on the whole frame (280 full-frame passes per film was the render's biggest cost)
        if x1_ <= x0_ or y1_ <= y0_: return
        lyr = np.zeros((y1_ - y0_, x1_ - x0_), np.float32); cv2.polylines(lyr, [P - np.array([[[x0_, y0_]]], np.int32)], False, 1., th_, cv2.LINE_AA); np.maximum(rl[y0_:y1_, x0_:x1_], lyr * al, out=rl[y0_:y1_, x0_:x1_])
        sp[y0_:y1_, x0_:x1_] += al * .26 * blur(np.roll(lyr, -1, 0), .9); sh[y0_:y1_, x0_:x1_] += al * 1.0 * blur(np.roll(np.roll(lyr, 2, 0), 2, 1), 1.1)
    for cx_, cy_, sx_, sy_ in ((0, 0, 1, 1), (W - 1, 0, -1, 1), (0, H - 1, 1, -1), (W - 1, H - 1, -1, -1)):          # the corners are where a shrink-wrap shows: the film is pinched into a fan of narrow, ragged pleats that run in from the tip, plus a flat heat-fused ear
        R = r.uniform(34, 62); base = np.arctan2(sy_, sx_); npl = int(r.integers(5, 8))
        for i in range(npl):                                                                                         # a few broad soft pleats fanning off the tip (not a web: short, curved, nearly parallel)
            f = i / (npl - 1); th = base + (f - .5) * np.deg2rad(r.uniform(70, 100)) + r.normal(0, .05); ln = R * (1 - .45 * abs(f - .5) * 2) * r.uniform(.6, 1.); o = r.uniform(6, 30)
            x, y = cx_ + sx_ * (o if f < .5 else 4), cy_ + sy_ * (o if f >= .5 else 4); pts = []
            for j in range(10): pts.append((x, y)); th += r.normal(0, .05); x += np.cos(th) * ln / 9; y += np.sin(th) * ln / 9
            ridge(np.array(pts, np.int32).reshape(-1, 1, 2), r.uniform(.35, .65), int(r.integers(2, 4)))
        e1 = r.uniform(26, 40); tri = np.array([[cx_, cy_], [cx_ + sx_ * e1, cy_], [cx_, cy_ + sy_ * e1 * r.uniform(.8, 1.2)]], np.int32); tm = np.zeros((H, W), np.float32); cv2.fillConvexPoly(tm, tri, 1., cv2.LINE_AA)     # the flat heat-fused ear: a slightly milky triangle with a crisp fold edge
        sp += .045 * tm; cv2.line(sp, tuple(int(v_) for v_ in tri[1]), tuple(int(v_) for v_ in tri[2]), .2, 1, cv2.LINE_AA); sh += .25 * blur(np.roll(np.roll(tm, sy_ * 2, 0), sx_ * 2, 1) * (1 - tm), 1.2)
    mode = str(r.choice(['classic', 'rising', 'mixed', 'dusty'], p=[.22, .34, .30, .14]))                                  # roadmap V2 (Disco Elysium PS3 ref): the film RISES from a corner - a dense field of long, straight, hair-thin diagonal creases that catch the light, thickest at the source corner and thinning out across the picture. classic = the old tight pleats only; rising = the new field; mixed = both, lighter; dusty = a sparse field + milky haze + dust
    if mode != 'classic':
        corners_ = [(0, 0, 1, 1), (W - 1, 0, -1, 1), (0, H - 1, 1, -1), (W - 1, H - 1, -1, -1)]; src = [corners_[int(r.integers(0, 4))]]
        if mode == 'rising' and r.random() < .4: src.append(corners_[int(r.integers(0, 4))])
        dens_ = np.zeros((H, W), np.float32); ang_main = None
        def ribbon(x0, y0, th, ln, w, al, bend=.035):
            """one fold of the film seen as a LIGHT BAND (Disco Elysium ref v2): a soft-edged ribbon of variable width with a brighter core, tapering at both ends and fading unevenly along its length, a hair-thin fold shadow on its lower-right edge; it also bends the print under it a little. (v1 drew 1 px hairlines: they read as scratches)"""
            pts = [(x0, y0)]; cx2, cy2, t_ = x0, y0, th; m_ = 6
            for j in range(m_): t_ += r.normal(0, bend); cx2 += np.cos(t_) * ln / m_; cy2 += np.sin(t_) * ln / m_; pts.append((cx2, cy2))
            P_ = np.array(pts, np.float32); mg = int(w * 2.4 + 8); xa, xb = max(int(P_[:, 0].min()) - mg, 0), min(int(P_[:, 0].max()) + mg + 1, W); ya, yb = max(int(P_[:, 1].min()) - mg, 0), min(int(P_[:, 1].max()) + mg + 1, H)
            if xb <= xa or yb <= ya: return
            wide = np.zeros((yb - ya, xb - xa), np.float32); core = np.zeros_like(wide)
            for j in range(m_):
                tp = float(np.sin(np.pi * (j + .5) / m_)) ** .6; a_j = tp * (.55 + .45 * r.random()); p0 = (int(P_[j, 0] - xa), int(P_[j, 1] - ya)); p1 = (int(P_[j + 1, 0] - xa), int(P_[j + 1, 1] - ya))
                cv2.line(wide, p0, p1, float(a_j), max(1, int(round(w * tp ** .5))), cv2.LINE_AA); cv2.line(core, p0, p1, float(a_j), max(1, int(round(w * .28 * tp))), cv2.LINE_AA)
            wide = cv2.GaussianBlur(wide, (0, 0), max(.8, w * .4)); core = cv2.GaussianBlur(core, (0, 0), .85)
            sp[ya:yb, xa:xb] += (.62 * wide + .38 * core) * al; sh[ya:yb, xa:xb] += np.roll(np.roll(core, 2, 0), 2, 1) * al * .55 + np.roll(np.roll(wide, 3, 0), 3, 1) * al * .10
            np.maximum(rl[ya:yb, xa:xb], core * al * .5, out=rl[ya:yb, xa:xb])
        def bundle(x0, y0, th, d0, nb, wmax):
            """a few parallel folds side by side: widths mostly thin with the odd broad one, uneven gaps (the film is flat facets between fold lines)"""
            nx_, ny_ = -np.sin(th), np.cos(th); off = 0.
            for _ in range(nb):
                off += r.exponential(9.) + 2.; w = float(np.exp(r.uniform(np.log(2.), np.log(wmax)))); ln = r.uniform(70, 300) * (.5 + .8 * d0); sh_ = r.uniform(-.2, .2) * ln
                ribbon(x0 + nx_ * off + np.cos(th) * sh_, y0 + ny_ * off + np.sin(th) * sh_, th + r.normal(0, .018), ln, w, r.uniform(.16, .52) * (.4 + .6 * d0))
        for cx_, cy_, sx_, sy_ in src:                                                                                  # the folds are tension lines round the corner: they run PERPENDICULAR to the corner's diagonal (Disco Elysium: '/' at the bottom right, backslash at the top right), parallel to each other, densest at the tip
            Lf = r.uniform(210, 400); dm = np.exp(-np.hypot(xx - cx_, yy - cy_) / Lf); dens_ = np.maximum(dens_, dm); ang0 = np.arctan2(sy_, sx_) + np.pi / 2 + r.normal(0, .12); ang_main = ang0 if ang_main is None else ang_main
            nbund = int({'rising': r.uniform(9, 14), 'mixed': r.uniform(5, 8), 'dusty': r.uniform(2, 4)}[mode] * (.7 + .3 * k)); tries = 0
            while nbund > 0 and tries < 800:
                tries += 1; x0_, y0_ = r.uniform(0, W), r.uniform(0, H); d0 = float(dm[int(y0_), int(x0_)])
                if r.random() > d0 * .95 + .03: continue
                nbund -= 1; bundle(x0_, y0_, ang0 + r.normal(0, .04), d0, int(r.integers(2, 7)), 20 if mode != 'dusty' else 12)
            for _ in range(int(r.integers(5, 9))):                                                                      # the pinched tip: a fan of longer, brighter folds right at the corner where the film rises off the box
                x0_, y0_ = cx_ + sx_ * r.uniform(2, 120), cy_ + sy_ * r.uniform(2, 120); ribbon(x0_, y0_, ang0 + r.normal(0, .14), r.uniform(90, 260), float(np.exp(r.uniform(np.log(2.5), np.log(14)))), r.uniform(.3, .7))
            if mode == 'rising' and r.random() < .6:                                                                    # one or two broad flat facets: wide, faint, soft-edged panels of the film catching the window
                for _ in range(int(r.integers(1, 3))):
                    x0_, y0_ = r.uniform(0, W), r.uniform(0, H); ribbon(x0_, y0_, ang0 + r.normal(0, .05), r.uniform(220, 480), r.uniform(28, 60), r.uniform(.07, .14) * float(dm[int(y0_), int(x0_)] + .4))
        if ang_main is not None:                                                                                        # brushed streaks: the film's fine, soft, parallel grain along the fold direction, strongest where the folds are dense
            D2 = int(np.hypot(W, H) / 2) + 8; nz = r.standard_normal((D2, D2)).astype(np.float32); nz = cv2.GaussianBlur(nz, (0, 0), sigmaX=r.uniform(14, 26), sigmaY=r.uniform(.8, 1.5)); nz /= float(nz.std()) + 1e-6
            rot_ = cv2.warpAffine(nz, cv2.getRotationMatrix2D((D2 / 2, D2 / 2), -float(np.degrees(ang_main)), 1.), (D2, D2), flags=cv2.INTER_LINEAR); ox_, oy_ = (D2 - W // 2) // 2, (D2 - H // 2) // 2
            stk = cv2.resize(rot_[oy_:oy_ + H // 2, ox_:ox_ + W // 2], (W, H), interpolation=cv2.INTER_LINEAR); sp += np.clip(stk - .55, 0, None) * .05 * dens_ * (1. if mode != 'dusty' else .6); sh += np.clip(-stk - .9, 0, None) * .03 * dens_
        sp += dens_ * (.075 if mode == 'dusty' else .03) * (.6 + .4 * n.lf(5, 931))                                      # a milky haze where the film lies in tight folds
    for e in range(4):                                                                                               # tiny edge crinkles: the film puckers where it folds over the box edge (short ticks across the edge, in clusters)
        for _ in range(int(r.integers(2, 4))):
            c0 = r.uniform(.08, .92) * (W if e < 2 else H); span = r.uniform(50, 150); step = r.uniform(2.2, 4.2); t = c0
            while t < c0 + span:
                l_ = r.uniform(4, 11) * (.5 + .5 * np.sin((t - c0) / span * np.pi)); t += step * r.uniform(.6, 1.5); o = r.uniform(0, 3); a_ = r.uniform(.1, .26) * (.4 + .6 * np.sin((t - c0) / span * np.pi))
                if e == 0: p0, p1 = (t, o), (t + r.normal(0, 1.5), o + l_)
                elif e == 1: p0, p1 = (t, H - 1 - o), (t + r.normal(0, 1.5), H - 1 - o - l_)
                elif e == 2: p0, p1 = (o, t), (o + l_, t + r.normal(0, 1.5))
                else: p0, p1 = (W - 1 - o, t), (W - 1 - o - l_, t + r.normal(0, 1.5))
                if not (0 <= p0[0] < W and 0 <= p0[1] < H): continue
                ridge(np.array([p0, p1], np.int32).reshape(-1, 1, 2), a_, 1)
    if r.random() < .5: band = (xx > W - 15) & (xx < W - 4); sp += band * .16 * (.5 + .5 * np.sin(yy * 1.9)); sh += band * .24 * (xx > W - 6)         # heat-seal seam (open end of the film)
    else: band = (yy < 14) & (yy > 4); sp += band * .16 * (.5 + .5 * np.sin(xx * 1.9)); sh += band * .24 * (yy < 6)
    rb_ = blur(rl, 1.4); gy_, gx_ = np.gradient(rb_); out = cv2.remap(np.ascontiguousarray(out, np.float32), (xx - 20 * k * gx_).astype(np.float32), (yy - 20 * k * gy_).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)       # the creases bend the print beneath them (refraction)
    sp = blur(sp, .6) + (n.hf(95, .5) > .995) * .3 * (.5 + .5 * n.hf(97, .5)); sh = blur(sh, .6)                      # + a little dust
    return np.clip(out * (1 - .26 * np.clip(sh, 0, 1)[..., None] * k) * (1 - .02 * k) + 255 * np.clip(sp, 0, 1)[..., None] * k + 5 * k, 0, 255)

FADE_LIFT = np.array([.40, .37, .33], np.float32); FADE_WARM = np.array([.09, .02, -.25], np.float32)      # lift: pale, only mildly warm (a faded black is a warm grey, not brown); drift: a uniform warm cast on every ink
FADE_BASE, FADE_SLOPE, FADE_KEEP = .50, .22, .50     # sun-fade field: base + a gentle slope towards the spine (no step), and how much detail (lettering, picture) shields from it
FADE_COOL_KEEP = .8      # how much of the warm drift a cool (blue > red) ink is spared, 0..1

def composite_over_film(out, lay):
    """an RGBA sticker layer (output size) laid on top of the shrink-wrap: it casts a short soft shadow on the plastic and keeps no glare of its own"""
    a = np.asarray(lay.split()[3], np.float32) / 255; rgb = np.asarray(lay.convert('RGB'), np.float32); shd = blur(np.roll(np.roll(a, 5, 0), 3, 1), 3.2) * .5
    out = out * (1 - shd[..., None]); return out * (1 - a[..., None]) + rgb * a[..., None]
