"""Live sampler (owner 2026-11-26, LT9): render covers the way the plugin does, from the owner's REAL Steam library, for the critique loop.
Picks random games from Steam's local art cache (appcache/librarycache/<appid>: library_600x900 capsule + logo + hero), fetches their store data
through steam_meta (cached), builds the same job the plugin sends (badge, tags, score ...) and renders through vhs_sidecar.run_job.
Output: Review/live/<run>/<appid>_<seed>.png at full size + sheet.png (contact sheet with game / family / profile / labels under each cover).

  python Scipts/dev/live_sample.py [--n 12] [--seed 1] [--family noir] [--appid 3810510] [--variants 1] [--run NAME]
Workflow: scan sheet.png, open the covers that look off at full size, fix the class of problem, re-run the same --seed (same games, same seeds)."""
import os, sys, json, random, argparse, time
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE); ROOT = os.path.dirname(SC); sys.path.insert(0, SC); os.chdir(SC)
from PIL import Image, ImageDraw, ImageFont


def steam_dir():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: return winreg.QueryValueEx(k, 'SteamPath')[0].replace('/', os.sep)
    except Exception: return r'C:\Program Files (x86)\Steam'


def library():
    """{appid: {capsule, logo, hero}} for every game whose capsule AND logo are in the local cache (the files may sit in a hashed sub-folder)"""
    lc = os.path.join(steam_dir(), 'appcache', 'librarycache'); out = {}
    for a in os.listdir(lc):
        if not a.isdigit(): continue
        files = {}
        for dp, _, fs in os.walk(os.path.join(lc, a)):
            for f in fs: files.setdefault(f, os.path.join(dp, f))
        if 'library_600x900.jpg' in files and 'logo.png' in files: out[int(a)] = dict(capsule=files['library_600x900.jpg'], logo=files['logo.png'], hero=files.get('library_hero.jpg'))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=12); ap.add_argument('--seed', type=int, default=1); ap.add_argument('--family'); ap.add_argument('--appid', type=int, action='append')
    ap.add_argument('--variants', type=int, default=1); ap.add_argument('--run'); a = ap.parse_args()
    import vhs_sidecar as S, steam_meta as SM
    lib = library(); ids = a.appid or random.Random(a.seed).sample(sorted(lib), min(a.n, len(lib)))
    run = a.run or time.strftime('%Y%m%d_%H%M%S'); out_dir = os.path.join(ROOT, 'Review', 'live', run); os.makedirs(out_dir, exist_ok=True); cells = []
    for appid in ids:
        if appid not in lib: print(appid, 'no local capsule + logo'); continue
        try: meta = SM.get_meta(appid)
        except Exception as e: print(appid, 'no store data:', e); continue
        for v_ in range(a.variants):
            seed = appid + a.seed * 1000 + v_; out = os.path.join(out_dir, f'{appid}_{seed}.png'); f = lib[appid]
            job = dict(id=f'{appid}#{v_}', capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=meta, seed=seed, style='auto', out=out, **({'pool': dict(families=[a.family])} if a.family else {}))
            r = S.run_job(job)
            if not r.get('ok'): print(appid, 'FAILED', r.get('error')); continue
            st = r['style']; cells.append((out, f"{meta.get('title', appid)[:26]}", f"{r['used']['family']} / {st.get('profile')} / seed {seed}", ', '.join(st.get('labels') or [])[:48]))
            print(appid, meta.get('title'), r['used']['family'], st.get('profile'), r['ms'], 'ms', flush=True)
    json.dump([c[0] for c in cells], open(os.path.join(out_dir, 'covers.json'), 'w'))
    f1 = ImageFont.truetype('arialbd.ttf', 14); f2 = ImageFont.truetype('arial.ttf', 12); tw, th, cols = 300, 450, 4; rows = (len(cells) + cols - 1) // cols
    sh = Image.new('RGB', (cols * (tw + 16) + 16, rows * (th + 64) + 16), (26, 26, 26)); d = ImageDraw.Draw(sh)
    for i, (p, t1, t2, t3) in enumerate(cells):
        x = 16 + (i % cols) * (tw + 16); y = 16 + (i // cols) * (th + 64); sh.paste(Image.open(p).convert('RGB').resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x, y + th + 4), t1, font=f1, fill=(255, 255, 255)); d.text((x, y + th + 22), t2, font=f2, fill=(190, 190, 190)); d.text((x, y + th + 38), t3, font=f2, fill=(150, 150, 150))
    sh.save(os.path.join(out_dir, 'sheet.png')); print(os.path.join(out_dir, 'sheet.png'))


if __name__ == '__main__': main()
