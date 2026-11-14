# Styler v3 ToDo - Ideas & Issues

Scratch pad for ideas relating to the third iteration of the VHS Stylizer

> **How this file is organised** (owner's sections are untouched; engine-agent additions are marked *[engine audit, 2026-11-12]*)
> 1. Ideas, 2. Families to fix / create, 3. Complaints (owner + plugin agent, verbatim) ... *owner's original text*
> 2. Diagnosis: why the controls make no sense *(root causes)*
> 3. Issue catalogue (ID, evidence in the code, v3 fix, effort)
> 4. Control-by-control audit (all 37 schema controls)
> 5. Asset dependence matrix (measured) + silent fallbacks
> 6. Cropping
> 7. Near-twin families
> 8. Proposed v3 contract (options, availability, defaults, answers to the plugin agent's A-D)
> 9. Proposed v3 control model (what to merge, drop, rename)
> 10. Future plans: weak families, new families, other Steam formats, models
> 11. Quick wins: done / easy / not easy
> 12. How the audits were made, and how to re-run them

---

## Moving Forward...

I wanted to make this clear as a I briefly read through this writeup, and was happy with some sections, while confused on the outcome of other sections.

Therefore, it needs to be stated that while things need and should be improved, cleaned up, and “made better” - there are NOT many things that should be getting outright cut, at-least from a visual perspective.

Visual variety is a massive part of this project, which is something that needs to be addressed even more given the art directors reluctance to picking certain families, and using certain assets or variables. However, removing variables does nothing but decrease this variety.

**If anything visual is getting removed, it HAS TO BE proposed to me first.**

## Ideas

1. Fix & Improve the most un-impressive and bad designs
2. Create new designs; lean into various styles, experiment
3. Begin integrating the other various formats of Steam Artwork
4. Improve existing models, replace with superior models, and/or integrate new models for <X> task

---

## 1. Fix & Improve Existing Style Families

Families that "Suck":

- Arcs
- Grid80 (most of the time)
*not a complete list*
- If you think a family design is very bad, and I have not listed it here, present me with a print-out sheet of the family, the name, and ask my opinion.

## 2. Create New Style Families

Creating new style families can be done through a variety of sources and iterative workflows. Things like reviewing existing styles of our own, VHS covers from real world movies or for games created by other authors, or simply getting creative and attempting to experiment with new Art Styles.
Ideas:

- Pixel Art
  - Similar to the `Dot-Matrix`, this family would be highly stylistic/artistic. The idea is to create a visually good looking pixel-art/pixelated effect on artworks. Labels, Titles, & Stickers overlaid over-top, just like `Dot-Matrix`, so they remain legible.
  - Creating a good looking and correct pixilation effect will need to be researched.
- Your own artistic inspired designs.

---

## 3. Complaints

Complaints on the existing engine, from both the Plugin Agent and Myself.

**Plugin Agent**

```
I see the problem. I used the engine’s controls as given and didn’t ask whether they made sense. Two of the four preview cards in that sheet do look the same, and that’s on me for calling it done by a pixel measurement.

Why the previews needed regenerating: I didn’t know, and I didn’t ask. The previous pictures were picked without regard to what each option changes. A card where the effect sits on the spine or in a corner can’t read as different at a glance. I handed the job to an agent with a number to hit. The right method is to decide, option by option, which artwork shows the effect, and that needs your say.

What I fixed:

The “SGDB” label: you were right that it’s jargon. That choice automatically takes the best-rated logo, key art or icon that other people uploaded to SteamGridDB for the game, official ones first. It’s now “Community pick” with a sentence explaining it. “Steam” became “Steam’s own”, “Capsule” became “Your picture”, and “Typeset” became “Plain text”.
Tune search box: a Steam style rule was hiding its placeholder text. It’s visible now, and I checked with a zoomed screenshot.
Committed as efd933a.

The engine decisions you’re asking about: the engine itself decides them, and I can’t change them:

Tagline needs the hero art: the engine’s schema marks “Print around the logo” as needing hero art, and on the Collector cover type it only applies when Artwork source = Hero picture. That also covers “With studio” and “Artwork grade”.
Logo-as-title is tied to the logo: it only works when a logo file exists. Its hint lists which cover types always use the real logo and which never do.
Redundant values: “Spine emblem: Auto” is the same as “Game icon” by definition. “Logo colours: Auto” is almost the same as “Original”.
Overlapping controls: there are five separate spine controls and two separate frame controls. Several cover types look like near-duplicates, such as noir and noir panel, paperback and paper print, poster and TSR poster, and retro and rental.
```

```
Styler complaint sheet. Engine 2.0.3, taken from --options. Copy from here.

A. Options that do nothing without an input the user can’t see

Control	Problem
lockup	Only works on Collector with art_source=hero, and needs the hero asset. The tagline value also needs tagline text in the store data, and studio needs a developer name. A game with no tagline gets a dead choice.
grade	Same chain as lockup: Collector, art_source=hero, hero asset.
logo_title	Does nothing unless a logo file exists. The hint says Collector, Noir and Paper Print always use the real logo, and Budget, Kids, Rental, Colour Spine and Wrap never swap it in. That is a rule about 8 cover types, but it is shown as a per-cover toggle.
logo_mode	Needs a logo asset, on 7 cover types.
spine_hue	Only applies on Collector when spine_style=art. On Colour Spine it always applies. One control, two meanings.
art_source	hero is only valid when a hero picture exists. Collector, Colour Spine, Noir, Paper Print and Rental offer it.

For each of these: should the engine fall back quietly when the asset is missing, or report “unavailable for this game” in --options, so the UI can grey it out without guessing?

B. Redundant values

Control	Problem
emblem_src	auto means icon whenever an icon exists, so two values give one picture. icon also needs an icon asset.
logo_mode	auto is almost the same as orig.
spine (Poster) vs spine_style (Collector) vs spine_match vs spine_hue vs spine_thumb	Five spine controls with overlapping jobs, each limited to different cover types.
frame vs frame_style	Two frame controls. One is for 7 cover types, the other is Collector only.
layout vs band vs wrap_mode	Three “how the art sits” controls, each for 1–3 cover types.
Near-twin cover types	noir / noirpanel, paperback / paperprint, poster / tsrposter, retro / rental. The Collector cover type alone carries about 10 controls.

For each pair: can it be merged into one control? If not, what picture difference does each one make?

C. Labels and jargon in the engine’s own data

Values such as plate, duo, bleed, numeral, fan and ring are internal names. Each needs a plain label and one sentence of effect.
art_fx “Auto” fires on about 14 % of covers. spine_match “Auto” has a rule with three clauses. Please give a deterministic default and say so.
The hint text is written for the engine author, not the user.

D. Request for v3

Each control reports available: bool plus a reason, per game, computed from the real assets. No client-side guessing.
No two values that produce the same picture. If one has to exist, mark it alias_of.
--options includes a preview_case per control: which game, which family and which pins show the difference. Then the plugin can regenerate cards and nobody guesses which artwork to use.
Each control is limited to one cover type, or one clearly named group of them.
```

**Myself** (What I said to the plugin agent when we were hooking up the Styler v2 engine)

```
I... I do not know. Like I am looking at your outputs, and 2 of those 4 first sheet.png items look the same. That is the issue with the Styler agent. Why is there even double redundant items. Why is there an option to select Default steam, Selected, or SGDB... like what on Earth does SGDB mean? That is a website that hosts a ton of user uploads, not a single cover art. Why can a game only get a tagline if you use the hero asset? Why is the game having a logo title dependent on whatever the hell the tooltip said...
Do you see my issues? There are some major oversight, and honestly stupid choices made that make NO SENSE, at all...
```

*Also reported by the owner (2026-11-12): poor cropping on some covers; some families "refusing to apply" to some artworks; data / logos only being pulled when another setting is selected.*

---
---

# *[engine audit, 2026-11-12]* Everything below is the engine agent's analysis

Verified against engine 2.0.3 source and by measurement (renders), not from memory. Where a fact comes from a measurement the script is named (section 14). Function names are given instead of line numbers (they drift).

## 4. Diagnosis: why the controls make no sense

The complaints are not 20 separate bugs. They come from **eight root causes**; fixing these in the design fixes most of the symptoms at once.

**RC1. The schema mirrors the engine's internal `Style` fields, not what a user can see.** The v2 schema was built by listing the fields the builders read and putting a label on each. Nobody asked "is this a difference a person would want to choose?". Result: 37 controls, **15 apply to exactly one cover type** (`band round_window motif frame_style wrap_mode strip spine_style spine_thumb spine lockup grade invert serif grid duo`) and the Collector cover type alone carries **11** specific controls plus the 10 global ones. A user picking "Collector" gets a control panel; picking "Kids" gets almost none.
J: I agree with this sentiment here. We built the art director in an effort to avoid users having to be overwhelmed by settings, options, choices, etc. However, it is still important that we allow users to be able to fine tune and change options if they truly wanted. That being said thought, having options that apply to ONLY ONE cover type is an easy way to build a confusing and difficult to use options menu. To be clear, are there circumstances based of a hyper specific and stylized artwork were an option only applying to one specific family make sense? YES. But that should be the exception, not the norm. The majority of those settings should be attempted to be mitigated in some way, shape, or form. | I would also like to note a semi-alternative method of dealing with this, a method that is brain-dead simple... we just do NOT expose that option in the settings panel. If it truly applies to only that one artwork, we just do not show it. However, this really depends on WHAT the option is... at that point, it might just be best to have the plugin agent design a modular section in the stylizers settings that displays family specific settings.
As I am sure you can see by now though, this is why this all gets so confusing.

**RC2. Hidden prerequisites, because of how the code is structured.** Two kinds:
- *Asset gates.* Example, the owner's "why can a game only get a tagline if you use the hero?": `build_collector` has **two branches**. With a hero picture the front is a full-bleed hero crop + the real logo + grade + lockup. Without one (or with `art_source = capsule`, or when the hero crop fails `hero_ok`) it prints the capsule as it is. `use_logo_front = logo is not None and hero is not None`: **the real logo is only printed on the hero branch**; `grade` and `lockup` exist only in that branch too. This is an accident of the function's shape, not a design rule, and it is exactly why "logo only gets pulled if something else is selected".
    - J: I see you said this is an accident, however I do just want to reiterate things in the simplest of terms... In no way should a gate like this have ever been, or ever be, in the code. It just makes objectively zero sense what so ever. Let me explain rather then rant; We might be stylizing the Capsule Artwork specifically, however (it is assumed) the user has their SteamWeb & SteamGB API keys hooked into the settings, and thus regardless of us making the VHS covers for the capsule artwork, the actual titles/logos, icons/emblems, and any and all other assets can just be pulled from the above mentioned sources. We already implemented a method of scanning the games creators, and the pull an emblem/icon from the games developers/publishers avatar on their Steam profile. Therefore, it’s just the same line of thinking here. Were stylizing game X’s capsule artwork, and the art director needs the games logo/title/WHATEVER > it simply uses game X’s AppID, or any other number of proven ways to resolve the game, and from there grabs the games `<whatever is needed>` directly from the sources we have. I mean we literally already do this on the game page settings in the plugin itself, where you can just replace the games Artwork (Capsule, Wide Capsule, Hero, Logo/Title, & Icon) directly from the game page via our plugin.
- *Control gates.* `spine_hue` does nothing on Collector unless `spine_style = art`; `grade` / `lockup` nothing unless `art_source = hero` (measured: `dep_sweep.py`, 106 control pairs).
    - J: Still unsure why this is a gate. It just makes no sense, I do not even understand why `hero` was EVER a part in any of these equations. Spine_hue > match face, compliment, difference/contrast, `<whatever other options>`, etc. I simply do not understand why some things have been over-complicated in a manner that doesn’t, at-least to me, have any valid or logical reasoning.

**RC3. Silent fallbacks.** The engine changes the outcome without saying so (full list in section 7): `cutposter` / `atari` / `noirpanel` print `layered` when no clean character is found; a weak hero crop silently becomes the capsule; a flat icon is silently dropped; the title-safe swap changes the family; `logo_title` auto is a coin flip.
J: I do not like this feature, dropping the output outright. IF the user is using `random` rolls, then the art director can take over, choosing not to spawn artworks that it can’t accomplish well such as the one that need a character cutout... HOWEVER, (1) “need” is a strong word, and covers like `noirpanel` don’t even technically need a character cutout to achieve its look, and (2) the art directory cannot be TOO choosey, our tools is meant to work on every Steam Capsule artwork, if we applied to many checks and balances, the Art director would be picking from 5 families out of the 30+ choices it has... see what I mean? | NOW, if the user **DOES NOT** pick `random` and instead specifically selects family X, or even multiple families such as X Y & Z, then the generation pool should use those families as the user chose. - The solution to things not looking great or working well is (1) the plugin agent builds a little toast notification that displays about the chosen artwork and family are not going to work well together (when the user selects `noirpanel` and an artwork that doesn’t work well with it, once the user presses the button to generate, the art director will realize the 2 items do not mesh well together, and those flag for the toast to appear), (2) who knows, perhaps the user want an `atari` style game capsule artwork, and doesn’t care about a character being on it, although this is just a niche “what-aboutism”, and (3) **THE MOST IMPORTANT SOLUTION:** we continue work on OUR END, improving cut-outs, introducing more solutions, more variables, and more improvements across the entire stylizer.

**RC4. The same seed gives a different cover depending on which pieces were available.** Measured: for 22 of 33 cover types, dropping the **hero** changes thousands of pixels (usually the whole picture); dropping the **logo** changes 31 of 33. The plugin downloads what exists; two users with the same game and the same seed can get different covers, and the stored `{seed, style}` does not capture which assets were present. (The engine has no way to say "this cover was made without a hero" except the new `used.*` block.)
J: WHY ARE WE USING HEROS? I mean technically it is possible, and sure it can be an override options. However, the default option is to generate the stylized artwork through using the games Capsule artwork, selected by the user from either Steam itself, or SGDB. How assets are retrieved such as logos/titles, emblems, avatars, slogans, tags, and literally every single thing else DOES NOT MATTER nor does the `hero` hold any relevance. The only thing that matters is retrieving the asset pool for a game. I suggest looking into the actual Steam Nativefier plugin we are building for parts of this. As I mentioned before, the agent has hooked up the ability to retrieve the default artwork for a game (all pieces), which I am sure will also open up options for retrieving even MORE assets. | It is important that the seed works too, so users can share seeds.

**RC5. "Auto" is a pile of random rules the UI cannot describe.** `art_fx` ~14 % of covers; `spine_match` three clauses (13 families always, others ~80 %, 7 never); `logo_title` ~80 % when a logo exists; `cutout` ~24 %; `frame` 78 / 22 plus brightness adjustments; `emblem_src` a four-step chain; `lockup` / `frame_style` / `grade` / `spine_style` drawn from weighted lists. "Auto" means "a seed-stable random choice", which is fine for a generator and meaningless as a UI label.

**RC6. Redundant values and internal jargon.** `emblem_src: auto` is `icon` when an icon exists; `logo_mode: auto` ~ `orig`; values named `plate`, `duo`, `bleed`, `numeral`, `fan`, `ring`, `tint`, `bone`, `gradmap` are engine vocabulary. v2.0.2 added `value_labels` ("On a plate", "Two colours", "Full height" ...) but no *effect sentence* and the hints are still written for the engine author.

**RC7. The engine has no concept of "available for this game".** Whether a control can do anything depends on the assets and the metadata of one game, but `--options` is global, so the plugin has to guess. And nothing says *which artwork shows a given difference*, so previews were picked blindly (the plugin agent's own admission; both sides share the blame).

**RC8. The family catalogue overlaps, and some families are the same family wearing a fallback.** Four cover types can print an identical `layered` cover (section 9).

## 5. Issue catalogue

Source: **O** owner, **P** plugin agent, **E** found by the engine audit. Effort: **S** small (hours), **M** medium (a day), **L** large (a rework / new model).

### Controls, gates and prerequisites
| ID | Issue | Evidence | v3 fix | Eff. | Src |
|---|---|---|---|---|---|
| C-01 | Real logo only printed on Collector's hero branch | `build_collector`: `use_logo_front = logo and hero` | One front pipeline: when no hero, paint out the capsule's baked title (the MI-GAN path already exists: `inpaint_baked`) and use the same logo overlay | M | O P |
| C-02 | `grade` and `lockup` only in the hero branch | same function; `dep_sweep.py` | Same fix as C-01 (grade the capsule art; lockup works on any art) | M | P |
| C-03 | `lockup: tagline` / `studio` can be dead when there is no tagline text / developer | `lockup` reads `meta.slogan` / `meta.dev`; the engine itself does not fill a missing tagline (the plugin may, from `taglines.json`; confirm) | Engine reports the value as unavailable for this game, or silently uses `plain` **and says so** in `used` | S | P |
| C-04 | `logo_title` is a coin flip (~80 % when a logo exists, drawn by seed) and means different things per family | `render()`: `_lt` from `Random(seed*97+5) < .8` | Replace with a deterministic rule: **a supplied logo is always used** where the family can print it; the control becomes "Logo / Plain text" and only appears for the 25 families where it changes anything | S | O P |
| C-05 | 8 cover types ignore `logo_title` (collector, noir, paperprint always real; budget, kids, rental, colorspine, wrap never) | `audit/applic_sweep.py` | Make the families consistent, or hide the control for them and say why in `scope` | M | P |
| C-06 | `spine_hue` has two meanings (live on Collector only with `spine_style = art`, always on Colour Spine) | `audit/dep_sweep.py` | Fold into one "Spine colour" control (section 11) | S | P |
| C-07 | `art_source = hero` needs a hero; unset means "hero if the crop is strong enough" (`hero_ok`), else capsule, silently | `build_collector`, `hero_ok` | Report `used.hero`; offer the control only when a hero exists | S | P |
| C-08 | `emblem_src` `auto` == `icon` when an icon exists; a *flat* icon (low colour variance) is silently dropped | `emblem` code: `ia.std() < 14 -> icon = None` | Remove `auto`; the default is "best available" and `used.emblem` says what it was; keep `icon / character / letter` | S | P |
| C-09 | The studio avatar is printed by only 4 cover types (collector, noir, paperprint, frostlabel) but offered as a global data piece | `audit/asset_sweep.py` | Show "studio badge" only when the chosen family prints it | S | E |
| C-10 | Store-data toggles (`meta_use`) promise things most families never print: `score` 0 families, `subtitle` 1, `badge` 1, `rating` 3 | `DATA-PER-FAMILY.md` (measured) | Show a toggle only for fields that can appear on the chosen family or on the sticker pass | S | E |
| C-11 | Controls tied to a family the user did not pick still show (15 single-family controls) | schema scope | Scope = one named group (section 10); hide when out of scope | S | P |

### Redundancy and naming
| ID | Issue | v3 fix | Eff. | Src |
|---|---|---|---|---|
| C-12 | Five spine controls (`spine`, `spine_style`, `spine_match`, `spine_hue`, `spine_thumb`) | One **Spine** control (+ one small "spine picture" toggle) - section 11 \| J: I would like you to double check this approach, it is very important that we keep ALL of the various spine styles and variables - the only goal should be improving the code, not removing features. ALSO, spine_thumb is the cutout, no? Just make sure nothing is getting removed. | M | P |
| C-13 | Two frame controls (`frame`, `frame_style`) | "Border colour" and "Picture frame" are different things: keep both but name them by what they draw, and scope each to its families | S | P |
| C-14 | Three "how the art sits" controls (`layout`, `band`, `wrap_mode`) + `strip`, `overprint_layout` | One **Picture** control: "inset / full-bleed", mapped per family inside the engine | M | P |
| C-15 | Jargon values: plate, duo, bleed, numeral, fan, ring, tint, bone, gradmap, riso ... | Plain label + one *effect* sentence per value (`value_hints`), reviewed by the owner | S | O P |
| C-16 | Hints are written for the engine author | Rewrite every hint as one sentence a player understands; no family ids, no field names | S | P |
| C-17 | `logo_mode: auto` ~ `orig` | Drop `auto` (it is "original unless the background is too similar", then recoloured); name the real choices: Original / One colour / Accent / Two colours, and say when Original is overridden | S | P |
| C-18 | Dead flags in `Style` that no control or builder effect uses: `overprint_layout`, `studio_style`, `board`, `read_down` (measured: no pixel changes on any family) and `corners`, `depth_fx`, `spine_tone` (never exposed) | Delete them or wire them up; do not leave fields that look like options | S | E |

### "Auto" and determinism
| ID | Issue | v3 fix | Eff. | Src |
|---|---|---|---|---|
| C-19 | `art_fx` Auto ~14 % | Auto = "None" for the user-facing default; the *random* look belongs to the "Surprise me" preset only | S | P |
| C-20 | `spine_match` Auto has 3 clauses | One rule: **follow the face** everywhere except where the family has a fixed spine design (then the control is hidden) | S | P |
| C-21 | `cutout` Auto ~24 % (17 % face, 7 % spine) | Default "None"; the notch is an explicit option | S | E |
| C-22 | Seeded random draws for `lockup`, `frame_style`, `grade`, `spine_style`, `spine_hue`, `frame`, wear, busy | Keep the *variation* (it is what makes 5,000 covers differ) but expose it as one honest control: "Vary per game" vs "Pin these choices"; the stored `style` already pins everything | M | E |

### Family behaviour
| ID | Issue | Evidence | v3 fix | Eff. | Src |
|---|---|---|---|---|---|
| C-23 | **Silent fallback to `layered`**: `cutposter`, `atari`, `noirpanel` print `layered` when no clean character is found | `build_cutposter`/`build_atari`/`build_noirpanel` | Done in source 2026-11-12: `used.family` now reports `layered` (ships with the next exe build). Still to do: **tell the UI before rendering** (availability, section 10) and consider hiding the three families when the subject gate fails for that capsule | S (reporting) / M (availability) | E |
| C-24 | Title-safe swap (own-title family on a capsule with a baked title) | `render()` | Fixed for pinned / one-entry pools in 2.0.3. For auto draws the swap remains by design; report it (`family_swapped`) | done | P |
| C-25 | **Families "refusing to apply"** to some artworks. Rules that remove or down-weight a family in the *auto* draw: `tone_mult` (grim art: `kids`, `memphis`, `brandblock` weighted **0**; playful families down), `NEEDS_LOGO` (collector, noir, paperprint down when no logo + hero), poster **0** on a letterboxed capsule, tag-driven families, the subject gate (C-23). A *pinned* choice is honoured (2.0.3); an auto draw is not | `art_direct`, `tone_mult`, `choose_family_scored`, `NOASSET`, `NEEDS_LOGO` | Return a `why_not` per family from `--options --for-job` (e.g. `"kids": "weighted off: dark, muted artwork"`); let the user override; stop calling the soft rules "random" | M | O |
| C-26 | Same game + seed + family prints a different cover with / without a hero or logo (RC4) | `audit/asset_sweep.py` | Put `assets_present` into the stored per-game record and in the result; consider an engine rule "no hero -> the same layout as with a hero, using the capsule" so the layout does not change | M | E |
| C-27 | Poor cropping (section 8) | review sheet | crop-quality metric + audit pass | M-L | O |
| C-28 | Hero ignored by 11 families (grindhouse, poster, retro, euro, kids, horror, obi, wrap, frostlabel, dotmatrix, paperback): they print the capsule with its baked title even when a title-free hero is supplied | `audit/asset_sweep.py` | Decide per family: use the hero (cleaner, no double title) or document why not | M | E |

### Plugin side (for the plugin agent's list; not engine code)
| ID | Issue | Status |
|---|---|---|
| C-30 | "SGDB", "Steam", "Capsule", "Typeset" labels | Fixed by the plugin agent (efd933a): "Community pick", "Steam's own", "Your picture", "Plain text" |
| C-31 | Preview cards must be chosen per option, by someone who looks at them | Needs `preview_case` from the engine (section 10) and an owner review; both agents agree |

## 6. Control-by-control audit (all 37 controls in `--options` 2.0.3)

Scope = number of cover types where the control changes the pixels (measured). "Needs" = asset or other control. Disposition: **keep**, **rename**, **merge->X**, **hide-unless-available**, **drop**, **default**.

| Control | Scope | Needs | Auto rule | Problem | v3 disposition |
|---|---|---|---|---|---|
| family | 33 | - | weighted draw + rules (C-25) | "why not" invisible | keep; add `why_not` |
| cutout | 33 | - | 24 % | random notch | default off; keep |
| mirror | 4 | - | seed | fine | keep (name: "Flip layout") |
| layout | 3 | - | seed | jargon "frame/full" | merge->Picture |
| band | 1 poster | - | seed | "tape/bleed" jargon | merge->Picture |
| round_window | 1 rental | - | seed | trivial | drop or merge->Picture |
| motif | 1 sleeve | - | seed | ok | keep (family-specific, named by family) |
| frame | 7 | - | 78/22 + brightness | colour of border | keep ("Border colour") |
| frame_style | 1 collector | - | weighted | thin line, subtle | keep, name "Picture frame" |
| wrap_mode | 1 wrap | - | seed | jargon | merge->Picture |
| strip | 1 overprint | - | seed | ok | merge->Picture or keep |
| spine_style | 1 collector | - | weighted | one of five spine controls | merge->Spine |
| spine_hue | 2 | spine_style=art (collector) | seed | two meanings | merge->Spine |
| spine_thumb | 1 collector | - | seed | picture on spine | keep as "Spine picture" |
| spine | 1 poster | - | weighted | one of five | merge->Spine |
| spine_match | 33 (pinned) | - | 3 clauses | one of five | merge->Spine |
| emblem_src | 5 | icon for `icon` | 4-step chain | alias auto==icon | drop `auto`; availability |
| logo_title | 25 | logo | 80 % | coin flip, 8 inconsistent families | replace with "Logo / Plain text" (C-04) |
| logo_mode | 7 | logo | auto | auto~orig | rename values, drop auto (C-17) |
| lockup | 1 collector | hero, text | weighted | dead choices | availability; unify pipeline (C-02) |
| grade | 1 collector | hero | weighted | hero-only | unify pipeline (C-02) |
| art_fx | 29 | - | 14 % | random re-ink | default None; keep |
| art_source | 5 | hero | hero if crop ok | silent | availability + `used.hero` |
| ground | 4 | - | seed | fine | keep ("Background") |
| stripes | 3 | - | seed | fine | keep |
| accent | 6 | - | derived | one RGB; Brand Block wants a pair | keep; document |
| profile | 33 | - | weighted | engine vocabulary | rename "Condition"; map to the 3 Wear cards |
| wear | 33 | - | band | duplicates the Wear card | keep as the fine control under the card |
| tear | 33 | - | by wear | subtle | keep |
| labels | 33 | store data | weighted | which can print is data-dependent | availability per game |
| labels_max | 33 | - | 3 | base-only, extras separate | merge with `busy` |
| busy | 33 | - | by profile | pin was dead until 2.0.2 | keep ("Crowding") |
| meta_use | 33 | - | all | most fields never print (C-10) | scope per family |
| invert, serif, grid, duo | 1 each | - | seed | micro-options | drop, or an "advanced / experimental" fold |

## 7. Asset dependence matrix (measured) and silent behaviours

Method (`asset_sweep.py`): each cover type pinned, mint wear, no stickers, two games with all four pieces (HellDivers 2, Fallout: New Vegas); each piece removed in turn; "●" = the pixels change on at least one game, "○" = no effect on either. A "●" means the family **uses** the piece when it is given, not that it **needs** it: every family still renders without any of them.

| Family | hero | logo | icon | studio avatar | | Family | hero | logo | icon | studio avatar |
|---|---|---|---|---|---|---|---|---|---|---|
| collector | ● | ● | ● | ● | | memphis | ● | ● | ○ | ○ |
| noir | ● | ● | ● | ● | | brandblock | ● | ● | ○ | ○ |
| paperprint | ● | ● | ● | ● | | arcs | ● | ● | ○ | ○ |
| overprint | ● | ● | ● | ○ | | bars | ● | ● | ○ | ○ |
| tsrposter | ● | ● | ● | ○ | | grid80 | ● | ● | ○ | ○ |
| frostlabel | ○ | ● | ○ | ● | | sunset | ● | ● | ○ | ○ |
| rental | ● | ● | ○ | ○ | | ribbon | ● | ● | ○ | ○ |
| colorspine | ● | ● | ○ | ○ | | budget | ● | ● | ○ | ○ |
| sleeve | ● | ● | ○ | ○ | | gigposter | ● | ● | ○ | ○ |
| typecard | ● | ● | ○ | ○ | | layered | ● | ● | ○ | ○ |
| atari | ● | ● | ○ | ○ | | cutposter | ● (1 of 2) | ● | ○ | ○ |
| noirpanel | ● (1 of 2) | ● | ○ | ○ | | paperback | ○ | ● | ○ | ○ |
| poster | ○ | ● | ○ | ○ | | grindhouse | ○ | ● | ○ | ○ |
| retro | ○ | ● | ○ | ○ | | euro | ○ | ● | ○ | ○ |
| horror | ○ | ● | ○ | ○ | | obi | ○ | ● | ○ | ○ |
| dotmatrix | ○ | ● | ○ | ○ | | kids | ○ | ○ | ○ | ○ |
| wrap | ○ | ○ | ○ | ○ | | | | | | |

Reading it:
- The **hero** is ignored by 11 families (grindhouse, poster, retro, euro, kids, horror, obi, wrap, frostlabel, dotmatrix, paperback) and changes the picture on 22 (20 on both test games, 2 on one): that is why "Artwork source" exists on only 5 of them, and why a user cannot tell which family will honour their hero.
- The **logo** is used by 31 of 33 (kids and wrap never print it).
- The **icon** only feeds the round spine emblem (collector, noir, paperprint, overprint, tsrposter). A flat icon is dropped silently (C-08).
- The **studio avatar** is printed by 4 families only.
- Store data: see `Docs/guides/DATA-PER-FAMILY.md` (developer 19 families, year 16, tagline 14, publisher 9, tags 8, runtime 6, rating 3, badge 1, subtitle 1, score 0; stickers can add rating / score / badge / year / developer on any family).

### Every place the engine silently changes the outcome (inventory)
1. **Subject gate**: `cutposter`, `atari`, `noirpanel` -> `layered` (noirpanel first tries a flat two-tone ink print of the whole picture; only if that reads as noise does it fall back). Reported from now on (C-23).
2. **Title collision**: own-title family on a capsule with a baked title -> the title is painted out (MI-GAN, gated); if that fails, auto draws swap to a title-safe family, pinned ones crop the title off (`crop_clear_title`) or take a bigger fill.
3. **Hero crop test** (`hero_ok`): a flat / washed-out / near-empty hero crop -> the capsule is used instead.
4. **Flat icon** -> no icon emblem (falls to character crop or letter).
5. **`logo_title` coin flip** (80 %).
6. **Letterbox / wide capsule**: poster is weighted 0 (auto only); `unletterbox`, `surround_crop` (zoom to a small subject on a white background) change the picture before any family sees it.
7. **Grim art**: kids / memphis / brandblock weighted 0 in the auto draw; playful families down (C-25).
8. **Tag-driven families** (horror, grindhouse ... by store tags) at probability 15-35 % (`TAG_P`: 0.15 + 0.20 x tag score, capped at 0.40; the code comment still says 60 %).
9. **`art_fx`** (14 %), **`cutout`** (24 %), **`spine_match`** (rules), **wear / busy** by profile.
10. **Missing store fields**: blank developer -> 'Studio', tags -> 'VHS' (`apply_meta_use`), so a family may print a placeholder.
11. **Sun-fade, spine ground** etc. are always on (not a user control; correct).

## 8. Cropping *(owner: "poor cropping")*

What decides a crop (all in `vhs_engine.py`): `unletterbox` -> `surround_crop` (subject zoom) -> `plan_fit` (extend / crop plan) -> per family `fit_window` / `crop_window` / `hero_window` / `wide_art` -> `prot_win` maps faces (YuNet) and title boxes (PP-OCR) onto the window so they are kept; `crop_clear_title` for pinned families; `inpaint_baked` for baked titles.

What I saw (review sheet: 8 window-type families x 6 capsules with no hero or logo, i.e. the path a game without extras gets; `crop_sheet.py`):
- **Narrow windows cut a large share of the capsule's width** (memphis, bars, tsrposter, rental, arcs; by eye roughly a quarter to a third, not measured: the metric below would measure it). Wide key art with the subject off-centre loses it or leaves a half figure at the edge.
- **Round / arched windows (arcs)** keep only the central disc: on character-heavy capsules (Persona 5, Disco Elysium) figures near the sides are cut or lost; on logo-heavy capsules the baked logo is half-cut or removed.
- **Baked titles** end up cropped, doubled (typeset title plus the picture's own) or half-painted-out, depending on the family.
- **The lint cannot see most of this**: it flags only detected faces and title boxes (1 finding in 96 covers). Illustrated faces (anime, pixel art, stylised) are often missed by YuNet, so "protected" does not cover them.

Why it is hard to fix in place: every family has its own window and its own crop call, so the fit logic is duplicated (the constraint registry helps, the crop does not go through it).

Proposal for v3:
1. **A crop-quality metric** run by the audit tooling: visible share of the subject mask (U-2-Netp), visible share of detected faces and title boxes, centre-of-mass offset, and the share of the capsule retained. Fail a cover under a threshold and try the next fit (shift, scale, extend) before giving up.
2. **One crop service** every family calls (`fit(art, window, protect=...) -> (image, report)`), reporting what it cut in `used.crop` (so a plugin can warn "this family trims about a third of your artwork").
3. **Prefer extending to cropping** where an extender is available (the critic-chosen extender already exists).
4. **Per-family window shapes** reconsidered: a round window needs a subject-centred crop with its own rule.
5. A small curated set of **hard capsules** (character-heavy, logo-heavy, wide, tiny subject, pixel art, text-only) as the crop regression set, viewed full size.

Known accepted clips: Persona 5 / Celeste secondary faces (lint finding in `paperprint` on 1687950 stays).

## 9. Near-twin families *(P: noir / noirpanel, paperback / paperprint, poster / tsrposter, retro / rental)*

Side-by-side render (`twins_sheet.py`, same two games, mint, pinned) says the claim is **only partly true**:
- **noir vs noirpanel**: different when `noirpanel` works (a two-tone ink print of the character on a white panel, red title) and **the same cover** when it falls back to `layered` (which is close to noir). On Fallout: New Vegas it fell back. This is C-23, not a design duplication.
- **paperback vs paperprint**: clearly different on HellDivers 2 (typographic cream sleeve with a small picture vs art feathered onto paper with an outlined logo); closer on Fallout.
- **poster vs tsrposter**: different (full-bleed capsule + tape band vs a cream rental sleeve with a rounded window).
- **retro vs rental**: different (synthwave frame vs TSR rental card).
What is similar is their **names and groups** and the **family picker**, not the pictures. Also: `cutposter`, `atari`, `noirpanel` and `layered` are the same cover whenever the subject gate fails. Decision for v3: keep the distinct families, fix the fallback (hide a family the gate rejects for this capsule, or make its no-subject version a real design), and rename for the player ("Rental sleeve" vs "Rental card").

## 10. Proposed v3 contract (answers the plugin agent's A-D)

**A. Gated controls: both, never silent.** The engine should (1) compute `available` for each control **per job** (from the supplied assets and metadata: `hero`, `logo`, `icon`, `tagline text`, `developer`, subject gate result) and (2) if a value is requested anyway, fall back deterministically and **report it** in `used.fallbacks`. The UI greys out on `available: false` and shows the `reason`; nothing is guessed client side.

**B. Redundant values and merges.** Yes: section 11. `alias_of` is only for values that must stay for compatibility (the old `emblem_src: auto`).

**C. Labels and jargon.** Every value gets `label` + `effect` (one sentence, picture-describing, no field names). Every hint is rewritten. Deterministic defaults: `art_fx` default None, `spine_match` default "follow the face" where the family has a flexible spine, `logo_title` default "use the logo if there is one". The "random per game" behaviour moves into the Surprise-me preset only.

**D. v3 asks, one by one.**
- `available` + `reason` per control per game: `--options --for-job job.json` returns the schema **filtered and annotated** for that job (cheap: no rendering, only asset / metadata checks and, for the subject gate, the existing depth / U-2-Netp result).
- No two values the same picture: enforced by the sweep tests (a test fails if two values of one control give identical pixels on every case in its `preview_case` set, unless marked `alias_of`).
- `preview_case` per control: `{game, family, pins, why}`; chosen **by the owner with the cards in front of them** (the owner's decision), stored in the engine repo, used by both the plugin and the card generator.
- Each control limited to one cover type or one **named group** (`scope: "Retail Classic"` etc.); no more "7 of 33 families".

Sketch of one v3 control entry:
```json
{ "id": "logo", "label": "Title", "kind": "choice",
  "values": [ {"id": "logo", "label": "Game logo", "effect": "Prints the game's own logo as the title.", "needs": ["logo"]},
              {"id": "text", "label": "Plain text", "effect": "Sets the game's name in a period typeface."} ],
  "default": "logo", "default_note": "Uses the logo when the game has one.",
  "scope": "all cover types except Kids and Wrap",
  "available": true, "reason": null,
  "preview_case": {"game": 553850, "family": "bars", "pins": {"logo_title": true}, "why": "the title is the most visible change on Bars"} }
```
And in the result: `used: { family, family_requested, family_swapped, logo, hero, emblem, crop: {kept: .62, subject: .91}, fallbacks: [ {"what": "subject gate", "from": "noirpanel", "to": "layered"} ], assets_present: [...] }`.

**E. Stored per-game record** (new): `{seed, style, engine_version, assets_present[], meta_hash}` so a cover can be reproduced and a change in available pieces is visible.

## 11. Proposed v3 control model *(what a player sees; engine fields stay internal)*

Principle: **one control = one difference a person can see**, named for the picture, scoped to a named group, with a preview case. Roughly 37 controls collapse to ~16.

| New control | Replaces | Notes |
|---|---|---|
| **Cover type / group** | `family`, groups | with `why_not` and availability |
| **Condition** (Pristine / Average / Poor) + **Wear amount** | `profile`, `wear`, wear band | `profile` becomes internal vocabulary |
| **Crowding** (Clean / Balanced / Loaded) + **Sticker count** | `busy`, `labels_max`, `extras_mult` | one control, two numbers underneath |
| **Stickers** | `labels` | list filtered by what the game's data can print |
| **Title** (game logo / plain text) + **Logo colour** | `logo_title`, `logo_mode` | Logo colour: Original / One colour / Accent / Two colours |
| **Artwork source** | `art_source` | only when a hero exists; says what the hero changes |
| **Artwork look** | `art_fx`, `grade` | Plain / Colour map / Screenprint / ...; grade applies to any art once C-02 is done |
| **Picture size** | `layout`, `band`, `wrap_mode`, `strip`, `overprint_layout`, `round_window` | Inset / Full-bleed (+ family-specific extras named by the family) |
| **Border** | `frame` | colour of the sleeve edge |
| **Picture frame** | `frame_style` | Collector only |
| **Spine** | `spine`, `spine_style`, `spine_hue`, `spine_match` | Follow the face / Dark / Artwork colour / Frosted / design variants; hue as a sub-option of "Artwork colour" |
| **Spine picture** | `spine_thumb`, `emblem_src` | thumbnail on / off; emblem: icon / character / letter |
| **Print around the logo** | `lockup` | available when the game has a tagline / studio; works on any art |
| **Background + stripes + accent** | `ground`, `stripes`, `accent` | grouped as "Colours", shown per family |
| **Tape notch** | `cutout` | default off |
| **Flip layout** | `mirror` | |
| **Data to print** | `meta_use` | only fields the chosen family prints (measured table) |
| *(internal / drop)* | `invert serif grid duo board corners depth_fx read_down spine_tone studio_style overprint_layout` | delete or fold into variation seeds |

Engine rework that makes this possible: C-01 / C-02 (collector one pipeline), C-14 (picture-size mapping), C-12 (spine), C-23 (subject gate availability), the crop service (section 8).

## 12. Future plans

### 12.1 Fix weak families (owner: Arcs, Grid80 "most of the time"; not a complete list)
- **Arcs**: rebuilt once (v2); the window is a disc or arch that trims the picture hardest (section 8); the brushed ground reads flat; the rainbow arcs are the strongest part. Candidate direction: a picture window that is not a hard shape (a fan-shaped reveal), a ground with real print texture, a better title lockup.
- **Grid80**: untouched since v1; graph-paper plus chips reads as the generic template. Candidate direction: full-bleed picture with a grid overlay and a coloured spine in the manner of real brand sleeves; reuse the Sleeve / Sunset quality bar.
- From the audit sheets, **worth a look**: Retro (thin picture, big dead frame on some games), Memphis and Bars (narrow window crops), Kids (white spine on white-mat games since 2.0.1), Typecard (picture fills the face, so the family reads as "plain full-bleed" with a type stripe).
- Method: the critique loop (generate the whole matrix, judge the weakest, fix, re-measure). The weakest family sets the quality bar.

### 12.2 New families (owner: experiment)
- **Pixel Art** (owner's idea; like `dotmatrix`: the picture is stylised, titles / stickers stay crisp on top). Research list: (a) nearest-neighbour downscale to a chosen cell (3-6 px) + palette reduction (median-cut / k-means in a perceptual space, 8-24 colours); (b) ordered (Bayer) or blue-noise dithering for gradients; (c) edge-preserving smoothing first (bilateral / mean-shift) so the cells follow shapes; (d) selective outline pass; (e) keep faces and the logo at a finer cell so they stay readable (the existing protected-box machinery); (f) a "true sprite" look for characters via the subject mask (cut-out character pixelated, background flat). Risk: a plain pixelation of a painterly capsule looks like a bad filter; the quality comes from palette choice and clean edges.
- Other directions already seen in references (see `Docs/research/REFERENCE-FINDINGS.md`, `SGDB-FINDINGS.md`): halftone newsprint, risograph (exists as an `art_fx`), cassette J-card, Japanese rental slipcase, VHS "screener" with a burned-in time-code, clamshell big-box, DVD-era cover.
- Rule: prototype in isolation on 4 capsules (character, flat poster, dark photoreal, painterly), show the owner, then integrate (`new-family-checklist.md`).

### 12.3 Other Steam artwork formats *(owner idea 3)*
The engine renders **one** format: the 600x900 library capsule. `W`, `H` and the geometry (`CN.GEO`: spine x, face x0, margins) are module constants and the 33 builders place things in 600x900 pixel coordinates. Formats to consider (**verify against the current Steamworks artwork docs before building**; sizes as I know them): library capsule 600x900 (done), library header / wide capsule 920x430 (store capsule 616x353, small 231x87), library hero 3840x1240, logo (transparent PNG, up to 1280x720), icon. Implications:
- A **format parameter** in the job and `--options` (`format: capsule | header | hero | ...`), with its own family set. Not every family makes sense: a VHS *sleeve* has a spine; a wide header can be the **front of the sleeve on a shelf**, a flat **VHS label** (the sticker on the tape), or a stylised strip.
- Each format needs **its own layout builders** (or a geometry-parametrised variant); do not stretch the portrait ones.
- Assets become inputs *and* outputs: a hero-format generator wants the logo and the hero; the plugin already stores them.
- Start with the wide header (most visible in the library after the capsule); define 2-3 families; reuse the art director, wear stack, constraint registry and previews unchanged.

### 12.4 Models *(owner idea 4)*
Shipped (CPU, ONNX, ~small): YuNet (faces), PP-OCRv4 text detection (baked titles), MI-GAN (inpaint, title paint-out), U-2-Netp (subject cut-out). Tried and removed (and why): `Docs/research/MODELS-TRIED-AND-DELETED.md`, results in `MODEL-RESULTS.md`, options in `MODEL-OPTIONS.md` (read these before choosing anything; do not repeat them).
Where better models would pay off, by the weakness they would fix:
| Task | Today | Weakness | Direction |
|---|---|---|---|
| Subject cut-out | U-2-Netp (+ gate, `mask_edge_ratio`) | glow / haze, fragments, the 3-family gate (C-23) | a stronger small matting / salient-object model; the gate decides which families are available (section 10) |
| Faces / heads | YuNet | misses illustrated and stylised faces; crop protection (section 8) | an anime / illustration-aware detector, or a head detector |
| Crop / saliency | gradient + subject mask | no aesthetic judgement | a small saliency or composition model feeding the crop metric |
| Title paint-out | MI-GAN (gated) | seams, ghost letters on large holes | a larger inpainter for big holes, only where the gate passes |
| Logo finding | `find_logo` heuristics + SGDB logos | no logo for many games | logo extraction from the capsule / hero |
| Depth | dev-only, never shipped | depth families need it | revisit only if size and speed allow |
Rules from before: ship only what runs on CPU in a few hundred ms, keep the bundle small, gate by quality, and measure before and after on the hard-capsule set.

## 13. Quick wins

**Done now (2026-11-12, source only; ships with the next exe build)**
- `used.family` now reports `layered` when `cutposter` / `atari` / `noirpanel` fall back (the 2.0.3 claim "the family actually printed" was wrong for these three). No pixel change (parity 0).

**Easy, not done (each a few hours; do together with the rewrite in section 11)**
- `value_hints` (one effect sentence per value) and rewritten hints (C-15, C-16).
- Delete the dead `Style` fields (C-18).
- `used.fallbacks` (C-04 / C-07 / C-08 reporting).
- Hide the studio-badge / score / subtitle toggles where the family cannot print them (C-09, C-10) using `DATA-PER-FAMILY.md`.
- Default `art_fx` / `cutout` to off for non-surprise use (C-19, C-21).

**Not easy (design work)**
- One front pipeline for Collector (C-01, C-02), picture-size mapping (C-14), the spine control (C-12), `--options --for-job` availability, the crop service and metric, hiding families the subject gate rejects.

**Do not do**: add more controls before the model in section 11 is agreed; ship previews picked by a pixel threshold.

## 14. How the audits were made, and how to re-run them

All are plain Python scripts that render through the engine. They live in `Scipts/audit/` (paths are relative; outputs go to `Build/audit/`). The three data scripts at the top and `make_data_table.py` / `make_option_cards.py` (in `Scipts/`) need the Delivery-style environment only for the cards. They are the **regression tests for the control model**: run them after any family or control change.

| Script | Answers | Time |
|---|---|---|
| `audit/applic_sweep.py` | which controls change which families (every value x every family x 2 games) | ~30 min |
| `audit/dep_sweep.py` | control A inert unless control B has certain values | ~15 min |
| `audit/asset_sweep.py` | which pieces each family uses (drop each, diff) | ~5 min |
| `Scipts/make_data_table.py` | which store fields each family prints | ~3 min |
| `audit/twins_sheet.py`, `audit/crop_sheet.py` | visual review sheets (near-twins; crops) | ~1 min |
| `Scipts/make_option_cards.py` | per-option preview cards (28 options, 100 images) - needs `preview_case` from the owner in v3 | ~5 min |

Results used above (kept): `Build/audit/applic.json`, `deps.json`, `asset_need.json`, `twins.jpg`, `crops.jpg`, and `Docs/guides/data_per_family.json`. Parity / lint / exe parity stay as before (`rebaseline.py --check`, `lintrun.py`, `exe_parity.py`).

---

## 15. *[v3 round 1, 2026-11-13]* What is done in source (engine 3.0.0, not yet frozen to an exe)

No visual feature was removed. Parity baselines were rebuilt (v2 seeds no longer reproduce, owner-approved). Git repo started in this folder.

| Item | What changed | Issues |
|---|---|---|
| Hero is an override, never a gate | `render()` drops a supplied hero unless `style.art_source = "hero"`. A hero that was downloaded but not chosen changes nothing, so seed + style give the same cover for everyone. `art_source` now works on all 22 hero-capable families | RC2, RC4, C-07, C-26 |
| Collector: one front pipeline | Real logo, grade and print-around-the-logo work on the capsule (logo printed whenever the picture shows no title of its own: none baked, or painted out). `spine_hue` alone switches the spine to the artwork colour | C-01, C-02, C-06 |
| Rental, Colour Spine, Noir, Paper Print | `front_art` gives the real logo on a title-free capsule; Rental's badge variant needs the logo only | C-01 |
| Title | `logo_title = false` removes the logo on every family (v2: 8 ignored it). The 80 % logo / 20 % typeset draw moved from `render()` into the art director, so it is in the returned style | C-04, C-05 |
| Picked families print as themselves | `cutposter` / `atari` / `noirpanel` chosen by the user: looser cut-out, else a die-cut picture window (noirpanel: whole picture inked). Auto draws are drawn again by weight instead of always becoming `layered`. `style.family` in a job now pins | RC3, C-23 |
| Nothing silent | `used.fallbacks = [{what, asked, did, why}]`, `used.assets_present`, `used.hero = real / capsule / not chosen` | RC3, C-03, C-08 |
| Availability per game | `--options --for-job job.json` -> `for_job.controls` (available + reason, per value), `for_job.families` (why a family does not suit this picture), `for_job.facts` | RC7, C-25, plugin ask D.1 |
| Emblem | "Best available" = icon, else a picture crop (from the capsule: no hero needed); a chosen icon is honoured | C-08 |
| Family bias | `FAMILY_WEIGHTS` square-rooted: most common family 11.8 % (about 20 % with the old fallbacks) -> 7 %, rarest 0.3 % -> 0.6 % (1,200 draws; even = 3 %) | owner 2026-11-13 |
| Pin stability (Collector) | Every random draw is made even when the option is pinned, so pinning one option no longer changes the seed's other choices | RC5 |

Plugin (Game Page Enhancer): sends `art_source: "hero"` when the user picks a hero source; shows a toast built from `used.fallbacks` after a run. It already fetched the logo and icon by default.

### Round 2 (2026-11-14), sheets in `Docs/Reviews/v3-round2/`

| Item | What changed |
|---|---|
| Stripes behind the character (`layered`) | Measured on the 50 reference capsules: the strict cut-out gate passed 24. `layered` now also uses a firm cut of the rejected mask (`FOCUS['fg_soft']`) when it covers 6-75 % of the picture; the stripes go behind the subject on BioShock, Tunic, Palia, Kingdom Come, Car Mechanic, Project Zomboid. **Selaco is only partly fixed**: U-2-Netp finds her head and chest armour, not the dark legs (`selaco-cutout-mask.jpg`), so a stripe passes behind the chest and over the legs. GrabCut refinement was tried and rejected (it leaks into the background on most capsules). The real fix is a better cut-out model |
| `layered` logo | Prints the real logo on a capsule with no title of its own (no hero needed) |
| Pin stability, all builders | `_po(pinned, drawn)`: 17 lazy draws in 10 builders now always draw, so pinning one option leaves the rest of the seed alone |
| Grid80 | Sleeve colour: v2 was yellow on almost every picture (`one_colour_ink`). Now one of eight period inks, at least 60 degrees of hue from the picture. The inset picture is larger (340x468, was 322x430) |
| Arcs | Eight grounds (warm cream, deep navy, clay, art tint x2 added; the two pale greys stay), heavy title (was a thin 48 px line), wider rainbow rule, slightly taller window. The window shapes are unchanged: a fan-shaped reveal is still an open design question for the owner |

### Round 3 (2026-11-14), sheets in `Docs/Reviews/v3-round3/`

Owner priorities for this round: cut-out model, depth + layering, the tape label in the notch, Pixel Art, flags / assets.

| Item | What changed |
|---|---|
| Cut-out model | Tested on Selaco + 50 reference capsules (`masks-capsule-u2netp-olddepth-newdepth-*.jpg`). **BiRefNet-lite fp16 (109 MB)**: the best mask, but 10 s per capsule on 4 CPU threads: rejected. **Depth Anything V2 small int8 (26 MB, 0.3 s)**: finds the WHOLE figure where U-2-Netp found a part or nothing (Selaco, Hades, Doom Eternal, Kingdom Come, Mad Max, MGS2, Stalker 2, Portal 2). Now a shipped, optional model: `Models/depth_anything_v2_small_q.onnx` (`build_sidecar.ps1` copies it; without the file the engine behaves as before) |
| Subject from depth | `vhs_models.depth_map` + `subject_depth`: per-row background depth (floors ramp, figures step), blob score (area x how far in front x centred x saliency), edge snapped to the picture with a guided filter. Confidence = the depth step across the outline. `_find_subject` uses it first (`FOCUS['fg_by'] = 'depth'`), U-2-Netp second. `VHS_DEPTHMODEL=0` turns it off |
| Layering | `layered`, `cutposter`, `atari`, `noirpanel` all read the new mask. Selaco: the stripes pass behind the whole figure. One character gate (`_subject_gate`) for the three cut-out families; a depth figure may run off the bottom edge |
| Title across the character | A baked title lying over the figure (Kingdom Come, Hades, Mad Max) is cut out with it: now reported as a fallback note instead of silently printing the title twice; an auto draw is drawn again |
| Depth print effects | `style.depth_fx` no longer needs a supplied depth picture: the model makes one |
| Tape label in the notch | `notch_label`: the paper label now comes out from under the sleeve and stops short of the tape's outer edge (it used to start at the outer edge). `tape-label-after.jpg` |
| Pixel Art (new family `pixelart`, 34 families) | `art_styles.pixel_art`: textures flattened, one colour per cell, dark edge pixels, small palette (the picture's own, or pico8 / c64 / gameboy) with ordered Bayer dither, nearest upscale. Title laid over at half-cell pixels (real logo or pixel lettering). Controls: `pixel_size`, `pixel_palette`. First look: `pixelart-first-look.jpg`; needs the owner's review |
| Noir Panel crash | The whole-picture ink path crashed when the picture window came back shorter than the panel (Doom Eternal): fixed |

**Not done yet** (next rounds): the merged control model (section 11: Spine, Picture size, labels + effect sentences, `preview_case`); crop service and metric (section 8); Arcs window shape; Pixel Art; other formats; freezing the 3.0.0 exe, Delivery refresh, and the plugin's settings panel reading `for_job`.

---

## Some other comments...

I would like to note that despite all of the complaints, when the outputs look good, the outputs LOOK GOOD! I love all of these!

![Selaco_00](D:\Code Projects\Steam Plugins\Artworks VHS Stylizer\Docs\Images\Selaco_00.jpg)

-   My only complaint when it comes to the image you are seeing, is that clearly the Art Director is biased and picks certain families FAR MORE OFTEN then others.

**Certain Families & Models will need to be improved however; not once did the depth detect the character and place the banner behind them:**
![image-20261113163100371](D:\Code Projects\Steam Plugins\Artworks VHS Stylizer\Docs\Images\image-20261113163100371.png)

## Resource Links

Using *Helldivers 2* as an example for these SteamDB links.

---Steam DB Links---
[SteamDB Metadata](https://steamdb.info/app/553850/info/)
[SteamDB Developer Link](https://steamdb.info/developer/Arrowhead+Game+Studios/)
[Small Capsule](6de866c6fb786949a92a28d12f3e1c02d91bce60/capsule_231x87.jpg)
[Header Image](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/850e2f9e5bb15c5706bb9a1edc832f4f782e8be5/header.jpg)
[Icon](https://shared.fastly.steamstatic.com/community_assets/images/apps/553850/5236dcc5d02b1f7aa199eef56253d20be87baef3.jpg)
[Client Icon](https://shared.fastly.steamstatic.com/community_assets/images/apps/553850/5236dcc5d02b1f7aa199eef56253d20be87baef3.ico)
[Main Capsule 2x](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/5dca2c120a87aeee02bbe8ed58711b4255c26228/capsule_616x353_2x.jpg?t=1793395133)
[Raw Page Background](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/5cfa51c014cd9ffd3cd5ae2e45cfc2673e8868d3/page_bg_raw.jpg?t=1793395133)

-Library Assets Full-
[Library Capsule](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/a79b4d13ce2b1e1379116085b4f97b45c14548ab/library_capsule.jpg)
[Library Capsule 2x](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/a79b4d13ce2b1e1379116085b4f97b45c14548ab/library_capsule_2x.jpg?t=1793395133) 
[Library Hero](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/6cb2177e422438e35b0cd1f1111a468130a83a11/library_hero.jpg)
[Library Hero Blur](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/6cb2177e422438e35b0cd1f1111a468130a83a11/library_hero_blur.jpg)
[Library Logo](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/2e110cff38f8762061969ac3679298f31d9addbe/logo.png)
[Library Logo 2x](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/2e110cff38f8762061969ac3679298f31d9addbe/logo_2x.png)
[Library Header](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/553850/850e2f9e5bb15c5706bb9a1edc832f4f782e8be5/library_header.jpg)

Additionally, there are MANY MANY MANY alternative methods of getting these assets. Here is a sourced list of alternative methods for grabbing Steam game artwork metadata assets:

### 1. Dedicated Web Scrapers & Asset Extractors

-   **Steam Asset Scraper (Myopic Design)**
    -   **What it is:** A dedicated, lightweight web utility explicitly built to fetch raw store and library assets from Steam.   
    -   **How it works:** You paste either a Steam store URL or a raw AppID, and it automatically pings and parses out direct links for headers, small capsules, main capsules, vertical capsules, page backgrounds, library capsules (`600x900`), library heroes (`3840x1240`), and transparent logos.   
    -   **Link:** [Myopic Design Steam Asset Scraper](https://myopic.design/tools/steam-asset-scraper/)   
-   **Steam.tools (Backgrounds / Inspect)**
    -   **What it is:** A community staple for browsing and inspecting game metadata, economy items, and background artwork at full resolution.
    -   **How it works:** While heavily tailored toward community market items and profile backgrounds, it provides deep asset indexing tools that reference raw CDN paths for games.
    -   **Link:** [Steam.tools](https://steam.tools/)

### 2. Direct Steam CDN & URL Patterns (The Source Engine

Instead of relying on web front-ends, you can pull assets directly from Valve’s Akamai/Fastly CDN endpoints using standard URL structures mapped to any valid `<AppID>`.   

-   **Library Covers (Vertical):**`https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/<AppID>/library_600x900_2x.jpg` (or standard `library_600x900.jpg`)   
-   **Library Heroes (Page Backgrounds):**`https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/<AppID>/library_hero.jpg`
-   **Transparent Game Logos:**`https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/<AppID>/logo.png`
-   **Store Headers:**`https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/<AppID>/header.jpg`

### 3. Local Cache Extraction (Installed Games)

If a game is already installed or has been downloaded/cached by your Steam client, the metadata assets are stored locally on your machine.

-   **Library Cache Directory:**`C:\Program Files (x86)\Steam\appcache\librarycache\`
    -   *What you'll find:* Inside this folder (named after the target AppID), Steam caches the exact `.jpg` and `.png` files for the currently active library capsule, hero, background, and logo that the client renders.
-   **Custom / Applied Grid Art:**`C:\Program Files (x86)\Steam\userdata\<YourUserID>\config\grid\`
    -   *What you'll find:* If you use custom artwork overrides (or tools like Steam Rom Manager / Decky Loader plugins), local user-applied custom capsules and grids are stored here.

### 4. CLI & Developer Automation Tools

-   **SteamFetch (`AFCMS/SteamFetch`)**
    -   **What it is:** A .NET command-line tool designed specifically to query Steam app product info anonymously and harvest raw library artworks (capsules, heroes, logos, headers) without requiring an API key or login.   
    -   **Commands:** Supports listing available variant languages and formats via `steam_fetch available <AppID>` or pulling single/batch assets via `steam_fetch single`.   
    -   **Link:** [GitHub - AFCMS/SteamFetch](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2FAFCMS%2FSteamFetch)

