"""Dev tool: turn the real scanned worn sleeve plates (Docs/Examples/Wear-References/PSD-Extracted) into small wear masks the engine ships in Resources/wear/.
Output: plate_a.png / plate_b.png (8-bit L, 600x900): wear = how much the scanned black card shows white (fray, scratches, scuffs), 0 inside untouched ink.
The plate is squashed to the cover face so its real edge fray lands on the cover edges. Run once; commit the PNGs, not the 2000 px plates.   python Scipts/make_wear_plates.py"""
import os, numpy as np, cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'Docs', 'Examples', 'Wear-References', 'PSD-Extracted')
DST = os.path.join(ROOT, 'Resources', 'wear'); os.makedirs(DST, exist_ok=True)
for name, f in [('plate_a', 'cover_Front_Side_COVER__front_side.png'), ('plate_b', 'cover_Back_Side_COVER__back_side.png')]:
    im = Image.open(os.path.join(SRC, f)).convert('RGBA'); a = np.asarray(im.split()[3], np.float32) / 255; g = np.asarray(im.convert('L'), np.float32)
    base = cv2.GaussianBlur(g, (0, 0), 40); wear = np.clip((g - base - 18) / 90, 0, 1)                       # light specks / lines above the local dark base
    er = cv2.erode((a > .5).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32); wear *= er        # no wear outside the sleeve (the notch alpha edge is not wear)
    ys, xs = np.where(a > .5); wear = wear[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    w = cv2.resize(wear, (600, 900), interpolation=cv2.INTER_AREA); w = np.clip(w * 2.2, 0, 1)                  # area average keeps the hairlines as soft grey, boosted back
    # the die-cut tape notch and its big fray flares (rows ~292-644 on the notch side) are not wear for an arbitrary cover, but zeroing them left an abrupt gap in the edge wear (owner R2). Refill the whole zone with ordinary edge wear from clean stretches of the same edge, feathered
    cs = slice(548, 600) if name == 'plate_a' else slice(0, 52); Z0, Z1 = 292, 644; fill = np.concatenate([w[650:890, cs], w[40:40 + (Z1 - Z0 - 240), cs][::-1]], 0)
    ramp = np.clip(np.minimum(np.arange(Z1 - Z0), np.arange(Z1 - Z0)[::-1]) / 16., 0, 1)[:, None]; w[Z0:Z1, cs] = np.maximum(w[Z0:Z1, cs] * 0, fill * ramp)
    Image.fromarray((w * 255).astype(np.uint8), 'L').save(os.path.join(DST, name + '.png'), optimize=True); print(name, w.mean(), w.max())
