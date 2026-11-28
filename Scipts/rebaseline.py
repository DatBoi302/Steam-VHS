#!/usr/bin/env python3
"""One command for the parity loop I kept typing: python rebaseline.py [--check]
  default  = re-save the parity baselines after a deliberate LOOK change:
             corpus (24 capsules, no logo / hero: the plain-capsule path) at seed offsets 0 / 100 / 200 -> Build/baseline, baseline_s100, baseline_s200
             ref55 (50 reference games WITH logo / hero / icon: the plugin's usual path, Issues T1) at offset 0 -> Build/baseline_ref55
  --check  = compare against them after a SPEED-only change (tol 1) and print one verdict line"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.normpath(os.path.join(HERE, '..', 'Build'))
chk = '--check' in sys.argv; bad = 0
for set_, off, d in (('corpus', 0, 'baseline'), ('corpus', 100, 'baseline_s100'), ('corpus', 200, 'baseline_s200'), ('ref55', 0, 'baseline_ref55')):
    cmd = [sys.executable, os.path.join(HERE, 'bench.py'), '--set', set_, '--seed-offset', str(off), '--workers', '6', '--compare' if chk else '--save', os.path.join(B, d)]
    r = subprocess.run(cmd, capture_output=True, text=True); last = (r.stdout.strip().splitlines() or ['?'])[-1]; print(f'{set_} offset {off}: {last}'); bad |= r.returncode
print('PARITY OK' if chk and not bad else 'PARITY FAIL' if chk else 'baselines re-saved'); sys.exit(bad)
