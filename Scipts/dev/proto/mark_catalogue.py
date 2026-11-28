"""Sorting sheet: every face mark kind, cropped from real renders, grouped by how the engine treats it today
(printed glyph vs stuck-on sticker vs fixed face label). Each kind has a code (G1, S1, L1 ...) so the owner can answer
"move G4 to stickers". Reads the boxes mark_heat.py wrote.
usage: python mark_catalogue.py HEAT_JSON RENDER_DIR OUT_PNG"""
import sys, json, os
from PIL import Image, ImageDraw, ImageFont
HJ, RD, OUT = sys.argv[1:4]
R = json.load(open(HJ))
GROUPS = [
    ('PRINTED GLYPHS: inked on the card, flat, no shadow, no tilt. Pool: GLYPH_POOL (busy slider picks 0-3 per cover)', 'G',
     [('hifi', 'Hi-Fi / Dolby logo (real logo pool)'), ('vhsbox', 'VHS box logo (real logo pool)'), ('ntsc', 'NTSC corner'), ('gridbadge', 'grid badge "HI-FI / VIDEO SYSTEM"'),
      ('globe', 'wire globe "VIDEO SYSTEM"'), ('tile', 'retro letter tile'), ('diamond', 'diamond "HQ HIGH GRADE"'), ('laurel', 'laurel "GAME OF THE YEAR"'),
      ('banner', 'banner ribbon "COLLECTOR\'S EDITION"'), ('tagband', 'tag band (genre line)'), ('credits', 'credits block (prints once with studio)')]),
    ('STUCK-ON STICKERS: paper on top of the card (or on the plastic wrap), drop shadow. Pool: STICKER_POOL by wear profile', 'S',
     [('price', 'price sticker'), ('lowprice', '"new lower price"'), ('barcode', 'barcode sticker'), ('strip', 'rewind strip'), ('seal', 'gold seal'), ('holo', 'hologram')]),
    ('MISFILED? in the STICKER pool (rental) but drawn as a PRINTED mark (no shadow, no wrap)', 'M',
     [('stamp', 'promo stamp "PROMO COPY / RENTAL ONLY"')]),
    ('FIXED FACE LABELS: not from the pools; each has its own odds (LABEL_ODDS). printed unless marked [stuck-on]', 'L',
     [('rating box', 'rating box (17+ / E)'), ('score stamp', 'review score'), ('emblem', 'genre emblem (CO-OP ...)'), ('studio mark', 'studio mark'), ('burst', 'starburst'),
      ('ribbon', '"NEW" ribbon'), ('label box', 'store label box'), ('tape', 'tape label [stuck-on]'), ('rental sticker', 'rental sticker [stuck-on]')]),
]
f = ImageFont.truetype('arial.ttf', 13); fb = ImageFont.truetype('arialbd.ttf', 15); fh = ImageFont.truetype('arialbd.ttf', 17)
CW, CH, N = 190, 120, 5; LW = 300; ROWH = CH + 14
H = 90 + sum(40 + len(items) * ROWH for _, _, items in GROUPS)
S = Image.new('RGB', (LW + N * (CW + 8) + 20, H), (26, 26, 26)); d = ImageDraw.Draw(S)
d.text((16, 12), 'Item 4c: every face mark, cropped from real covers (ref55, 2 seeds), grouped by how the engine treats it TODAY', font=fh, fill=(255, 255, 255))
d.text((16, 38), 'QUESTION: which codes sit in the wrong group? (e.g. "G8 laurel -> sticker", "M1 stamp -> glyph"). A sticker gets a shadow, may tilt, rides on the wrap; a glyph is flat ink.', font=fb, fill=(255, 214, 90))
d.text((16, 60), 'Kinds with fewer than 5 examples printed only that often in 100 covers.', font=f, fill=(170, 170, 170))
y = 90
for title, code, items in GROUPS:
    d.text((16, y + 10), title, font=fb, fill=(140, 200, 255)); y += 40
    for i, (kind, label) in enumerate(items, 1):
        full = kind if kind in ('rating box', 'score stamp', 'emblem', 'studio mark', 'burst', 'ribbon', 'label box', 'tape', 'rental sticker') else 'extra ' + kind
        ex = [(r['game'], r['off'], b) for r in R for k, b in r['marks'] if k == full]
        seen = set(); pick = []
        for g, o, b in ex:
            if g not in seen: seen.add(g); pick.append((g, o, b))
        pick = pick[:N]
        d.text((16, y + 8), f'{code}{i}', font=fh, fill=(255, 214, 90)); d.text((60, y + 10), kind, font=fb, fill=(255, 255, 255))
        d.text((60, y + 30), label, font=f, fill=(200, 200, 200)); d.text((60, y + 48), f'printed {len(ex)}x in 100 covers', font=f, fill=(150, 150, 150))
        for j, (g, o, b) in enumerate(pick):
            im = Image.open(os.path.join(RD, f'{g}_{o}.jpg')).convert('RGB'); p = 10
            c = im.crop((max(0, b[0] - p), max(0, b[1] - p), min(im.width, b[2] + p), min(im.height, b[3] + p)))
            sc = min(CW / c.width, (CH - 16) / c.height, 2.0); c = c.resize((max(1, int(c.width * sc)), max(1, int(c.height * sc))), Image.LANCZOS)
            x0 = LW + j * (CW + 8); S.paste(c, (x0 + (CW - c.width) // 2, y + (CH - 16 - c.height) // 2)); d.text((x0, y + CH - 14), g[:24], font=f, fill=(150, 150, 150))
        d.line((16, y + ROWH - 4, S.width - 16, y + ROWH - 4), fill=(50, 50, 50)); y += ROWH
S.save(OUT); print(OUT, S.size)
