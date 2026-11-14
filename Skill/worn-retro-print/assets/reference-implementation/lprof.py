#!/usr/bin/env python3
"""Line-level profile of chosen engine functions over corpus covers.   python lprof.py render corner_wear [--only 620 105600]
(needs `pip install line_profiler`; prints per-line % time for each named vhs_engine function)"""
import os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from line_profiler import LineProfiler
import bench, vhs_engine as v
a = sys.argv[1:]; only = [int(x) for x in a[a.index('--only') + 1:]] if '--only' in a else None; names = [x for x in a if not x.startswith('--') and not x.isdigit()]
ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(bench.ROOT + '/capsules/*.jpg'))
if only: ids = [i for i in ids if i in only]
bench.one((ids[0], 0)); lp = LineProfiler()
for nm in names: lp.add_function(getattr(v, nm))
lp.enable()
for i in ids: bench.one((i, 0))
lp.disable(); lp.print_stats(output_unit=1e-3, stripzeros=True)
