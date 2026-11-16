# Open issues
Rule: fix the CLASS of problem for any game, never one game's symptom; games named are only where it was seen. Remove an entry when fixed (history: `Docs/history/Issues-rounds9-12-archive.md`; pass log: `Docs/Round12-Checklist.md`). Sheets: `python Scipts/stress_sheet.py <seed>` -> `Docs/Reviews/v3-round8/stress/`; `python Scipts/full_sheet.py out.jpg seed Game[:family[:opt=val]]`.

## Open
- M1. Title paint-out over painted figures leaves a soft smear when the lettering is big (Disco Elysium: banner over two figures' legs, visible on sleeve and pinned cutposter; Hades hips on pinned cutposter). The fill is invented content. Tried: prefer-crop when the fill loses texture (`Laplacian` ratio < .4 flagged 17 corpus games, mostly fine ones: too broad), fading the die-cut window above the title (flat-topped window). Idea: a sharper "mud" metric (share of the picture AND smear colour variance), then crop only when lettering sits at the foot or top.
- M2. Obra Dinn paint-out reads as a soft mist band (1-bit stipple smoothed by the picture scale); Hades on Grid 80 has a faint halo.
- C1. Celeste credit line (tiny, over the stencil art) is still faint (~9 px).
- C2. Frost-strip chroma fix (darkened bright yellow going olive) is in `frostlabel` only, not in wrap / collector glass.
- C3. Slay the Spire: paint-out leaves junk. BioShock / Peak / Portal 2: the cut-out mask touches both side edges (reported as "rough cut-out").
- C4. Control (budget family): the face is a black void because the capsule is title-on-black (user picks the art; not locked down).
- C5. Baked footer / credit lines at the picture edge can be cut by a crop (the text detector finds the title only).
- F1. `SPINE_BASE` / `FACE_BASE` symbol densities are tuned for a few families only; Atari's spine and face stay sparse when its stripes leave no quiet patch.
- F2. Overhaul prototypes (`sunset` full layout untouched, `arcs`, `kids`) are first looks the owner has not signed off.

## Declined / not bugs
- Stray empty capsule: SteamGridDB lacks the capsule; users pick art first. Inscryption title at the frame: leave. Factorio sticker readability: too niche. Risk of Rain 2 "smudges": the capsule's own dark-red comets.
