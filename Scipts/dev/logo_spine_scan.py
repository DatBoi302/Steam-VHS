"""Logo spine-separation census (owner 2026-12-15): classify every logo in the Steam librarycache by which `fit_spine`/`stack_line` path the ENGINE takes on it (crisp -> trim -> fit_spine), so complex lockups (stacked / overlapping / emblem) can be sampled per path and rendered frostlabel-pinned for the critique loop.

    python Scipts/dev/logo_spine_scan.py [--out Review/live/logo_scan/logos.csv]

Paths: wide (>=2.7) / headline (1.9-2.7, TITLE_WORDS=1 upper bound) / clear-gap / jump / cluster
(the 2026-12-15 NFS Heat fallback) / stack-fail (no break-apart: turned whole, or upright+force-rot on
frostlabel) — plus *-rej where stack_line's later guards reject the cut. `spine_rot`/`spine_h`/`spine_w`
are the frostlabel slot (length 520, thick 91, force_rot=True); `bands` counts ink row-bands (complexity).
"""
import os, sys, csv, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC)
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo


def steam_dir():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: return winreg.QueryValueEx(k, 'SteamPath')[0].replace('/', os.sep)
    except Exception: return r'C:\Program Files (x86)\Steam'


def bands_of(a):
    prof = (a > .35).mean(1); on = prof > .012; bands = []; y = 0; h = len(prof)
    while y < h:
        if on[y]:
            y1 = y
            while y1 < h and on[y1]: y1 += 1
            bands.append([y, y1]); y = y1
        else: y += 1
    mg = []
    for b in bands:
        if mg and b[0] - mg[-1][1] < 4: mg[-1][1] = b[1]
        else: mg.append(b)
    return [b for b in mg if b[1] - b[0] >= 5]


def classify(logo):
    """mirror of stack_line's cut choice, labelled; verified against the real stack_line() result by the caller"""
    a = np.asarray(logo.split()[3], np.float32) / 255; h, w = a.shape
    if h < 60: return 'small-h'
    if w / h >= 2.7: return 'wide'
    if w / h >= 1.9:
        LG.TITLE_WORDS = 1
        hl = LG.headline(logo)
        return 'headline' if (hl is not None and hl.width / hl.height >= 2.4) else 'wide'
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same'); lo, hi = int(.3 * h), int(.7 * h); cut = lo + int(np.argmin(prof[lo:hi]))
    up, dn = prof[:max(cut - 4, 1)].mean(), prof[cut + 4:].mean() if cut + 4 < h else 0.
    if not (min(up, dn) < .05 or prof[cut] > .62 * min(up, dn)): return 'clear-gap'
    lo2, hi2 = int(.3 * h), int(.75 * h); jump = np.array([prof[min(i + 6, h - 1)] - prof[max(i - 6, 0)] for i in range(h)]); cut = lo2 + int(np.argmax(jump[lo2:hi2]))
    if jump[cut] < .14: return 'cluster' if LG._cluster_parts(logo) else 'stack-fail'
    bw_ = []
    for bx in ((0, 0, w, cut), (0, cut, w, h)):
        bb_ = logo.crop(bx).split()[3].point(lambda v: 255 if v > 24 else 0).getbbox(); bw_.append((bb_[2] - bb_[0]) if bb_ else 0)
    if min(bw_) < 1 or bw_[0] / bw_[1] > .66 or cut < .25 * h or h - cut < .25 * h:
        return 'cluster' if LG._cluster_parts(logo) else 'stack-fail'
    return 'jump'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'logos.csv')); a = ap.parse_args()
    lc = os.path.join(steam_dir(), 'appcache', 'librarycache'); rows = []
    for appid in sorted(d for d in os.listdir(lc) if d.isdigit()):
        for dp, _, fs in os.walk(os.path.join(lc, appid)):
            if 'logo.png' not in fs: continue
            p = os.path.join(dp, 'logo.png')
            try:
                lg = LG.load_logo(p)
                if lg is None: rows.append(dict(appid=appid, path='unusable', note='load_logo None')); continue
                lg = trim_logo(lg); asp = lg.width / lg.height
                path = classify(lg)
                stacked = LG.stack_line(lg) if lg.height >= 60 and asp < 1.9 else None
                if path in ('clear-gap', 'jump', 'cluster') and stacked is None: path += '-rej'
                if path == 'cluster' and stacked is None: path = 'stack-fail'
                sl, rot = LG.fit_spine(LG.crisp(lg), 520, 91, force_rot=True)
                arr = np.asarray(lg.split()[3], np.float32) / 255
                n_, _, _, _ = cv2.connectedComponentsWithStats((arr > .5).astype(np.uint8), 8)
                rows.append(dict(appid=appid, path=path, w=lg.width, h=lg.height, aspect=round(asp, 2), bands=len(bands_of(arr)),
                                 comps=int(n_ - 1), spine_rot=int(rot), spine_w=sl.width, spine_h=sl.height, has_cap=int(os.path.exists(os.path.join(dp, 'library_600x900.jpg')))))
            except Exception as e:
                rows.append(dict(appid=appid, path='error', note=str(e)[:80]))
            break
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w', newline='') as f:
        wcsv = csv.DictWriter(f, fieldnames=['appid', 'path', 'w', 'h', 'aspect', 'bands', 'comps', 'spine_rot', 'spine_w', 'spine_h', 'has_cap', 'note']); wcsv.writeheader()
        for r in rows: wcsv.writerow({k: r.get(k, '') for k in wcsv.fieldnames})
    from collections import Counter
    print('total', len(rows)); print(Counter(r['path'] for r in rows))
    for pth in ('clear-gap', 'jump', 'cluster', 'stack-fail', 'headline', 'small-h'):
        ex = [r for r in rows if r['path'] == pth]
        ex.sort(key=lambda r: (r.get('bands') or 0, r.get('comps') or 0), reverse=True)
        print(f"\n{pth} ({len(ex)}): top-complex:", [(r['appid'], r.get('aspect'), r.get('bands'), r.get('comps'), r.get('spine_h')) for r in ex[:14]])
    print('\nwrote', a.out)


if __name__ == '__main__': main()
