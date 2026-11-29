"""Generate Docs/guides/PLUGIN-FLAGS-FULL.md: EVERYTHING the plugin agent needs to rebuild the options menu, from the sidecar's own `--options`
(so it can never drift): CLI flags, environment switches, job fields, pool fields, the player controls (id / group / label / kind / values / which cover types honour it),
the engine style fields, and every enum. Run after any flag / control / style-field change:  python Scipts/dev/plugin_flags.py
(`lab.py docs` does NOT run it; the flag ledger Docs/guides/FLAGS-AND-CONTROLS.md stays the dated change log.)"""
import os, sys, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); ROOT = os.path.normpath(os.path.join(SC, '..')); OUT = os.path.join(ROOT, 'Docs', 'guides', 'PLUGIN-FLAGS-FULL.md')

CLI = [
    ('--version', 'prints the sidecar version string'),
    ('--options [--for-job job.json] [--result f]', 'the machine-readable menu: families, profiles, labels, frames, spines, bands, grounds, stripes, grades, lockups, motifs, layouts, logo modes, art sources, family weights, the style `schema`, the player `controls` + `by_family` grey-out map, the `presets`. With `--for-job` it adds `for_job`: per-game availability (no logo, no hero, no clear character ...) with a reason string to show as a tooltip. Also `facts.models` (which optional models are installed). Call it again after a model download / delete'),
    ('--presets [--result f]', 'the wear (Pristine / Average / Poor / All) and crowding presets only'),
    ('--job job.json [--result r.json]', 'render one job'),
    ('--batch jobs.json --result r.json [--progress p.json] [--workers N]', 'render many; `progress.json` = {done,total} rewritten atomically after each job; variants are expanded here'),
    ('--serve', 'JSON lines on stdin / stdout, long-running (not needed from Lua)'),
    ('--result FILE', 'a Lua caller that cannot capture stdout reads the JSON from this file (written via .tmp + rename)'),
]
ENV = [
    ('VHS_MODELS', 'folder holding the optional / bundled .onnx models (default: `Models` beside the exe)'),
    ('VHS_MODELS_CACHE', 'where model-derived caches (cut-outs, fills) are kept'), ('VHS_MODELS_THREADS', 'onnxruntime thread count'),
    ('VHS_RES_DIR / VHS_ASSET_DIR / VHS_FONT_DIR', 'resources / assets / fonts folders (default: beside the exe: `resources`, `assets`, `fonts`)'),
    ('VHS_CUTOUT', '`standard` (U-2-Netp) or `best` (BiRefNet, optional download; same as `job.cutout_model`)'),
    ('VHS_FILLMODEL', 'title paint-out model: `migan` (bundled) or `lama` (optional download; same as `job.fill_model`)'),
    ('VHS_SUBJECT / VHS_FOCUS / VHS_TITLE_DETECT / VHS_OCRSCAN / VHS_INPAINT / VHS_DEPTH / VHS_DEPTHMODEL', '1 / 0 switches for subject masks, focus avoidance, baked-title detection, OCR title scan, title paint-out, depth effects (A/B and fallbacks; all default on)'),
    ('VHS_RENTAL_STICKER', '0 removes the peeling rental sticker everywhere'),
    ('VHS_FILL_GRAIN / VHS_CALM_LAMA / VHS_STENCIL_LOCAL / VHS_EXACT_*', 'dev tuning switches; leave at defaults'),
]
JOB = [
    ('id', 'string, echoed in the result'), ('capsule', 'path to the 600x900 source picture'), ('out', 'path of the PNG to write'),
    ('seed', 'int; the real appid => the same game gives the same cover every time. Re-roll = appid + n'),
    ('meta', '{title, subtitle, dev, publisher, year, tags[], all_tags[], badge, slogan, rating, score "97|CRITIC SCORE", catno, runtime, emblem, appid}. Send only real values: a placeholder studio ("Unknown Studio") is treated as none. NEVER invent data: made-up marks (prices, awards, "rental only") are opt-in through the `invented_marks` control'),
    ('meta_use', 'list of meta keys the engine may print (the Data control); omit for all'),
    ('assets', '{logo, hero, icon, studio_avatar, studio_logo}: file paths'), ('scan', '{title:[[x0,y0,x1,y1] normalised]} baked-title boxes if the plugin knows them (the engine also detects them itself)'),
    ('style', '"auto" or a partial dict of the style fields below; missing keys are drawn by the art director (determinism kept)'),
    ('pool', 'what the art director may draw from (see the pool table)'), ('controls', '{control_id: value}: the player controls; folded into pool / style / meta_use / cutout_model by `controls.merge_job`; explicit `style` / `pool` win'),
    ('variants', 'int: render N covers (seed + 0..N-1) from one job'), ('cutout_model', '`standard` | `best`'), ('fill_model', '`migan` | `lama`'),
]
POOL = [
    ('families', 'allowed cover types (one entry pins it)'), ('profiles', 'allowed wear profiles (mint, nearmint, rental, sunned, basement, sealed)'), ('wear', '[lo, hi] wear amount range'),
    ('labels', 'allowed stickers (a label named here may be drawn even if it is a made-up mark)'), ('labels_max', 'most stickers'), ('claims', 'true = made-up marks allowed (the `invented_marks` control)'),
    ('frames', 'allowed borders'), ('band', 'pristine | average | poor (the Condition preset)'), ('busy', 'crowding 0..1 or [lo, hi]'), ('extras_mult', 'multiplier on face extras'),
    ('curve', '`director` (weights by artwork) or `flat` (even odds)'), ('lock', '{style field: value} applied last'),
]


