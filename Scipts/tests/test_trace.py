"""The per-stage trace of render() (codebase pass step 6) and the docs generated from the code.
A trace call only records values already computed (no random draw); pixel parity proves it, these tests keep its shape honest."""
import os, sys


def test_every_stage_has_exactly_one_trace_call_and_one_row():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'dev')); import engine_map as EM
    from engine.pipeline import STAGES
    sites = [s for s, _ in EM.trace_sites()]
    assert len(sites) == len(set(sites)), 'a stage traced twice'
    assert sites == list(STAGES), 'STAGES order / names differ from the trace() calls in render()'


def test_trace_follows_the_render_order_and_restarts_each_render(v, render_cover, corpus_ids):
    from engine.pipeline import STAGES
    render_cover(corpus_ids[0]); a = [s for s, _ in v.TRACE]
    render_cover(corpus_ids[1]); b = [s for s, _ in v.TRACE]
    assert a == b == list(STAGES)                           # one entry per stage, never cumulative across renders


def test_generated_docs_are_current():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'dev')); import engine_map as EM
    assert not EM.stale(), 'run: python Scipts/dev/engine_map.py'
