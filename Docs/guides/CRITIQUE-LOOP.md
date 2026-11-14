# The critique loop (how v2 got built)

Distilled from the v2 build (rounds 26-38 in `history/IDEAS-AND-FEEDBACK.md`). The older session-2 version is `history/REVIEW-WORKFLOW.md` (still has the rubric and the detector measurements). Generating is cheap (0.4-1.3 s per cover); **judging is the work**.

## The loop (one round)
1. **Generate a set that can expose the problem**, not a single favourite: the same family over 6-8 very different games, or the same game over all families, or the same seed over one changed variable. Use `review_sheet.py` (items JSON -> one labelled sheet) at scale .3-.5 for scanning, 1.0 only for the one or two covers being judged.
2. **Look, then write the verdict before touching code.** Name covers by caption, say what is wrong in design terms (not "bad"), and group findings by *cause* (a helper, a family, a rule), never by instance.
3. **Fix the cause once**, in the shared helper where possible (a helper fixes 16 families; a patch fixes one). Prefer a small deterministic rule over a tuning knob.
4. **Re-render the same set** and compare against the previous sheet. If the fix helped one case and hurt another, the rule is wrong: adjust the rule, not the case.
5. **Lint**: `lintrun.py --variants 4` on the natural corpus (must stay at the known findings) and `VHS_LINT_FAMILY=<fam> lintrun.py --labels` on every family touched (forces label stress).
6. **Parity**: deliberate look change -> `rebaseline.py` then `rebaseline.py --check`; speed-only change -> `--check` alone and aim for maxdiff 0.
7. **Log**: a round entry in `history/IDEAS-AND-FEEDBACK.md` (what was wrong, the cause, the fix, what is still open) and the state memo. Send the sheet to the owner.
8. **Escalate taste calls** with the candidates side by side and a recommendation; never silently ship a look the owner has not seen.

## What made it fast and good
- **Sweep the whole matrix at least once.** Every bug that survived 30 rounds (typecard titles, spines not matching faces, bursts on titles, pinned families doubling the title) was found the first time all 33 families were rendered on several games. Do a full-matrix sheet at every milestone.
- **Measure when the eye is unsure.** Numeric audits (`face / spine colour distance`, lint counts, parity maxdiff, bench ms/cover) turn "looks off" into a before / after number. The eye finds the problem, the number proves the fix.
- **Cheap forced stress.** An env var that pins a family corpus-wide (`VHS_LINT_FAMILY`) or a style override turns every capsule into a test for that family's edge cases.
- **Fix at the right layer.** Colour agreement belongs in a post-pass reading the printed face, not in 30 builders; format marks belong in one pooled pass keyed by a registered rect; overlap belongs in the registry.
- **Try, look, revert.** Several ideas were rejected after a render (ungated inpaint left a white slab, lint exemption did nothing, a perf tweak changed grain). Keep the experiment in `Build/rm2/` as a patch script so it can be re-applied or dropped.
- **Parity is a ratchet.** Baselines are re-saved only after a *look* change the owner has accepted, so any unintended change shows up as a failing check.

## Critique rubric (the checks every cover gets)
Clipping (faces / logos cut by a bar, window or badge) - covered content (stickers on the title or face) - duplicate text (baked and typeset title) - overflow / legibility (4.5:1, nothing mid-word at the edge) - art presence (the picture carries the cover) - sense of placement (every element has a reason, aligned to an edge or axis) - hierarchy (picture, title, metadata; <= 3 type sizes) - variety (neighbours on a shelf differ in layout AND damage) - believability (wear removes ink, one light direction, no repeated identical damage) - print honesty (would this plausibly exist as a printed sleeve?). Judge by what is hidden, not by overall look.

## Habits that kept it honest
- Read the lint and the sheet; never claim "fixed" from the code alone.
- Say what was *not* verified (thumbnails only, one game only, pinned-only).
- Do not run two heavy jobs against the same parity check (`--check` runs alone).
- No destructive cleanup without the owner's yes (corpus renders, models).