def md_table(rows, head): return '| ' + ' | '.join(head) + ' |\n|' + '---|' * len(head) + '\n' + '\n'.join('| ' + ' | '.join(str(c).replace('|', '\\|').replace('\n', ' ') for c in r) + ' |' for r in rows) + '\n'


def main():
    o = json.loads(subprocess.run([sys.executable, os.path.join(SC, 'vhs_sidecar.py'), '--options'], capture_output=True, text=True, encoding='utf-8').stdout); L = []
    L.append(f"# Plugin agent: the full flag and menu reference (generated)\n\nGenerated by `python Scipts/dev/plugin_flags.py` from `vhs_sidecar.exe --options` (engine {o['version']}). Do not edit by hand; the dated change log is `FLAGS-AND-CONTROLS.md`. Install notes: `PLUGIN-AGENT-START-HERE.md`.\n")
    L.append('## 1. Command line\n' + md_table(CLI, ['flag', 'what it does']))
    L.append('## 2. Environment switches\n' + md_table(ENV, ['variable', 'effect']))
    L.append('## 3. Job fields (`--job` / `--batch` / `--serve`)\n' + md_table(JOB, ['field', 'meaning']))
    L.append('## 4. `pool` fields\n' + md_table(POOL, ['field', 'meaning']))
    c = o['controls']; by = c['by_family']; fams = list(by)
    rows = []
    for ct in c['controls']:
        vals = ', '.join(f"`{v['id']}` ({v['label']})" for v in ct.get('values', [])) if ct.get('values') else (f"range {ct['range']}" if ct.get('range') else (', '.join(map(str, ct['values_from'])) if isinstance(ct.get('values_from'), list) and ct['values_from'] and len(str(ct['values_from'])) < 200 else ''))
        ok = [f for f in fams if ct['id'] in by[f]]; honour = 'all cover types' if len(ok) == len(fams) else (', '.join(ok) if ok else 'none')
        rows.append((f"`{ct['id']}`", ct['group'], ct['label'], ct['kind'], vals, ', '.join(ct.get('replaces', [])), honour, ct.get('hint', '')))
    L.append('## 5. Player controls (the options menu)\nOne row = one control. `replaces` = the engine fields it sets (a control and its raw field are alternatives). `honoured by` = cover types where it does anything: grey the control out for others (`by_family[family][control]` is a value list or true). Per game, `--options --for-job` adds availability with a reason.\n\n' + md_table(rows, ['id', 'group', 'label', 'kind', 'values', 'replaces', 'honoured by', 'hint']))
    L.append('Presets (Condition / Crowding):\n\n' + md_table([(k, p['id'], p['label'], p.get('desc', '')) for k, ps in o['presets'].items() if isinstance(ps, list) for p in ps if isinstance(p, dict)], ['preset', 'id', 'label', 'meaning']))
    rows = [(f"`{s['field']}`", s.get('group', ''), s.get('kind', ''), s.get('values', ''), s.get('families', '*'), s.get('tier', ''), s.get('label', '')) for s in o['schema']]
    L.append('## 6. Engine style fields (`job.style`)\n`values` names an enum in section 7. `families` = the cover types that read the field (`*` = all).\n\n' + md_table(rows, ['field', 'group', 'kind', 'values', 'cover types', 'tier', 'label']))
    enums = [(k, ', '.join(f'`{x}`' if not isinstance(x, dict) else '`' + str(x.get('id', x)) + '`' for x in v)) for k, v in o.items() if isinstance(v, list) and k not in ('schema', 'size') and v and not isinstance(v[0], list)]
    L.append('## 7. Enums\n' + md_table(enums, ['name', 'values']))
    L.append('## 8. Cover-type weights (director)\n' + md_table(sorted(o['family_weights'].items(), key=lambda kv: -kv[1] if isinstance(kv[1], (int, float)) else 0), ['cover type', 'weight']))
    open(OUT, 'w', encoding='utf-8').write('\n'.join(L)); print(OUT, sum(len(x) for x in L), 'chars')


if __name__ == '__main__': main()
