#!/usr/bin/env python3
"""Baked-title removal prototype (collector-tier / title-swap idea). The text DETECTOR's probability map (OpenCV dnn, no OCR) says which pixels are glyphs; those pixels (grown a few px for outlines / glow) are inpainted.
`remove_titles(rgb, boxes=None)` -> (rgb2, info)  info = dict(mask_frac, ring_std, plain: bool). `plain` = the surroundings are smooth enough that inpainting is believable; busy surroundings -> leave the title alone.
  python title_inpaint.py [--only IDS]    before/after sheet of the corpus -> Build/preview/title_inpaint.jpg"""
import os, sys, glob, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, cv2
from PIL import Image, ImageDraw
import vhs_scan as VS

def glyph_mask(rgb, boxes, grow=11):
    """pixels that belong to title text: detector probability map inside the (title-sized) boxes, grown to cover outlines / glow"""
    VS.text_boxes(rgb)                                                                                   # makes sure the net is loaded
    h, w = rgb.shape[:2]; size = (576, 864); x = ((cv2.resize(rgb, size).astype(np.float32) / 255 - VS._MEAN) / VS._STD).transpose(2, 0, 1)[None]; VS._txt.setInput(x.astype(np.float32)); o = cv2.resize(VS._txt.forward()[0, 0], (w, h))
    m = np.zeros((h, w), np.uint8)
    for x0, y0, x1, y1 in boxes: m[int(y0):int(y1) + 1, int(x0):int(x1) + 1] = (o[int(y0):int(y1) + 1, int(x0):int(x1) + 1] > .2).astype(np.uint8)
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow, grow))); return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((grow * 2, grow * 2), np.uint8))

def remove_titles(rgb, boxes=None, grow=11):
    boxes = VS.title_boxes(rgb) if boxes is None else boxes
    if not boxes: return rgb, dict(mask_frac=0., ring_std=0., plain=False)
    m = glyph_mask(rgb, boxes, grow); ring = cv2.dilate(m, np.ones((25, 25), np.uint8)) - cv2.dilate(m, np.ones((9, 9), np.uint8)); g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gx = cv2.Sobel(cv2.GaussianBlur(g, (0, 0), 1.2), cv2.CV_32F, 1, 0); gy = cv2.Sobel(cv2.GaussianBlur(g, (0, 0), 1.2), cv2.CV_32F, 0, 1); en = np.hypot(gx, gy)
    rs = float(en[ring > 0].mean()) if (ring > 0).any() else 99.                                         # edge energy of the surroundings
    out = cv2.inpaint(rgb, m * 255, 6, cv2.INPAINT_TELEA)
    return out, dict(mask_frac=float(m.mean()), ring_std=rs, plain=rs < 14 and float(m.mean()) < .12)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*', type=int); a = ap.parse_args(); root = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus', 'capsules'))
    ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(root, '*.jpg')))
    if a.only: ids = [i for i in ids if i in a.only]
    tiles = []
    for i in ids:
        im = Image.open(os.path.join(root, f'{i}.jpg')).convert('RGB').resize((600, 900)); rgb = np.asarray(im); out, info = remove_titles(rgb); print(i, {k: round(v, 3) if isinstance(v, float) else v for k, v in info.items()})
        for t, lab in ((im, 'before'), (Image.fromarray(out), 'after plain' if info['plain'] else 'after BUSY')):
            c = t.resize((240, 360)); ImageDraw.Draw(c).text((4, 346), f'{i} {lab} e={info["ring_std"]:.0f}', fill=(255, 255, 0)); tiles.append(c)
    cols = 8; rows = -(-len(tiles) // cols); S = Image.new('RGB', (cols * 244, rows * 364), (20, 20, 20))
    for k, t in enumerate(tiles): S.paste(t, ((k % cols) * 244, (k // cols) * 364))
    out_p = os.path.join(HERE, '..', 'Build', 'preview', 'title_inpaint.jpg'); os.makedirs(os.path.dirname(out_p), exist_ok=True); S.save(out_p, quality=86); print(out_p)
if __name__ == '__main__': main()
