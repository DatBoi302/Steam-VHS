"""Cut-out gate probe (read-only): for each ref55 capsule, what each stage of the 'clean character' gate measured and which test refused it.
Stage 1 (_find_subject): depth model (subject_depth ok: step >= .20, h >= .40, area >= .08) else U-2-Netp (q ok + mask_edge_ratio >= 1.75).
Stage 2 (_subject_gate): share .05-.60 (.66 depth), touches < 2 edges (bottom free for depth), comp >= .3, extent >= .45, title not on it, not a flat ground.
Also: what the optional BiRefNet model gives, through the same stage-2 gate. -> cutout_probe.json + thumbs (masks)"""
import os, sys, json
SC = r'D:\Code Projects\Steam Plugins\Artworks VHS Stylizer\Scipts'; sys.path.insert(0, SC); os.chdir(SC)
import numpy as np, cv2
import vhs_engine as v, ref55, bench, vhs_models as VM
import engine.subject as SJ
from engine.ad_factors import ArtworkProfile
from engine.focus import focus_reset
from engine.state import FOCUS
bench.offline(); OUT = os.path.dirname(os.path.abspath(__file__)); TH = os.path.join(OUT, 'cut_th'); os.makedirs(TH, exist_ok=True)

def gate_stats(fgA, dep_, titles):
    fr_ = float((fgA > .5).mean()); ys0, xs0 = np.nonzero(fgA > .5)
    if not len(ys0): return dict(share=0)
    touch = dict(left=bool(xs0.min() <= 2), top=bool(ys0.min() <= 2), right=bool(xs0.max() >= fgA.shape[1] - 3), bottom=bool(ys0.max() >= fgA.shape[0] - 3))
    nt = sum(touch[k] for k in ('left', 'top', 'right')) + (0 if dep_ else touch['bottom'])
    tm_ = np.zeros(fgA.shape, bool)
    for b_ in titles: tm_[max(0, int(b_[1])):int(b_[3]), max(0, int(b_[0])):int(b_[2])] = True
    ton_ = float(((fgA > .5) & tm_).sum()) / max(1., float((fgA > .5).sum()))
    return dict(share=round(fr_, 3), touch=[k for k, x in touch.items() if x], ntouch=nt, ext=round(float(ys0.max() - ys0.min()) / fgA.shape[0], 3), title_on=round(ton_, 3))

def fails(g, comp, dep_, flat, painted):
    out = []
    if not (.05 <= g.get('share', 0) <= (.66 if dep_ else .6)): out.append(f"share {g.get('share', 0):.2f}")
    if g.get('ntouch', 0) >= 2: out.append('touches ' + '+'.join(g['touch']))
    if comp < .3: out.append(f'solidity {comp:.2f}')
    if g.get('ext', 0) < .45: out.append(f"height {g.get('ext', 0):.2f}")
    if g.get('title_on', 0) > .025 and not painted: out.append('title on it')
    if flat: out.append('flat ground')
    return out

idx = bench.ref55_index(); rows = []
for k in sorted(idx):
    meta, cap, a = ref55.load(k, idx[k]); P = ArtworkProfile(cap, meta, a); art, bx = P.title_frame; rgb = np.asarray(art.convert('RGB'))
    r = dict(game=k, titles=len(bx))
    sa = VM.subject_alpha(rgb, [tuple(int(x) for x in b) for b in bx]); dm = VM.depth_map(rgb)
    sd = VM.subject_depth(rgb, dm, np.asarray(sa[0], np.float32) if sa is not None else None) if dm is not None else None
    r['depth'] = sd[2] if sd is not None else None
    r['sal'] = dict(sa[1], edge=round(SJ.mask_edge_ratio(rgb, sa[0]), 2)) if sa is not None else None
    # the render's own verdict (as ArtworkProfile.subject measures it)
    focus_reset(cap.convert('RGB'), art, a, bx); SJ._find_subject(art); g_ = SJ._subject_gate(art)
    r['by'] = FOCUS.get('fg_by') or ('saliency' if FOCUS.get('fg_main') is not None else None); r['ok'] = g_ is not None
    fm = FOCUS.get('fg_main'); dep_ = r['by'] in ('depth', 'hq')
    if fm is not None:
        g = gate_stats(fm, dep_, bx); r['gate'] = g; r['comp'] = round(float(FOCUS.get('fg_comp', 0)), 3)
        r['why'] = fails(g, FOCUS.get('fg_comp', 0), dep_, bool(FOCUS.get('flat_fg')), bool(FOCUS.get('art_clean')))
    else:
        w_ = []
        if sd is None: w_.append('depth: no figure')
        elif not sd[2]['ok']: w_.append('depth: ' + ', '.join(x for x, c in (((f"step {sd[2]['step']:.2f}"), sd[2]['step'] < .2), (f"h {sd[2]['h']:.2f}", sd[2]['h'] < .4), (f"area {sd[2]['area']:.2f}", sd[2]['area'] < .08)) if c))
        if sa is None: w_.append('saliency: none')
        elif not sa[1].get('ok'): w_.append('saliency: ' + str(sa[1].get('reason')))
        elif r['sal']['edge'] < 1.75: w_.append(f"saliency: soft edge {r['sal']['edge']:.2f}")
        r['why'] = w_
    chosen = fm if fm is not None else (sd[1] if sd is not None else (sa[0] if sa is not None else None))
    FOCUS.clear()
    # BiRefNet (optional model) through the same stage-2 gate
    hq = VM.cutout_hq(rgb)
    if hq is not None:
        hq2 = hq.copy()
        if sd is not None:
            for b_ in bx:
                x0_, y0_, x1_, y1_ = [int(v_) for v_ in b_[:4]]; y0_, x0_ = max(y0_ - 6, 0), max(x0_ - 6, 0); hq2[y0_:y1_ + 6, x0_:x1_ + 6] *= sd[0][y0_:y1_ + 6, x0_:x1_ + 6]
        g2 = gate_stats(hq2, True, bx); r['hq'] = g2; r['hq_why'] = fails(g2, .6, True, SJ._flat_ground(art, hq2 > .5, .72), False) if .04 <= float((hq > .5).mean()) <= .72 else [f'share {float((hq > .5).mean()):.2f} (model gate)']
    # thumb: capsule | chosen mask | BiRefNet mask
    def ov(m):
        im = (rgb * .35).astype(np.uint8).copy()
        if m is not None: mm = cv2.resize(m.astype(np.float32), (rgb.shape[1], rgb.shape[0])) > .5; im[mm] = rgb[mm]
        return cv2.resize(im, (200, 300), interpolation=cv2.INTER_AREA)
    th = np.concatenate([cv2.resize(rgb, (200, 300), interpolation=cv2.INTER_AREA), ov(chosen), ov(hq2 if hq is not None else None)], 1)
    cv2.imwrite(os.path.join(TH, k + '.jpg'), cv2.cvtColor(th, cv2.COLOR_RGB2BGR))
    rows.append(r); print(k, r['ok'], r.get('why'), flush=True)
json.dump(rows, open(os.path.join(OUT, 'cutout_probe.json'), 'w'), indent=1, default=str)
print('done', sum(r['ok'] for r in rows), '/', len(rows), 'pass')
