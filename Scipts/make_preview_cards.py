"""Render the plugin's preview cards into Delivery/VHS-Cover-Generator/preview-cards/ (+ manifest.json + README.md).
  python make_preview_cards.py [--only wear busy families groups surprise] [--workers 4] [--out DIR]
Every card = 600x900 JPG (q92) + `<name>.thumb.jpg` (300x450).  Same seed wherever a comparison is the point (seed = the game's appid + `seed`, an offset; 1 for the wear / busy cards, 0 for the family cards).  See Docs/guides/PRESETS-AND-PREVIEWS.md."""
import sys, os, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
ROOT = os.path.normpath(os.path.join(HERE, '..'))
OUT = os.path.join(os.environ['VHS_DELIVERY_DIR'], 'preview-cards') if os.environ.get('VHS_DELIVERY_DIR') else os.path.join(ROOT, 'Delivery', 'VHS-Cover-Generator', 'preview-cards')

# ---- card plan -------------------------------------------------------------------------------------------------------------------------------------------------------
WEAR_GAME = ('ref', 'TheInvincible'); WEAR_SEED = 1; WEAR_FAMILIES = ('poster', 'overprint')
WEAR_CARDS = [('pristine', 'Pristine', dict(profile='sealed', wear=.55)), ('average', 'Average', dict(profile='rental', wear=1.0)), ('poor', 'Poor', dict(profile='basement', wear=2.0, tear=True))]
BUSY_GAME = ('ref', 'Palia'); BUSY_SEED = 1; BUSY_FAMILY = 'poster'
BUSY_CARDS = [('clean', 'Clean', dict(busy=.1, labels_max=1, extras_mult=.4)), ('balanced', 'Balanced', dict(busy=.45, labels_max=2, extras_mult=1.)), ('loaded', 'Loaded', dict(busy=1., labels_max=5, extras_mult=2.2))]
FAMILY_GAMES = [('ref', 'Stalker2'), ('ref', 'TheFinals'), ('ref', 'KingdomComeDeliverance'), ('game', 'FalloutNewVegas'), ('game', 'HellDivers2'), ('ref', 'Palia'), ('ref', 'Portal2')]   # the first four feed the family mosaic, all seven are delivered
MOSAIC_GAMES = FAMILY_GAMES[:4]
SURPRISE = [('ref', 'Stalker2'), ('ref', 'Palia'), ('game', 'HellDivers2'), ('ref', 'KingdomComeDeliverance'), ('game', 'FalloutNewVegas'), ('ref', 'Portal2')]

def render(job):
    """job = dict(src, key, seed_off, style: Style overrides, pool) -> PIL image, family"""
    import review_sheet as rs, vhs_engine as v
    from dataclasses import replace
    it = dict(src=job['src'], key=job['key'], seed=job.get('seed', 0), style=job.get('style') or {})
    if job.get('pool'):                                                                                      # pool-driven (preset) render: art director with the pool, then the overrides
        import card_games, ref55
        if it['src'] == 'game': meta, cap, assets = card_games.load(it['key']); seed = card_games.GAMES[it['key']]['appid'] + it['seed']
        else:
            idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); meta, cap, assets = ref55.load(it['key'], idx[it['key']]); seed = idx[it['key']]['appid'] + it['seed']
        st = v.art_direct(cap, meta, seed, assets, job['pool']); over = dict(it['style']); st = replace(st, pin='family' in over, **{k: (tuple(x) if isinstance(x, list) else x) for k, x in over.items()})
        return v.render(cap, meta, seed, st, assets), st.family
    return rs.render_item(it)

def run(job):
    im, fam = render(job); out = job['file']; os.makedirs(os.path.dirname(out), exist_ok=True)
    im = im.convert('RGB'); im.save(out, quality=92, subsampling=0); im.resize((300, 450), Image.LANCZOS).save(out[:-4] + '.thumb.jpg', quality=90)
    return job['file'], fam

