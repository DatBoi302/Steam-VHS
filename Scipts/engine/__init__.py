"""The engine package (codebase pass, Docs/CODEBASE-PASS.md).

vhs_engine.py is the facade every caller imports (sidecar, tools, the frozen exe): it re-exports every name from here.
Where things live: Docs/guides/PIPELINE.md (order of operations) and the docstring at the top of each module.

READING an engine name through vhs_engine is always fine. SETTING one (a tunable, a dev switch, a monkeypatched
function) must go through tune(): a plain `vhs_engine.X = ...` only rebinds the facade's copy, and the module that
actually reads X never sees it. tests/test_external_writes.py fails on any script that writes the old way.
"""
import sys

__all__ = ['tune', 'source_files', 'source']


def source_files():
    """every file the engine's code lives in: engine/*.py, engine/families/*.py, then the facade vhs_engine.py"""
    import glob, os
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(glob.glob(os.path.join(here, '*.py'))) + sorted(glob.glob(os.path.join(here, 'families', '*.py'))) + [os.path.join(os.path.dirname(here), 'vhs_engine.py')]


def source(drop_imports=True):
    """the engine's code as ONE text, for tools that used to read vhs_engine.py (variable registry, API doc, symbol audit).
    drop_imports blanks every import statement, so counting a name's uses gives the same number as in the old single file."""
    import ast
    parts = []
    for p in source_files():
        text = open(p, encoding='utf-8').read()
        if drop_imports:
            lines = text.split('\n')
            imps = [n for n in ast.walk(ast.parse(text)) if isinstance(n, (ast.Import, ast.ImportFrom))]
            for n in sorted(imps, key=lambda n: (n.lineno, n.col_offset), reverse=True):      # replace the import by `pass` (keeps `a; import b; c` valid)
                a, b = n.lineno - 1, n.end_lineno - 1
                tail = lines[b][n.end_col_offset:]
                lines[a] = lines[a][:n.col_offset] + 'pass' + tail
                for i in range(a + 1, b + 1): lines[i] = ''
            text = '\n'.join(lines)
        parts.append(text)
    return '\n'.join(parts)


def _engine_modules():
    return [m for k, m in list(sys.modules.items()) if m is not None and (k == 'vhs_engine' or k == 'engine' or k.startswith('engine.'))]


def tune(name, value):
    """Set engine attribute `name` to `value` in every engine module that holds the same binding (the defining module,
    the facade, and every module that imported it by name). Returns the old value, so `old = tune(n, v) ... tune(n, old)`
    restores it. Raises AttributeError for a name no engine module has."""
    mods = [m for m in _engine_modules() if name in vars(m)]
    if not mods: raise AttributeError(f'no engine module defines {name!r}')
    ref = next((m for m in mods if m.__name__ == 'vhs_engine'), mods[0])
    old = vars(ref)[name]
    owners = [m for m in mods if vars(m)[name] is old]
    for m in owners: setattr(m, name, value)
    return old
