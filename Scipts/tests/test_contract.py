"""The plugin / sidecar / dev tools contract: what they read from the engine must still exist, and `--options` must not change by accident.
The refactor keeps `vhs_engine.py` as a facade, so these two checks are what proves 'nothing the outside uses has moved'.
After a DELIBERATE interface change: `python Scipts/tests/make_contract.py`, review the diff, and log it in FLAGS-AND-CONTROLS.md."""
import os, json, subprocess, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..'))

def test_every_name_the_outside_uses_still_exists():
    missing = []
    for line in open(os.path.join(HERE, 'contract_names.txt'), encoding='utf-8').read().split():
        m, n = line.split('.', 1)
        if not hasattr(importlib.import_module(m), n): missing.append(line)
    assert not missing, missing

def test_options_json_is_unchanged():
    want = json.load(open(os.path.join(HERE, 'contract_options.json'), encoding='utf-8'))
    r = subprocess.run([sys.executable, os.path.join(SC, 'vhs_sidecar.py'), '--options'], capture_output=True, text=True, cwd=SC)
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert json.loads(json.dumps(got, sort_keys=True)) == want

def test_every_style_schema_row_is_a_style_field(v):
    from dataclasses import fields
    names = {f.name for f in fields(v.Style)}; POOL_LEVEL = {'labels_max', 'meta_use'}            # schema rows that steer the art director's pool / the job, not a Style field (found 2026-11-22; the plugin still builds controls for them)
    bad = [r['field'] for r in v.STYLE_SCHEMA if r['field'] not in names and r['field'] not in POOL_LEVEL]
    assert not bad, bad
