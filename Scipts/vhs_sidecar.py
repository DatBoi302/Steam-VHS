#!/usr/bin/env python3
"""VHS cover sidecar: the engine as a one-shot / long-running process the Millennium Lua backend can start hidden (CreateProcessW + CREATE_NO_WINDOW).
No network, no console window needed, no Python on the user's PC when frozen (see Docs/guides/INTEGRATION.md).

  vhs_sidecar.exe --version
  vhs_sidecar.exe --options --for-job job.json [--result o.json]   -> the same + `for_job`: what THIS game can do (no rendering): per control {available, reason, values:{value:{available, reason}}}, per family a `families` note when the picture does not suit it, and `facts`
  vhs_sidecar.exe --options [--result o.json]     -> JSON: families, profiles, labels, grounds, ..., `presets` (wear / busy / groups / families catalogue), `schema` (UI controls). --version / --presets also accept --result
  vhs_sidecar.exe --job job.json [--result r.json]            -> one job; result JSON on stdout and, with --result, also written to r.json (what a Lua caller reads)
  vhs_sidecar.exe --batch jobs.json --result r.json [--progress p.json] [--workers N]     (N processes; default auto = min(cpu-1, 6), 1 for <3 jobs; --workers 1 = serial)
                                                  -> jobs.json = [job, ...]; results.json = [result, ...]; p.json is rewritten after every job ({"done":n,"total":N}) so a UI can poll
  vhs_sidecar.exe --serve                         -> JSON-lines on stdin (one job per line), one result line per job on stdout, exits on EOF / {"cmd":"quit"}

job   = {"id": "<free text echoed back>", "capsule": "C:/path/capsule.jpg",           (600x900-ish picture; any size is accepted)
         "out": "C:/path/out.png",
         "meta": {"title","subtitle","dev","publisher","year","tags":[..],"all_tags":[..],"badge","slogan","rating","score":"89|CRITIC SCORE","catno","runtime","emblem","appid"},
         "seed": 123,                                                                   (default = meta.appid)
         "assets": {"hero": ".../library_hero.jpg", "logo": ".../logo.png", "icon": ".../icon.png", "studio_avatar": ".../studio.jpg", "studio_logo": ".../studio.png", "depth": ".../depth.png"}
                                                    depth = 8-bit grey depth map of the capsule (bigger = nearer; python Scipts/depth_fx.py makes it, dev-time): the `layered` family puts the subject in front of its stripes, crops centre on the subject, Style.depth_fx effects work  (both optional: collector family uses them; hero = key art WITHOUT the title)
         "scan": {"title": [[x0,y0,x1,y1], ...]}   (optional; boxes of the baked title text on the capsule, normalised 0..1 of the capsule: crops keep them whole, stickers keep off them. Produce with Scipts/artscan.py --cache (RapidOCR, dev-time).
                                                    Faces need no field: the engine finds them itself with YuNet (Models/face_detection_yunet_2023mar.onnx, 0.23 MB; silently skipped when the file is missing))
         "pool": {"families":[..],"profiles":[..],"wear":[lo,hi],"band":"pristine|average|poor","busy":[lo,hi] or n,"labels":[..],"labels_max":n,"frames":[..],"lock":{...Style fields}}  (optional: steers the art director)
         "variants": 12  (optional: render 12 covers, seeds seed..seed+11, outputs out_v1.png ...)
         "style": "auto" | {"family","profile","wear","frame","spine","labels":[..],"band","board","wrap_mode","serif","spine_tone","ground","stripes","grid","accent":[r,g,b],"invert","tear","read_down","duo"}}
         "style" may be partial: missing keys are filled by the art director (`auto`) so a user can pin just the family and keep everything else varied.
result = {"id","ok":true,"out","ms","style":{...the style actually used...},"used":{...see run_job...},"lint":[...what the layout lint found, [] = clean]}   or   {"id","ok":false,"error":"..."}
v3 rules: the cover is made from the capsule; assets.hero is only used when style.art_source = "hero". A supplied logo is the title unless style.logo_title = false. A family named in style.family (or a one-entry pool.families) is always printed as itself.
used.wear = {profile, wear, dmg, s, kinds[], forced, where{kind:{placement}}}: which wear profile / strength and which shared damage decals this cover got and where (empty kinds = sleeved or none drawn; see Docs/guides/WEAR-MAP.md).
used.fallbacks = [{"what","asked","did","why"}]: every place the engine could not do what was asked (show these to the user; nothing is silent)."""
import sys, os, json, time, traceback, multiprocessing
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from dataclasses import asdict, fields, replace
from PIL import Image
import vhs_engine as v, logo_engine as LG, vhs_scan as VS, presets as PR
VERSION = '3.0.0'

