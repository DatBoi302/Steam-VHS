"""Rewrite old vhs_engine.py line anchors in table cells of PIPELINE.md / AD-MAP.md to engine file:line (step 4).
A cell is rewritten only if it holds nothing but line numbers / ranges ('4386', '4411-4427', '3500, 3503')."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
lm = {int(k): v for k, v in json.load(open(os.path.join(HERE, 'linemap.json'))).items()}
def near(n):
    for d in range(0, 6):
        if n + d in lm: return lm[n + d]
        if n - d in lm: return lm[n - d]
    raise KeyError(n)
def short(f): return f.replace('engine/', '')
def one(tok):
    a, _, b = tok.partition('-')
    fa, la = near(int(a))
    if not b: return f'{short(fa)}:{la}'
    fb, lb = near(int(b))
    return f'{short(fa)}:{la}-{lb}' if fa == fb else f'{short(fa)}:{la} .. {short(fb)}:{lb}'
CELL = re.compile(r'^\s*\d{2,4}(-\d{2,4})?(\s*,\s*\d{2,4}(-\d{2,4})?)*\s*$')
for doc in sys.argv[1:]:
    p = os.path.join(ROOT, doc); out, n, cols = [], 0, set()
    for line in open(p, encoding='utf-8').read().split('\n'):
        if not line.startswith('|'): cols = set()
        elif not cols and not line.startswith('|-'):           # a table's header row: which columns hold anchors
            cols = {i for i, c in enumerate(line.split('|')) if c.strip().lower() in ('anchor', 'where')} or {-1}
        elif line.startswith('|') and not line.startswith('|-'):
            cells = line.split('|')
            for i, c in enumerate(cells):
                if i in cols and CELL.match(c):
                    cells[i] = ' ' + ', '.join(one(t.strip()) for t in c.split(',')) + ' '; n += 1
            line = '|'.join(cells)
        out.append(line)
    open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(out)); print(doc, n, 'anchors rewritten')
