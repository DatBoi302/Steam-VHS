"""ONE cover, fully explained (owner 2026-11-26: sheets are too small to judge; this is the "look closely" tool).
Renders one cover the way the plugin does and writes into Review/inspect/<name>/:
  full.png       the cover at full size (600 x 900)
  annotated.png  the cover x2 with EVERY registered print boxed + labelled (blue = title / logo, teal = printed mark, orange = stuck-on sticker,
                 grey = other print, magenta = picture box) -> where each thing is and what the engine thinks it is
  zoom.png       x3 close-ups: the spine, the title area and each face mark (labelled) -> read the detail without opening the full image
  report.txt     family / profile / wear / labels planned vs printed / logo used / fallbacks / every art-director decision (choice -> result, odds)
Sources (pick one):
  --appid N       a game from the owner's Steam library (local art cache + store data, like live_sample.py)
  --ref NAME      a ref55 game (offline, the parity set)
  --job FILE      a plugin job JSON (one job or a list; the first is used)
Options: --seed S (default: appid / ref seed), --family F (pin the family), --name NAME (output folder)
  python Scipts/dev/inspect_cover.py --appid 3810510 --family noir --seed 3810502"""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(HERE); ROOT = os.path.dirname(SC); sys.path.insert(0, SC); sys.path.insert(0, HERE); os.chdir(SC)
from PIL import Image, ImageDraw, ImageFont

PHYS = {'price', 'holo', 'barcode', 'strip', 'lowprice', 'seal', 'gridbadge', 'globe', 'tile', 'tape', 'rental sticker', 'burst', 'score stamp'}
COL = dict(title=(80, 160, 255), glyph=(60, 220, 200), sticker=(255, 150, 40), other=(170, 170, 170), box=(255, 60, 200))


def kind_col(it):
    k = it.kind.replace('extra ', '')
    if it.kind in ('title', 'logo', 'baked_title') or 'title' in it.tags or 'logo' in it.tags: return COL['title']
    if k in PHYS: return COL['sticker']
    if it.kind.startswith('extra') or it.kind in ('rating box', 'emblem', 'studio mark', 'ribbon', 'label box', 'spine glyph', 'platform mark'): return COL['glyph']
    return COL['other']