import controls as CT
def VM_available():
    try:
        import vhs_models as VM; return VM.available(VM.HQ)
    except Exception: return False

def options():
    return dict(version=VERSION, families=list(v.BUILDERS), profiles=list(v.PROFILES), labels=['rental', 'burst', 'new', 'rating', 'emblem', 'score', 'tape'], frames=['black', 'cream'],
                spines=['auto', 'classic', 'mono', 'tint', 'bone', 'stripe'], bands=['auto', 'tape', 'bleed'], grounds=list(v.GROUNDS), stripes=list(v.STRIPES) + ['art'], wrap_modes=['overlay', 'extend'],
                emblems=list(v.EMBLEMS), size=[v.W, v.H], focus=dict(faces=bool(VS.model_path()), title_boxes='job.scan.title'), spine_styles=['black', 'art', 'glass'], grades=list(v.GRADES), lockups=['plain', 'tagline', 'studio', 'plate'], motifs=['numeral', 'fan', 'ring'],
                emblem_srcs=['auto', 'icon', 'subject', 'monogram'], layouts=['frame', 'full'], logo_modes=['auto', 'orig', 'mono', 'accent', 'duo'], art_sources=['hero', 'capsule'],
                family_weights=v.FAMILY_WEIGHTS, schema=v.STYLE_SCHEMA, controls=dict(CT.catalogue(v.STYLE_SCHEMA, list(v.BUILDERS)), cutout_best_installed=bool(VM_available())), presets=PR.catalogue(list(v.BUILDERS)))

def to_meta(d):
    names = {f.name for f in fields(v.Meta)}; d = {k: val for k, val in (d or {}).items() if k in names}
    for k in ('tags', 'all_tags'):
        if k in d: d[k] = tuple(d[k])
    if 'appid' in d: d['appid'] = int(d['appid'] or 0)
    return v.Meta(**d)

META_FIELDS = {'title': ['title'], 'subtitle': ['subtitle'], 'developer': ['dev'], 'publisher': ['publisher'], 'year': ['year'], 'tags': ['tags', 'all_tags'], 'rating': ['rating'],
               'score': ['score'], 'badge': ['badge'], 'tagline': ['slogan'], 'runtime': ['runtime']}
def apply_meta_use(meta, use):
    """user switched some store data off: blank those fields so no family prints them (title can't be blanked: it falls back to the typeset name)"""
    if use is None: return meta
    off = [f for k, fs in META_FIELDS.items() if k not in use and k != 'title' for f in fs]
    blank = dict(dev='Studio', publisher='', year='', tags=('VHS',), all_tags=(), rating='', score='', badge='', slogan='', runtime='120 MIN', subtitle='')
    return replace(meta, **{f: blank[f] for f in off if f in blank})

def to_style(auto, over):
    if not isinstance(over, dict): return auto
    names = {f.name for f in fields(v.Style) if not f.name.startswith('_')}; o = {k: val for k, val in over.items() if k in names}
    if o.get('family') not in (None, 'auto') and 'pin' not in o: o['pin'] = True                 # a family the caller named is the user's choice: printed as itself, never swapped
    if 'labels' in o: o['labels'] = tuple(o['labels'])
    if 'accent' in o and o['accent'] is not None: o['accent'] = tuple(o['accent'])
    return replace(auto, **o)

def style_json(st):
    d = asdict(st); d.pop('_spine_logo_treatment', None); d['labels'] = list(d['labels']); d['allowed'] = list(d.get('allowed') or ()); d['accent'] = list(d['accent']) if d.get('accent') else None; return d

