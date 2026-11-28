"""Regenerate the plugin-facing contract snapshots (run on purpose, after a DELIBERATE interface change, then review the diff):
  python Scipts/tests/make_contract.py
Writes: contract_names.txt  every name any script in Scipts/ reads from vhs_engine / vhs_models / wear_decals (found by parsing the import alias)
        contract_options.json  `vhs_sidecar --options` (families, style schema, controls) = what the plugin builds its UI from"""
import os, sys, ast, glob, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); sys.path.insert(0, SC)
MODS = ('vhs_engine', 'vhs_models', 'wear_decals')

def used_names():
    out = {m: set() for m in MODS}
    for f in glob.glob(os.path.join(SC, '*.py')) + glob.glob(os.path.join(SC, 'dev', '*.py')):
        try: t = ast.parse(open(f, encoding='utf-8').read())
        except Exception: continue
        alias = {}
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in MODS: alias[a.asname or a.name] = a.name
            elif isinstance(n, ast.ImportFrom) and n.module in MODS:
                for a in n.names: out[n.module].add(a.name)
        for n in ast.walk(t):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias: out[alias[n.value.id]].add(n.attr)
    return out

if __name__ == '__main__':
    import importlib
    names = used_names(); lines = []
    for m in MODS:
        mod = importlib.import_module(m)
        for n in sorted(names[m]):
            if hasattr(mod, n): lines.append(f'{m}.{n}')      # (a name that is no longer there is caught below, never dropped silently)
    cn = os.path.join(HERE, 'contract_names.txt'); prev = set(open(cn, encoding='utf-8').read().split()) if os.path.exists(cn) else set()
    gone = sorted(prev - set(lines))
    if gone and '--accept-removals' not in sys.argv: raise SystemExit('REFUSED: these names were in the contract and are no longer in the engine (a caller may still use them): %s. Restore them, or re-run with --accept-removals after the plugin side agrees.' % gone)
    open(cn, 'w', encoding='utf-8').write('\n'.join(lines) + '\n'); print(len(lines), 'names;', 'added', sorted(set(lines) - prev))
    r = subprocess.run([sys.executable, os.path.join(SC, 'vhs_sidecar.py'), '--options'], capture_output=True, text=True, cwd=SC)
    d = json.loads(r.stdout.strip().splitlines()[-1]); open(os.path.join(HERE, 'contract_options.json'), 'w', encoding='utf-8').write(json.dumps(d, indent=1, sort_keys=True)); print('options keys', sorted(d))