def mosaic(files, cols, rows, out, cell=(300, 450)):
    S = Image.new('RGB', (cols * cell[0], rows * cell[1]), (20, 20, 22))
    for i, f in enumerate(files[:cols * rows]): S.paste(Image.open(f).convert('RGB').resize(cell, Image.LANCZOS), ((i % cols) * cell[0], (i // cols) * cell[1]))
    os.makedirs(os.path.dirname(out), exist_ok=True); S.save(out, quality=92); S.resize((S.width // 2, S.height // 2), Image.LANCZOS).save(out[:-4] + '.thumb.jpg', quality=90)

def rel(p): return os.path.relpath(p, OUT).replace('\\', '/')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--only', nargs='*'); ap.add_argument('--workers', type=int, default=4); ap.add_argument('--out', default=OUT); ap.add_argument('--force', action='store_true', help='re-render cards whose file already exists'); a = ap.parse_args()
    out = a.out; want = lambda k: not a.only or k in a.only
    import vhs_engine as v, presets as PR
    fams = list(v.BUILDERS); man = json.load(open(os.path.join(out, 'manifest.json')))['cards'] if os.path.exists(os.path.join(out, 'manifest.json')) and a.only else []
    KIND = dict(wear='wear', busy='busy', families='family', groups='group', surprise='surprise'); man = [c for c in man if c['kind'] not in [KIND[k] for k in (a.only or [])]]; jobs = []; cards = []
    def gid(g): return f'{g[0]}:{g[1]}'
    if want('wear'):
        for fam in WEAR_FAMILIES:
            for cid, label, over in WEAR_CARDS:
                f = os.path.join(out, 'wear', fam, cid + '.jpg'); jobs.append(dict(src=WEAR_GAME[0], key=WEAR_GAME[1], seed=WEAR_SEED, file=f, style=dict(family=fam, labels=[], **over)))
                cards.append(dict(id=f'wear/{fam}/{cid}', kind='wear', label=label, file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), game=WEAR_GAME[1], family=fam, seed=WEAR_SEED, preset=dict(wear=cid), pool=PR.pool_for(wear=cid), render_style=over, primary=(fam == 'poster')))
    if want('busy'):
        for cid, label, over in BUSY_CARDS:
            f = os.path.join(out, 'busy', cid + '.jpg')
            jobs.append(dict(src=BUSY_GAME[0], key=BUSY_GAME[1], seed=BUSY_SEED, file=f, pool=dict(families=[BUSY_FAMILY], profiles=['rental'], **over), style=dict(family=BUSY_FAMILY, profile='rental', wear=1.0)))
            cards.append(dict(id=f'busy/{cid}', kind='busy', label=label, file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), game=BUSY_GAME[1], family=BUSY_FAMILY, seed=BUSY_SEED, preset=dict(busy=cid), pool=PR.pool_for(busy=cid), render_style=dict(profile='rental', wear=1.0, **over)))
    if want('families'):
        for fam in fams:
            for g in FAMILY_GAMES:
                f = os.path.join(out, 'families', fam, g[1] + '.jpg'); jobs.append(dict(src=g[0], key=g[1], seed=0, file=f, style=dict(family=fam, profile='rental', wear=.55)))      # light wear: the design is the point of a family card
    out_done = {}
    if not a.force: jobs = [j for j in jobs if not os.path.exists(j['file'])]
    if jobs:
        with ProcessPoolExecutor(a.workers) as ex:
            for i, (f, fam) in enumerate(ex.map(run, jobs)): out_done[f] = fam; print(i + 1, '/', len(jobs), os.path.relpath(f, out), flush=True)
    # ---- composites
    if want('wear'):
        for fam in WEAR_FAMILIES:
            ims = [Image.open(os.path.join(out, 'wear', fam, c[0] + '.jpg')).convert('RGB') for c in WEAR_CARDS]; S = Image.new('RGB', (600, 900))
            for i, im in enumerate(ims): S.paste(im.crop((i * 200, 0, i * 200 + 200, 900)), (i * 200, 0))
            f = os.path.join(out, 'wear', fam, 'all.jpg'); S.save(f, quality=92, subsampling=0); S.resize((300, 450), Image.LANCZOS).save(f[:-4] + '.thumb.jpg', quality=90)
            cards.append(dict(id=f'wear/{fam}/all', kind='wear', label='All', file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), game=WEAR_GAME[1], family=fam, seed=WEAR_SEED, preset=dict(wear='all'), pool=PR.pool_for(), composite='left third Pristine, middle third Average, right third Poor', primary=(fam == 'poster')))
    if want('busy'):
        f = os.path.join(out, 'busy', 'all.jpg'); ims = [os.path.join(out, 'busy', c[0] + '.jpg') for c in BUSY_CARDS]; S = Image.new('RGB', (600, 900))
        for i, p in enumerate(ims): S.paste(Image.open(p).convert('RGB').crop((i * 200, 0, i * 200 + 200, 900)), (i * 200, 0))
        S.save(f, quality=92, subsampling=0); S.resize((300, 450), Image.LANCZOS).save(f[:-4] + '.thumb.jpg', quality=90)
        cards.append(dict(id='busy/all', kind='busy', label='All', file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), game=BUSY_GAME[1], family=BUSY_FAMILY, seed=BUSY_SEED, preset=dict(busy='all'), pool=PR.pool_for(), composite='left third Clean, middle third Balanced, right third Loaded'))
    if want('families'):
        for fam in fams:
            fs = [os.path.join(out, 'families', fam, g[1] + '.jpg') for g in MOSAIC_GAMES]; f = os.path.join(out, 'families', fam, 'card.jpg'); mosaic(fs, 2, 2, f)
            cards.append(dict(id=f'families/{fam}', kind='family', label=PR.FAMILY_LABELS.get(fam, fam), file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), family=fam, group=PR.family_group(fam), games=[g[1] for g in MOSAIC_GAMES], preset=dict(style=fam), pool=PR.pool_for(style=fam),
                              all_games=[dict(game=g[1], file=rel(os.path.join(out, 'families', fam, g[1] + '.jpg')), thumb=rel(os.path.join(out, 'families', fam, g[1] + '.thumb.jpg'))) for g in FAMILY_GAMES]))
    if want('groups'):
        for g in PR.GROUPS:
            mem = g['families'][:4] if len(g['families']) > 4 else g['families']; fs = [os.path.join(out, 'families', fam, MOSAIC_GAMES[i % 4][1] + '.jpg') for i, fam in enumerate(mem)]; f = os.path.join(out, 'groups', g['id'] + '.jpg'); mosaic(fs, 2, 2, f)
            cards.append(dict(id=f"groups/{g['id']}", kind='group', label=g['label'], file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), families=mem, all_families=g['families'], preset=dict(style=g['id']), pool=PR.pool_for(style=g['id'])))
    if want('surprise'):
        fs = []
        for i, g in enumerate(SURPRISE):
            f = os.path.join(out, 'surprise', f'{i + 1}_{g[1]}.jpg'); fs.append(f); os.makedirs(os.path.dirname(f), exist_ok=True); im, fam = render(dict(src=g[0], key=g[1], seed=0, pool={}, style={})); im.convert('RGB').save(f, quality=92)
        f = os.path.join(out, 'surprise', 'all.jpg'); mosaic(fs, 3, 2, f)
        for p in fs: os.remove(p)
        cards.append(dict(id='surprise/all', kind='surprise', label='All', file=rel(f), thumb=rel(f[:-4] + '.thumb.jpg'), games=[g[1] for g in SURPRISE], preset=dict(wear='all', style='all', busy='all'), pool={}, note='3x2 mosaic of normal art-director output'))
    man = man + cards; json.dump(dict(version=1, size=[600, 900], thumb=[300, 450], note='Every card file is 600x900 JPG; `.thumb.jpg` is 300x450 (mosaics: half size). `pool` is the exact job.pool the plugin sends to the sidecar for that preset. Generated by Scipts/make_preview_cards.py.', cards=man), open(os.path.join(out, 'manifest.json'), 'w', encoding='utf-8'), indent=1)
    print('manifest', len(man), 'cards')

if __name__ == '__main__': main()
