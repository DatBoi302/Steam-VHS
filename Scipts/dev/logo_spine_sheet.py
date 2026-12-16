"""Spine-fit sheet for logo appids (owner 2026-12-15): source logo vs `LG.fit_spine` output (frostlabel slot: force_rot, and the plain slot), labelled with the census path from logo_spine_scan.py. Cheap look at the break-apart result without a full render.

    python Scipts/dev/logo_spine_sheet.py APPID [APPID...] [--out Review/live/logo_scan/logo_paths.png]
"""
import os, sys, csv, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC)
import logo_engine as LG
from engine.title_erase import trim_logo
from PIL import Image, ImageDraw, ImageFont


def logo_path(appid):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: base = os.path.join(k.QueryValueEx(k, 'SteamPath')[0], 'appcache', 'librarycache', str(appid))
    except Exception: base = os.path.join(r'C:\Program Files (x86)\Steam', 'appcache', 'librarycache', str(appid))
    for dp, _, fs in os.walk(base):
        if 'logo.png' in fs: return os.path.join(dp, 'logo.png')
    return None


def thumb(im, w, h, bg):
    im = im.copy(); im.thumbnail((w - 16, h - 16))
    c = Image.new('RGB', (w, h), bg)
    if im.mode == 'RGBA': c.paste(im, ((w - im.width) // 2, (h - im.height) // 2), im)
    else: c.paste(im.convert('RGBA'), ((w - im.width) // 2, (h - im.height) // 2))
    return c


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('appids', nargs='+'); ap.add_argument('--out', default=os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'logo_paths.png')); a = ap.parse_args()
    census = {}
    cp = os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'logos.csv')
    if os.path.exists(cp): census = {r['appid']: r for r in csv.DictReader(open(cp))}
    f2 = ImageFont.truetype('arial.ttf', 12); cols = 6; cw, ch = 300, 230; rowsn = (len(a.appids) + cols - 1) // cols
    sh = Image.new('RGB', (cols * cw + 16, rowsn * (ch + 44) + 16), (24, 24, 24)); d = ImageDraw.Draw(sh)
    for i, aid in enumerate(a.appids):
        x = 8 + (i % cols) * cw; y = 8 + (i // cols) * (ch + 44); r = census.get(str(aid), {})
        p = logo_path(aid); lg = trim_logo(LG.load_logo(p)) if p else None
        if lg is None: d.text((x + 4, y + 20), f'{aid} no logo', font=f2, fill=(255, 120, 120)); continue
        slf, rotf = LG.fit_spine(LG.crisp(lg), 520, 91, force_rot=True)
        slp, rotp = LG.fit_spine(LG.crisp(lg), 520, 91)
        sh.paste(thumb(lg, 148, 190, (240, 234, 216)), (x, y))
        sh.paste(thumb(slf, 148, 190, (245, 240, 225)), (x + 152, y))
        d.text((x + 4, y + 194), f"{aid} {r.get('path','?')} asp{r.get('aspect','?')} b{r.get('bands','?')}c{r.get('comps','?')} frost:{rotf} {slf.width}x{slf.height} plain:{rotp} {slp.width}x{slp.height}", font=f2, fill=(255, 255, 120))
        d.text((x + 4, y + 210), 'src | fit_spine(frostlabel slot)', font=f2, fill=(190, 190, 190))
    os.makedirs(os.path.dirname(a.out), exist_ok=True); sh.save(a.out); print(a.out, sh.size)


if __name__ == '__main__': main()
