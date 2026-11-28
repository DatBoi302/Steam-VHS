"""The owner's live-test ritual as ONE command: N random games never seen before x V gens each, AD-deterministic, every gen a full-size single PNG.
  python Scipts/dev/live_trio.py [--games 3] [--gens 4] [--roll 7] [--run NAME]
'Never seen' = not in Docs/Corpus/capsules, not in any earlier Review/live run, not in the ref55 set. --roll changes the dice (default: clock).
Writes Review/live/<run>/<appid>_<seed>.png (+ sheet.png, a safety overview only: judge from the singles) and prints the picked games."""
import os, sys, re, glob, time, random, subprocess, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)

def seen():
    s = set()
    for p in glob.glob(os.path.join(ROOT, 'Docs', 'Corpus', 'capsules', '*.jpg')): s.add(os.path.splitext(os.path.basename(p))[0])
    for p in glob.glob(os.path.join(ROOT, 'Review', 'live', '*', '*.png')):
        m = re.match(r'(\d+)_', os.path.basename(p))
        if m: s.add(m.group(1))
    for p in glob.glob(os.path.join(ROOT, 'Build', 'baseline_ref55', '*')):
        m = re.match(r'(\d+)', os.path.basename(p))
        if m: s.add(m.group(1))
    return {int(x) for x in s}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--games', type=int, default=3); ap.add_argument('--gens', type=int, default=4)
    ap.add_argument('--roll', type=int); ap.add_argument('--run'); a = ap.parse_args()
    import live_sample
    pool = sorted(set(live_sample.library()) - seen()); roll = a.roll if a.roll is not None else int(time.time()) % 100000
    ids = random.Random(roll).sample(pool, min(a.games, len(pool)))
    run = a.run or f'trio_{roll}'
    print(f'roll {roll}: {len(pool)} unseen games in the library; picked {ids}; run {run}', flush=True)
    cmd = [sys.executable, os.path.join(HERE, 'live_sample.py'), '--variants', str(a.gens), '--run', run, '--seed', '1']
    for i in ids: cmd += ['--appid', str(i)]
    sys.exit(subprocess.call(cmd))

if __name__ == '__main__': main()