def run_job(job):
    t0 = time.time(); jid = job.get('id')
    try:
        job = CT.merge_job(job); import vhs_models as _VM; _VM.FILL_OVERRIDE = job.get('fill_model') or None            # v3 optional models: job.fill_model = auto | lama | migan (title paint-out model; unset = auto)
        v.tune('CUTOUT_MODEL', job.get('cutout_model') or os.environ.get('VHS_CUTOUT', 'standard'))           # v3 control model: job.controls (player controls) folded into pool / style
        meta = apply_meta_use(to_meta(job.get('meta')), job.get('meta_use')); seed = int(job.get('seed', meta.appid or 1)); cap = Image.open(job['capsule']).convert('RGB')
        if cap.size != (v.W, v.H): cap = cap.resize((v.W, v.H), Image.LANCZOS)
        ap_ = job.get('assets') or {}; hero = Image.open(ap_['hero']).convert('RGB') if ap_.get('hero') else None; logo = LG.load_logo(ap_['logo']) if ap_.get('logo') else None
        sav = Image.open(ap_['studio_avatar']).convert('RGB') if ap_.get('studio_avatar') else None; slg = LG.load_logo(ap_['studio_logo']) if ap_.get('studio_logo') else None; ic = Image.open(ap_['icon']).convert('RGB') if ap_.get('icon') else None; dpt = Image.open(ap_['depth']).convert('L') if ap_.get('depth') else None
        assets = dict(hero=hero, logo=logo, studio_avatar=sav, studio_logo=slg, icon=ic, depth=dpt, scan=job.get('scan')); pool_ = dict(job.get('pool') or {}); sb_ = job['style'].get('busy') if isinstance(job.get('style'), dict) else None
        if sb_ is not None: pool_['busy'] = sb_                                           # a pinned style.busy has to reach the draw that places the extras (the renderer itself never reads it)
        st = to_style(v.art_direct(cap, meta, seed, assets, pool_ or None), job.get('style')); __import__('wear_decals').LAST.clear(); img = v.render(cap, meta, seed, st, assets)      # LAST cleared: a sleeved cover draws no decals and must not report the previous job's
        lu_ = v.LAYOUT.get('logo_used') or []; fin_ = v.LAYOUT.get('family') or st.family; used = dict(given={k: bool(ap_.get(k)) for k in ('hero', 'logo', 'icon', 'studio_avatar', 'studio_logo', 'depth')}, family=fin_, family_requested=st.family, family_swapped=fin_ != st.family,
                    logo='not supplied' if logo is None else ('real' if lu_ else 'typeset'), logo_panels=sorted(set(lu_)), hero='not supplied' if hero is None else 'not chosen' if st.art_source != 'hero' else ('real' if v.LAYOUT.get('hero_used') else 'capsule'), emblem=v.LAYOUT.get('emblem_kind'),
                    fallbacks=[dict(n_) for n_ in v.NOTES], subject=(v.FOCUS.get('fg_by') or 'saliency') if v.FOCUS.get('fg') is not None else ('partial' if v.FOCUS.get('fg_soft') is not None else 'none'), assets_present=sorted(k for k in ('hero', 'logo', 'icon', 'studio_avatar', 'studio_logo') if ap_.get(k)), wear=dict(dict(dmg=0.0, s=0.0, kinds=[], forced=False, where={}), **{k: v_ for k, v_ in sorted(__import__('wear_decals').LAST.items()) if k not in ('profile', 'wear')}, profile=st.profile, wear=st.wear))      # 2026-11-23 fix: LAST carries its own 'wear' (crashed every damaged cover); defaults = sleeved / no decals
        out = job['out']; os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); img.save(out, compress_level=3)                  # same pixels / size as the default level 6, ~25% faster
        return dict(id=jid, ok=True, out=out, ms=int((time.time() - t0) * 1000), style=style_json(st), used=used, lint=[dict(f) for f in v.LINT])
    except Exception as e:
        return dict(id=jid, ok=False, error=f'{type(e).__name__}: {e}', trace=traceback.format_exc(limit=4))

