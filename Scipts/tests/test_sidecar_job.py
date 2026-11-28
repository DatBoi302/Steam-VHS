"""The plugin's real entry point: one sidecar job end to end (vhs_sidecar.run_job), not just the engine.
Found 2026-11-23: every damaged cover crashed in run_job (used.wear built with two 'wear' keys) and no test ran a job."""
import os, sys


def _job(tmp_path, corpus_ids, profile):
    corpus = os.path.join(os.path.dirname(__file__), '..', '..', 'Docs', 'Corpus', 'capsules'); i = corpus_ids[0]
    return dict(id=profile, capsule=os.path.normpath(os.path.join(corpus, f'{i}.jpg')), out=str(tmp_path / f'{profile}.png'), seed=i,
                meta=dict(title='TEST GAME', appid=i), style=dict(profile=profile))


def test_damaged_and_then_sleeved_job_report_their_own_wear(tmp_path, corpus_ids):
    sys.argv = ['x']; import vhs_sidecar as S
    r = S.run_job(_job(tmp_path, corpus_ids, 'rental'))
    assert r['ok'], r.get('error')
    w = r['used']['wear']
    assert {'profile', 'wear', 'dmg', 's', 'kinds', 'forced', 'where'} <= set(w)          # the documented used.wear contract (FLAGS-AND-CONTROLS)
    assert w['profile'] == 'rental' and w['dmg'] > 0                                       # the decal pool ran (the path that crashed)
    r2 = S.run_job(_job(tmp_path, corpus_ids, 'sealed'))
    assert r2['ok'], r2.get('error')
    assert r2['used']['wear']['kinds'] == [] and r2['used']['wear']['profile'] == 'sealed'   # sleeved: no decals, and not the previous job's
    assert os.path.exists(r2.get('out') or str(tmp_path / 'sealed.png'))