def make_job(a):
    if a.job:
        j = json.load(open(a.job)); j = j[0] if isinstance(j, list) else j
    elif a.appid:
        import live_sample as LS, steam_meta as SM
        f = LS.library().get(a.appid)
        if not f: sys.exit(f'{a.appid}: no capsule + logo in the local Steam cache')
        j = dict(capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=SM.get_meta(a.appid), seed=a.appid, style='auto')
    else:
        import bench, ref55
        bench.offline(); idx = bench.ref55_index()[a.ref]; meta, cap, assets = ref55.load(a.ref, idx); return None, (meta, cap, assets, idx['appid'])
    if a.seed is not None: j['seed'] = a.seed
    if a.family: j['pool'] = dict(families=[a.family])
    return j, None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--appid', type=int); ap.add_argument('--ref'); ap.add_argument('--job'); ap.add_argument('--seed', type=int); ap.add_argument('--family'); ap.add_argument('--name'); a = ap.parse_args()
    if not (a.appid or a.ref or a.job): ap.error('give --appid, --ref or --job')
    import vhs_engine as v, vhs_sidecar as S, constraints as CN
    from engine.state import AD_LOG, LAYOUT
    name = a.name or f"{a.appid or a.ref or os.path.splitext(os.path.basename(a.job))[0]}_{a.family or 'auto'}_{a.seed if a.seed is not None else 'd'}"
    out = os.path.join(ROOT, 'Review', 'inspect', name); os.makedirs(out, exist_ok=True)
    job, ref = make_job(a)
    if job is not None:
        job = dict(job, id=name, out=os.path.join(out, 'full.png')); r = S.run_job(job)
        if not r.get('ok'): sys.exit(r.get('error') + '\n' + (r.get('trace') or ''))
        used, style, title = r['used'], r['style'], (job.get('meta') or {}).get('title')
    else:
        meta, cap, assets, appid = ref; seed = a.seed if a.seed is not None else appid
        st = v.art_direct(cap, meta, seed, assets, dict(families=[a.family]) if a.family else None); im = v.render(cap, meta, seed, st, assets); im.convert('RGB').save(os.path.join(out, 'full.png'))
        used = dict(family=LAYOUT.get('family') or st.family, fallbacks=[dict(n_) for n_ in v.NOTES]); style = dict(family=st.family, profile=st.profile, wear=st.wear, labels=list(st.labels or ())); title = meta.title
    im = Image.open(os.path.join(out, 'full.png')).convert('RGB'); items = list(CN.PRINT.items)

    # annotated x2
    A = im.resize((im.width * 2, im.height * 2), Image.LANCZOS); d = ImageDraw.Draw(A); f = ImageFont.truetype('arialbd.ttf', 15)
    bx = LAYOUT.get('box')
    if bx: d.rectangle([c * 2 for c in bx], outline=COL['box'], width=2); d.text((bx[0] * 2 + 4, bx[1] * 2 + 4), 'picture', font=f, fill=COL['box'])
    for it in items:
        c = kind_col(it); b = [x * 2 for x in it.box]; d.rectangle(b, outline=c, width=3)
        lab = it.kind.replace('extra ', '+') + ('' if it.panel == 'face' else f' [{it.panel}]'); tw = d.textlength(lab, font=f)
        ty = b[1] - 18 if b[1] > 20 else b[3] + 2; d.rectangle([b[0], ty, b[0] + tw + 6, ty + 17], fill=(0, 0, 0)); d.text((b[0] + 3, ty), lab, font=f, fill=c)
    A.save(os.path.join(out, 'annotated.png'))

    # zoom x3: spine, title, each face mark
    tiles = [('spine', (0, 0, CN.GEO.face_x0, im.height))]
    tb = [it.box for it in items if it.panel == 'face' and (it.kind in ('title', 'logo') or 'title' in it.tags)]
    if tb: tiles.append(('title', (min(b[0] for b in tb) - 10, min(b[1] for b in tb) - 10, max(b[2] for b in tb) + 10, max(b[3] for b in tb) + 10)))
    tiles += [(it.kind.replace('extra ', '+'), (it.box[0] - 14, it.box[1] - 14, it.box[2] + 14, it.box[3] + 14)) for it in items if it.panel == 'face' and it.kind not in ('title', 'logo', 'text', 'picture', 'art', 'plate', 'cutout') and 'title' not in it.tags]
    crops = []
    for lab, b in tiles:
        b = (max(0, int(b[0])), max(0, int(b[1])), min(im.width, int(b[2])), min(im.height, int(b[3])))
        if b[2] - b[0] < 4 or b[3] - b[1] < 4: continue
        c = im.crop(b); s = min(3., 520 / c.width, 700 / c.height); crops.append((lab, c.resize((max(1, int(c.width * s)), max(1, int(c.height * s))), Image.LANCZOS)))
    if crops:
        Wz = 1100; x = y = 0; rowh = 0; pos = []
        for lab, c in crops:
            if x + c.width > Wz: x, y, rowh = 0, y + rowh + 24, 0
            pos.append((x, y, lab, c)); x += c.width + 12; rowh = max(rowh, c.height)
        Z = Image.new('RGB', (Wz, y + rowh + 24), (26, 26, 26)); dz = ImageDraw.Draw(Z)
        for x, y, lab, c in pos: Z.paste(c, (x, y + 20)); dz.text((x, y + 2), lab, font=f, fill=(255, 214, 90))
        Z.save(os.path.join(out, 'zoom.png'))

    # report
    L = [f"{title}  family={used.get('family')} (asked {style.get('family')})  profile={style.get('profile')}  wear={style.get('wear')}",
         f"labels planned: {', '.join(style.get('labels') or [])}",
         f"printed on face: {', '.join(it.kind for it in items if it.panel == 'face' and it.kind not in ('text', 'picture', 'art', 'plate'))}",
         f"printed on spine: {', '.join(it.kind for it in items if it.panel == 'spine')}",
         f"logo: {used.get('logo')}  wear decals: {(used.get('wear') or {}).get('kinds')}",
         'fallbacks: ' + '; '.join(f"{n_.get('what', n_)}" for n_ in used.get('fallbacks') or []) if used.get('fallbacks') else 'fallbacks: none', '', 'DECISIONS (at, choice -> result | why):']
    for e in AD_LOG:
        res = e.get('result', {k: e[k] for k in e if k not in ('choice', 'kind', 'why', 'reads', 'at')}); odds = e.get('odds')
        L.append(f"  [{e.get('at')}] {e.get('choice')} -> {res}" + (f"   odds {({k: round(p, 2) for k, p in odds.items()})}" if odds else '') + (f"   | {e.get('why')}" if e.get('why') else ''))
    open(os.path.join(out, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(L)); print('\n'.join(L[:6])); print(out)


if __name__ == '__main__': main()