def _open(path, mode='RGB'):
    try: return Image.open(path).convert(mode) if path and os.path.exists(path) else None
    except Exception: return None

GRIM_OFF = dict(v.LOUD_OFF)
def for_job(job):
    """what this game can do, computed from its real pictures and data (no rendering, a few hundred ms): the UI greys out by this and never guesses"""
    meta = to_meta(job.get('meta')); ap_ = job.get('assets') or {}; have = {k: bool(ap_.get(k) and os.path.exists(ap_[k])) for k in ('hero', 'logo', 'icon', 'studio_avatar', 'studio_logo')}
    cap = _open(job.get('capsule')); facts = v.preflight(cap, meta, dict(scan=job.get('scan'))) if cap is not None else {}
    A = lambda ok, why=None: dict(available=bool(ok), reason=None if ok else why)
    no_logo = 'This game has no logo picture.'; ctl = {}
    ctl['logo_title'] = A(have['logo'], no_logo); ctl['logo_mode'] = A(have['logo'], no_logo)
    ctl['lockup'] = dict(A(have['logo'], no_logo), values=dict(tagline=A(bool(meta.slogan), 'This game has no tagline.'), studio=A(bool(meta.dev), 'The developer is not known.')))
    ctl['art_source'] = dict(A(True), values=dict(hero=A(have['hero'], 'This game has no hero picture.')))
    ctl['emblem_src'] = dict(A(True), values=dict(icon=A(have['icon'], 'This game has no icon.')))
    fam = {}
    if facts and not facts.get('subject'):
        for f in v.SUBJECT_FAMS: fam[f] = 'No clear character in this picture: the cut-out will be rough or replaced by a picture window.'
    for f, th in GRIM_OFF.items():
        if facts.get('grim', 0) >= .45 and min(1., facts['grim'] * 1.35) >= th: fam[f] = 'Dark, muted artwork: this bright cover type is not drawn automatically (it still prints when you pick it).'
    if facts.get('short_art'): fam['poster'] = 'Wide, letterboxed picture: not drawn automatically (it leaves an empty block under the picture).'
    data = {k: bool(getattr(meta, fs[0], None)) for k, fs in META_FIELDS.items()}
    import vhs_models as VM
    return dict(controls=ctl, families=fam, facts=dict(facts, assets=have, data=data, models=dict(depth=bool(VM.available(VM.DEPTH)), cutout=bool(VM.available(VM.U2NETP)), cutout_best=bool(VM.available(VM.HQ)), fill_lama=bool(VM.available(VM.LAMA)), fill_migan=bool(VM.available(VM.MIGAN)), fill_in_use=VM.fill_model(), roles=VM.MR.facts(VM.installed, in_use=dict(fill=VM.fill_model())))))

def expand_variants(job):
    """job.variants = N -> N jobs with seeds seed, seed+1 ... (outputs out_v1.png ...): what the plugin's gallery ('show me 12') uses"""
    n = int(job.get('variants') or 0)
    if n <= 1: return [job]
    base = int(job.get('seed', (job.get('meta') or {}).get('appid') or 1)); root, ext = os.path.splitext(job['out']); out = []
    for i in range(n):
        j = dict(job); j['seed'] = base + i; j['out'] = f'{root}_v{i + 1}{ext}'; j['id'] = f"{job.get('id')}#{i + 1}"; j.pop('variants', None); out.append(j)
    return out

def _free_ram_mb():
    """available physical memory (Windows GlobalMemoryStatusEx; None elsewhere / on failure)"""
    try:
        import ctypes
        class MS(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('tot', 'av', 'tpf', 'apf', 'tv', 'avv', 'ext')]
        m = MS(); m.l = ctypes.sizeof(MS)
        return m.av // 2 ** 20 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
    except Exception: return None

