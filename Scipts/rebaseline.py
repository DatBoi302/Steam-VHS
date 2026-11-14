#!/usr/bin/env python3
"""One command for the parity loop I kept typing: python rebaseline.py [--check]
  default  = re-save the three parity baselines (seed offsets 0 / 100 / 200 -> Build/baseline, baseline_s100, baseline_s200) after a deliberate LOOK change
  --check  = compare against them after a SPEED-only change (tol 1) and print one verdict line"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.normpath(os.path.join(HERE, '..', 'Build'))
chk = '--check' in sys.argv; bad = 0
for off, d in ((0, 'baseline'), (100, 'baseline_s100'), (200, 'baseline_s200')):
    cmd = [sys.executable, os.path.join(HERE, 'bench.py'), '--seed-offset', str(off), '--workers', '6', '--compare' if chk else '--save', os.path.join(B, d)]
    r = subprocess.run(cmd, capture_output=True, text=True); last = (r.stdout.strip().splitlines() or ['?'])[-1]; print(f'offset {off}: {last}'); bad |= r.returncode
print('PARITY OK' if chk and not bad else 'PARITY FAIL' if chk else 'baselines re-saved'); sys.exit(bad)
