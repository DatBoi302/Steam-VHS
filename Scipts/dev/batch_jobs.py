#!/usr/bin/env python3
"""Batch job runner lever: read a JSON list of job specs and execute them.

Usage:
  python Scipts/dev/batch_jobs.py run --jobs jobs.json [--filter appid=636930 --filter family=colorspine] [--verbose]

  python Scipts/dev/batch_jobs.py inspect --jobs jobs.json --appid 636930

The JSON file must be a list of job specifications, each matching the structure used by `vhs_sidecar.run_job`:
  [
    {"id": "636930", "capsule": "capsule.json", "assets": {"logo": "logo.png"}, "meta": {...}, "seed": 12345, "style": {...}, "out": "cover.png"}
  ]

Filters: --filter appid=X (only jobs with id == X) or --filter family=Y (only jobs whose style.family == Y). Can be given multiple times.

On success prints one line per job (id, family, seed, out, time) and exits 0. On the first failure prints the error and exits 1.
"""

import os, sys, json, time, argparse
from pathlib import Path

SC = Path(__file__).resolve().parent.parent  # project root
sys.path.insert(0, str(SC))

import vhs_sidecar as S


def load_jobs(path):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    if isinstance(data, dict):
        raise SystemExit('jobs file must be a JSON list of job dicts')
    return data


def apply_filters(jobs, filters):
    for f in filters:
        if '=' not in f:
            raise SystemExit(f'bad filter {f!r}, expected key=value')
        key, val = f.split('=', 1)
        if key == 'appid':
            jobs = [j for j in jobs if str(j.get('id')) == val]
        elif key == 'family':
            jobs = [j for j in jobs if j.get('style', {}).get('family') == val]
        else:
            raise SystemExit(f'unknown filter {key!r}')
    return jobs


def run_one(job):
    t0 = time.time()
    try:
        result = S.run_job(job)
        dt = time.time() - t0
        if not result.get('ok'):
            return {'ok': False, 'id': job.get('id'), 'error': result.get('error', 'unknown')}
        return {'ok': True, 'id': job.get('id'), 'family': job.get('style', {}).get('family', 'unknown'),
                'seed': job.get('seed'), 'out': job.get('out'), 'time': f'{dt:.1f}s'}
    except Exception as e:
        return {'ok': False, 'id': job.get('id', '?'), 'error': repr(e)}


def cmd_run(args):
    jobs = load_jobs(args.jobs)
    jobs = apply_filters(jobs, args.filter)
    if args.verbose:
        print(f'filtered to {len(jobs)} job(s)')
    for job in jobs:
        r = run_one(job)
        if r['ok']:
            print(f"{r['id']} family={r['family']} seed={r['seed']} out={r['out']} {r['time']}")
        else:
            print(f"ERROR {r['id']}: {r['error']}", file=sys.stderr)
            sys.exit(1)
    if not jobs:
        print('no jobs matched filters', file=sys.stderr)
        sys.exit(1)


def cmd_inspect(args):
    # inspect each job via the existing inspect_cover.py (single cover) - kept simple: loop and run
    from inspect_cover import inspect_cover
    jobs = load_jobs(args.jobs)
    jobs = apply_filters(jobs, args.filter if hasattr(args, 'filter') else [])
    for job in jobs:
        try:
            res = inspect_cover(job)
            print(f"{job.get('id')}: {res}")
        except Exception as e:
            print(f"ERROR {job.get('id')}: {e}", file=sys.stderr)
            sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description='Batch job runner lever')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p_run = sub.add_parser('run', help='Run jobs from a JSON file')
    p_run.add_argument('--jobs', required=True)
    p_run.add_argument('--filter', action='append', default=[], help='appid=X or family=Y (repeatable)')
    p_run.add_argument('--verbose', action='store_true')
    p_ins = sub.add_parser('inspect', help='Inspect jobs (calls inspect_cover.py)')
    p_ins.add_argument('--jobs', required=True)
    p_ins.add_argument('--filter', action='append', default=[])
    args = parser.parse_args()
    if args.cmd == 'run':
        cmd_run(args)
    elif args.cmd == 'inspect':
        cmd_inspect(args)


if __name__ == '__main__':
    main()