def auto_workers(n_jobs):
    """processes for a batch: the engine is single-threaded numpy/cv2, so jobs scale ~linearly with cores; never more than jobs, and (live test 2026-11-26:
    6 workers froze the owner's PC on a cold first batch) only as many as free RAM carries: each worker loads every installed model itself
    (measured peak 1.35 GB with the optional BiRefNet + LaMa, ~0.6 GB without), keeping 3 GB for the rest of the system"""
    if n_jobs < 3: return 1
    import vhs_models as VM
    per = 1400 if (VM.available(VM.HQ) or VM.available(VM.LAMA)) else 650; free = _free_ram_mb()
    by_ram = 6 if free is None else max(1, int((free - 3000) // per))
    return max(1, min((os.cpu_count() or 2) - 1, 6, n_jobs, by_ram))

def _worker_init(counter=None):
    import cv2; cv2.setNumThreads(1)                                    # the pool is the parallelism; cv2's own threads would oversubscribe the cores
    if counter is not None:                                             # live test 2026-11-26: staggered start, so the workers do not all cold-load the libraries + models from disk at the same instant (the owner's PC froze on the first batch)
        with counter.get_lock(): i_ = counter.value; counter.value += 1
        time.sleep(min(i_ * .8, 4.))

def _worker_run(ij):
    return ij[0], run_job(ij[1])

def run_jobs(jobs, workers=None, on_done=None):
    """results in job order. workers>1 -> process pool (processes, not threads: the engine keeps per-render state in module globals); on_done(done, total) after each finished job"""
    workers = auto_workers(len(jobs)) if workers is None else max(1, min(int(workers), len(jobs) or 1)); res = [None] * len(jobs); done = 0
    if workers <= 1:
        for i, job in enumerate(jobs):
            res[i] = run_job(job); done += 1
            if on_done: on_done(done, len(jobs))
        return res
    ctx_ = multiprocessing.get_context('spawn')
    with ctx_.Pool(workers, initializer=_worker_init, initargs=(ctx_.Value('i', 0),)) as pool:
        for i, r in pool.imap_unordered(_worker_run, list(enumerate(jobs)), chunksize=1):
            res[i] = r; done += 1
            if on_done: on_done(done, len(jobs))
    return res

def main(argv):
    arg = lambda k: argv[argv.index(k) + 1] if k in argv else None
    def emit(text):                                                     # stdout always; with --result PATH also an (atomic) file - a Lua caller that cannot capture stdout reads the file
        print(text)
        if arg('--result'): tmp = arg('--result') + '.tmp'; open(tmp, 'w', encoding='utf8').write(text); os.replace(tmp, arg('--result'))
    if '--version' in argv: emit(VERSION); return 0
    if '--presets' in argv:
        pp = os.path.join(v.RES_DIR, 'presets.json'); emit(open(pp, encoding='utf8').read() if os.path.exists(pp) else '{}'); return 0
    if '--options' in argv:
        o = options()
        if arg('--for-job'): o['for_job'] = for_job(json.load(open(arg('--for-job'), encoding='utf8')))
        emit(json.dumps(o)); return 0
    def dump(path, obj):
        if path: tmp = path + '.tmp'; open(tmp, 'w', encoding='utf8').write(json.dumps(obj)); os.replace(tmp, path)          # atomic: a poller never reads half a file
    if '--job' in argv:
        job = json.load(open(arg('--job'), encoding='utf8')); r = run_job(job); dump(arg('--result'), r); print(json.dumps(r)); return 0 if r['ok'] else 1
    if '--batch' in argv:
        jobs = [j for jb in json.load(open(arg('--batch'), encoding='utf8')) for j in expand_variants(jb)]
        res = run_jobs(jobs, int(arg('--workers')) if arg('--workers') else None, lambda d, t: dump(arg('--progress'), dict(done=d, total=t)))
        dump(arg('--result'), res); print(json.dumps(dict(done=len(res), failed=sum(1 for r in res if not r['ok'])))); return 0
    if '--serve' in argv:
        print(json.dumps(dict(ready=True, version=VERSION)), flush=True)
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            try: job = json.loads(line)
            except Exception as e: print(json.dumps(dict(ok=False, error=f'bad json: {e}')), flush=True); continue
            if job.get('cmd') == 'quit': break
            print(json.dumps(run_job(job)), flush=True)
        return 0
    print(__doc__); return 2

if __name__ == '__main__': multiprocessing.freeze_support(); sys.exit(main(sys.argv[1:]))
