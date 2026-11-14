"""Build a worn-VHS-box overlay for Steam Grunge Editor (600x900 capsule).
Outputs: layered .sgeproj template, two flat PNG overlays, preview composites.
Geometry matches the editor's own VHS guide: spine 0..120, artwork 120..600.
"""
import json, os, sys, zipfile, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H = 600, 900
SPINE_X = 120          # art starts here (editor guide)
SPINE_SOLID = 116      # opaque spine fill
UP = "/mnt/user-data/uploads/"
OUT = "/mnt/user-data/outputs/vhs-overlay/"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(302)
FONT = UP + "Steelfish_Bd.otf"
PF = "C:\\Program Files\\Steam Grunge Editor\\_internal\\app\\assets\\textures\\"


# ---------- helpers ----------
def lowfreq(scale, seed=None, shape=(H, W)):
    r = np.random.default_rng(seed) if seed is not None else rng
    h, w = shape
    small = r.random((max(2, h // scale + 2), max(2, w // scale + 2))).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    a = np.asarray(im, dtype=np.float32) / 255.0
    return (a - a.min()) / (a.max() - a.min() + 1e-6)


def fbm(seed):
    return (0.5 * lowfreq(90, seed) + 0.3 * lowfreq(30, seed + 1) + 0.2 * lowfreq(10, seed + 2))


def to_img(rgb, alpha):
    """rgb: (3,) or HxWx3 uint8-ish; alpha: HxW float 0..1 -> RGBA image."""
    a = np.clip(alpha, 0, 1)
    if np.ndim(rgb) == 1:
        full = np.zeros((H, W, 3), np.float32)
        full[:] = rgb
    else:
        full = rgb.astype(np.float32)
    out = np.dstack([full, a * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def edge_dist():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy])
    return d, xx, yy


def blank():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def load_logo(color, width):
    lg = Image.open(UP + "vhs_logo.png").convert("RGBA")
    a = lg.split()[3]
    # logo is black art; use its darkness+alpha as mask
    gray = lg.convert("L")
    mask = ImageChops.multiply(ImageChops.invert(gray), a)
    bbox = mask.getbbox()
    mask = mask.crop(bbox)
    r = width / mask.width
    mask = mask.resize((width, int(mask.height * r)), Image.LANCZOS)
    img = Image.new("RGBA", mask.size, color + (0,))
    img.putalpha(mask)
    return img


def place_rotated(base, tile, cx, cy, ccw=90):
    t = tile.rotate(ccw, expand=True, resample=Image.BICUBIC)
    base.alpha_composite(t, (int(cx - t.width / 2), int(cy - t.height / 2)))


def render_title(text, color, cx, cy, size=54, ccw=90, spacing=3):
    f = ImageFont.truetype(FONT, size)
    tmp = Image.new("RGBA", (900, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    x = 0
    for ch in text.upper():
        d.text((x, 10), ch, font=f, fill=color + (255,))
        x += d.textlength(ch, font=f) + spacing
    tmp = tmp.crop(tmp.getbbox())
    lay = blank()
    place_rotated(lay, tmp, cx, cy, ccw)
    return lay


# ---------- spine layers ----------
def spine_black():
    n = lowfreq(6, 11) * 0.5 + lowfreq(2, 12) * 0.5
    base = 13 + 9 * n
    rgb = np.dstack([base, base, base * 1.04])
    alpha = np.zeros((H, W), np.float32)
    alpha[:, :SPINE_SOLID] = 1.0
    im = to_img(rgb, alpha)
    d = ImageDraw.Draw(im)
    for y in (34, H - 34):                       # pinstripes
        d.rectangle([12, y, SPINE_SOLID - 12, y + 1], fill=(225, 218, 200, 150))
    d.rectangle([SPINE_SOLID - 4, 0, SPINE_SOLID - 3, H], fill=(70, 70, 72, 255))
    return im


def spine_retro():
    cream = np.array([238, 226, 200], np.float32)
    n = lowfreq(5, 21) * 0.5 + lowfreq(2, 22) * 0.5
    rgb = cream[None, None, :] * (0.93 + 0.07 * n[..., None])
    alpha = np.zeros((H, W), np.float32)
    alpha[:, :SPINE_SOLID] = 1.0
    im = to_img(rgb, alpha)
    d = ImageDraw.Draw(im)
    cols = [(74, 80, 104), (81, 96, 138), (102, 121, 174), (141, 145, 137),
            (185, 171, 90), (224, 176, 48), (245, 138, 58), (250, 85, 69), (255, 61, 94)]
    bh = 36
    y0 = H - bh * len(cols)
    for i, c in enumerate(cols):
        d.rectangle([0, y0 + i * bh, SPINE_SOLID - 1, y0 + (i + 1) * bh - 1], fill=c + (255,))
    d.rectangle([0, 0, SPINE_SOLID - 1, 22], fill=(17, 18, 21, 255))
    d.rectangle([SPINE_SOLID - 4, 0, SPINE_SOLID - 3, H], fill=(180, 168, 140, 255))
    return im


def vhs_tag(color, cy):
    lay = blank()
    place_rotated(lay, load_logo(color, 84), 58, cy, 90)
    return lay


# ---------- shared overlay layers ----------
def crease_layer():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    shadow = np.clip((150 - xx) / 36.0, 0, 1) * (xx >= SPINE_SOLID)       # cast onto art
    shadow = shadow ** 1.6 * 0.55
    spine_edge = np.clip((xx - 92) / 24.0, 0, 1) * (xx < SPINE_SOLID) * 0.35  # darkening toward fold
    a = np.maximum(shadow, spine_edge)
    im = to_img(np.array([0, 0, 0]), a)
    d = ImageDraw.Draw(im)
    d.line([(SPINE_X - 1, 0), (SPINE_X - 1, H)], fill=(235, 228, 212, 90), width=1)   # fold highlight
    d.line([(SPINE_X + 1, 0), (SPINE_X + 1, H)], fill=(0, 0, 0, 120), width=1)
    return im


def grime_layer():
    d, xx, yy = edge_dist()
    edge = np.exp(-d / 38.0)
    mott = fbm(31)
    a = 0.30 * edge * (0.4 + mott) + 0.14 * (mott ** 2)
    corners = np.exp(-np.hypot(np.minimum(xx, W - xx), np.minimum(yy, H - yy)) / 110.0) * 0.28
    a = np.clip(a + corners, 0, 0.62)
    return to_img(np.array([10, 8, 6]), a)


def edge_wear():
    d, xx, yy = edge_dist()
    dfold = np.abs(xx - (SPINE_X - 1))
    dd = np.minimum(d, dfold * 1.4)
    e = np.exp(-dd / 7.0)
    patch = lowfreq(28, 41)
    hf = np.asarray(Image.fromarray((rng.random((H, W)) * 255).astype(np.uint8))
                    .filter(ImageFilter.GaussianBlur(0.9)), np.float32) / 255.0
    hf = (hf - hf.min()) / (hf.max() - hf.min())
    score = e * (0.35 + 1.1 * patch) + 0.55 * (hf - 0.5) + 0.12
    mask = (score > 0.62).astype(np.float32)
    mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255
    base = np.array([238, 232, 218], np.float32)
    tint = 0.94 + 0.06 * lowfreq(4, 42)
    return to_img(base[None, None, :] * tint[..., None], mask * 0.85)


def scratches():
    im = blank()
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(77)
    for _ in range(95):
        x = r.uniform(0, W); y = r.uniform(0, H)
        L = r.uniform(25, 260)
        ang = np.deg2rad(90 + r.normal(0, 9)) if r.random() < 0.7 else r.uniform(0, np.pi)
        pts = [(x, y)]
        for _ in range(int(L // 20) + 1):
            x += np.cos(ang) * 20 + r.normal(0, 1.4); y += np.sin(ang) * 20 + r.normal(0, 1.4)
            pts.append((x, y))
        d.line(pts, fill=(240, 235, 222, int(r.uniform(35, 120))), width=1)
    # fold creases (light line + dark neighbour)
    for x0, y0, x1, y1 in [(210, 0, 232, H), (430, 0, 412, H), (120, 288, 600, 301), (120, 612, 600, 600)]:
        d.line([(x0, y0), (x1, y1)], fill=(235, 228, 212, 46), width=1)
        d.line([(x0 + 1, y0), (x1 + 1, y1)], fill=(0, 0, 0, 40), width=1)
    # corner chips
    d.polygon([(W, 0), (W - 34, 0), (W, 30)], fill=(236, 230, 214, 215))
    d.polygon([(0, H), (28, H), (0, H - 22)], fill=(236, 230, 214, 200))
    d.polygon([(W, H), (W - 24, H), (W, H - 30)], fill=(236, 230, 214, 200))
    return im.filter(ImageFilter.GaussianBlur(0.35))


def sheen():
    d, xx, yy = edge_dist()
    diag = np.clip(1 - np.abs((xx + yy * 0.55) - 420) / 260.0, 0, 1) ** 2 * 0.10
    vert = np.clip(1 - np.abs(xx - 150) / 22.0, 0, 1) * 0.07
    return to_img(np.array([255, 255, 255]), diag + vert)


def art_label():
    """Optional small VHS tag in the artwork area, bottom-left (Finals/Silverfish style)."""
    im = blank()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([132, 836, 196, 886], radius=4, fill=(235, 228, 212, 255))
    lg = load_logo((15, 15, 15), 50)
    im.alpha_composite(lg, (139, 836 + (50 - lg.height) // 2))
    return im


def placeholder_art():
    yy, xx = np.mgrid[0:H, 0:480].astype(np.float32)
    g = 40 + 50 * (yy / H)
    rgb = np.dstack([g * 0.9, g * 0.95, g * 1.2])
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 56)
    d.text((240, 450), "ARTWORK", font=f, fill=(255, 255, 255, 110), anchor="mm")
    d.line([(0, 0), (480, 900)], fill=(255, 255, 255, 35), width=2)
    d.line([(480, 0), (0, 900)], fill=(255, 255, 255, 35), width=2)
    return im


def builtin(name):
    return Image.open(UP + name).convert("RGBA")


def screen_to_alpha(im):
    """Approximate a SCREEN texture as white-with-alpha for the flat overlay."""
    r, g, b, a = [np.asarray(c, np.float32) / 255 for c in im.split()]
    lum = np.maximum(np.maximum(r, g), b) * a
    return to_img(np.array([240, 236, 226]), lum)


# ---------- build ----------
def build_assets():
    A = {}
    A["art"] = placeholder_art()
    A["spineA"] = spine_black()
    A["tagA"] = vhs_tag((232, 226, 208), 800)
    A["spineB"] = spine_retro()
    A["tagB"] = vhs_tag((14, 14, 16), 82)
    A["fold_builtin"] = builtin("vhs_box_shadow__between_spine___artwork_.png")
    A["crease"] = crease_layer()
    A["grime"] = grime_layer()
    A["wear_builtin"] = builtin("vhs_box__SCREEN_.png")
    A["edge"] = edge_wear()
    A["scratch"] = scratches()
    A["sheen"] = sheen()
    A["label"] = art_label()
    return A


def flat(A, variant):
    out = blank()
    out.alpha_composite(A["spineA"] if variant == "A" else A["spineB"])
    out.alpha_composite(A["tagA"] if variant == "A" else A["tagB"])
    for k in ("crease", "grime", "edge", "scratch", "sheen"):
        out.alpha_composite(A[k])
    out.alpha_composite(screen_to_alpha(A["wear_builtin"]))
    return out


if __name__ == "__main__":
    A = build_assets()
    for v in "AB":
        flat(A, v).save(OUT + f"VHS-overlay-{v}-{'black' if v=='A' else 'retro'}.png")
    pickle_path = "/tmp/vhs_assets.npz"
    import pickle
    pickle.dump({k: v.tobytes() for k, v in A.items()}, open("/tmp/vhs_assets.pkl", "wb"))
    pickle.dump({k: v.size for k, v in A.items()}, open("/tmp/vhs_sizes.pkl", "wb"))
    print("ok", {k: v.size for k, v in A.items()})
