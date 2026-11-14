# Critique loop (the part that made the output good)

Generating is cheap (0.4-1.3 s per cover); **judging is the work**. This is the loop that took the engine from "decent" to "the owner is speechless" over ~40 rounds. It is domain-free: swap "cover" for any generated artefact.

## One round
1. **Generate a set that can expose the problem**, never a single favourite: one family over 6-8 very different sources, or one source over every family, or one seed over one changed variable. One labelled contact sheet (items JSON -> sheet), scale .3-.5 to scan, 1.0 for the one or two covers being judged.
2. **Look, then write the verdict before touching code.** Name items by caption; say what is wrong in design terms; group findings by *cause* (a helper, a family, a rule), not by instance.
3. **Fix the cause once, at the shared layer** (a helper fixes 16 families; a patch fixes one). Prefer a small deterministic rule over a tuning knob.
4. **Re-render the same set** and compare with the previous sheet. If a fix helps one case and hurts another, the rule is wrong, not the case.
5. **Lint** the natural corpus (must stay at the known findings) and every touched family under *forced stress* (a switch that pins one family corpus-wide, labels on).
6. **Parity**: deliberate look change -> re-save baselines, then check; speed-only change -> check alone and demand bit-identical output.
7. **Log** the round (what was wrong, the cause, the fix, what is still open) and send the sheet to the owner. **Escalate taste calls** with candidates side by side and a recommendation.

## Why it worked
- **Sweep the whole matrix at every milestone.** Every bug that survived 30 rounds (overprinting two-line titles, spines that did not match their faces, bursts sitting on titles, pinned families doubling the title) appeared the first time every family was rendered on several sources. Do the full matrix, not the favourites.
- **Measure when the eye is unsure.** Numeric audits (face/spine colour distance, lint counts, parity maxdiff, ms per cover) turn "looks off" into a before/after number. The eye finds it, the number proves the fix.
- **Cheap forced stress** (pin a family corpus-wide, force labels on) makes every input a test of that family's edge cases.
- **Fix at the right layer**: colour agreement in a post-pass that reads the printed result; format marks in one pooled pass keyed by a registered rect; overlap in a registry.
- **Try, look, revert.** Keep each experiment as a patch script; several were rejected after a render (an ungated fill left a white slab; a lint exemption did nothing; a "free" speed-up changed grain).
- **Parity is a ratchet**: baselines are re-saved only after a look change the owner accepted, so an unintended change fails loudly.
- **Anchor on reality**: look at real examples again whenever a design feels off (plastic wrap from a real sleeve fixed three rounds of guessing).

## Audit checklist (every new or changed template)
- Does any string exceed its container? (`fit_font` / ellipsis everywhere; recording tables, tag lines, studio.)
- Is source lettering (title, logo, faces) covered by labels, strips, stickers or the logo itself? Does the title print twice?
- Enough picture presence (windows of ~75-80 % of the panel width)? Hierarchy: picture, title, metadata, <= 3 sizes?
- Legibility >= 4.5:1; plates / shadows under type on busy art; marks pick light or dark ink from what is under them.
- Do face and spine speak to each other (same ground colour family)? Is anything printed twice (spine and face)?
- Variety: are 12 renders of one source distinct in layout AND damage?
- Fallback honesty: typeset title, capsule instead of hero, monogram emblem still look intentional.
- Wear default: does a typical render look as clean as the references' median?
- Does it survive every source: dark, pale, text-heavy, wide, tiny, no logo, no hero?

## Opinions to carry over (owner feedback as design rules)
Keep dark AND colour-matched spines as modes; real logos / taglines / studios, not invented; thin-paper media get worn corners, not dog-ears; rentals have more wear than shelf copies; repeated identical damage destroys the "unique object" illusion faster than any layout flaw; damage removes ink; plastic looks like light on beveled film, not scratches.

## Habits
Read the lint and the sheet before saying "fixed"; say what was not verified (thumbnails only, one source only, pinned only); never run two heavy jobs against the same parity check; no destructive cleanup without a yes.
