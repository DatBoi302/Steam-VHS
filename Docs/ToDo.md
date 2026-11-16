# ToDo
**RULES (owner, always): 1. Never judge based just on code. ALWAYS visually judge, no exceptions. 2. Expect compaction after every turn: act accordingly and plan ahead.**
**CURRENT WORK LIST: `Docs/Round12-Checklist.md` (pass log, done through pass 4) and open bugs in `Docs/Issues.md`. State for a new agent: `.agents/handoff.md`.**
This is the currently the MOST recently created informational and instructional file. Everything else has come before it.
Below I will detail your current goal and workflow. You are to derive your workflow from this, along with the various tools the previous agents have built for verification. 

## The Loop

Relatively simple at its core, this is your testing loop: Pick a batch of families, 4-8 at a time (the less the better, as you can focus more). Pick what you are testing (sticker placement, wear & tear, etc.). Pick CONSTANT variables for everything else to help aid you in keeping a distinct visually before and after, for testing purposes. Finally, begin generating artworks focused purely on whatever feature or variable you are attempting to polish and harden. As you test, document whatever issues, bugs, area of improvement needed, and whatever other observations you feel are needed to be followed up.

Pick Variables & Testing Focus > Generate & Review > Document & Critique Issues/Improvements Needed > Loop

“Pass Rate” - We obviously want things to be perfect, so the wishful thinking pass rate is 10/10 Artworks not having any visual issues (my grading). However, given this project is an extremely modular and comprehensive stylizer for literally any artwork, I do not think that number is reasonable. Therefore, out of 10 generated artworks, the pass rate should be around 7-8. | Pass rate is not a fixed issue that a linter can resolve. Think of it this way: 10 artworks of the same family are generated, none have any MASSIVE issue that need addressed, but 1 of the 10 has a spine title that is a little hard to see. > I would consider this batch a pass at current time of writing this.

## Issues

-   Document the issues you notice as you critique, along with general areas you feel need improvements based on your visual judgement. Log issues can include possible suspects or likely causes, but not required.
-   Issue logging is **NOT** limited to whatever was being tested at the time. Not only is it preferred to document any issues that are noticed at any given time, I’d even go as far to say doing anything otherwise would be foolish.
-   Tip: Stress testing can help to both identify the variables producing an issue, but also to prove it is fixed once a fix has been built. 
    -   Stress Test: Generating an artwork sheet using the same baseline cover art, but with a wide variety of different variables

## Fixing

-   When to stop Critique Looping & begin fixing is generally up to you, the agent.
-   I would suggest not letting your issue list grow too large, and begin working on the issues you documented before things become overwhelming. Also weighing if more tests could expose new issues & improvements needed related to the current would-be worked on issue, thus being able to save time working on both.
-   When an issue has been fixed > Remove it from your issues log.

## Tips

-   I would personally suggest starting out doing 4x4x4 - 4 artworks generated, 4 different set variables for each artwork, 4 families per batch/at a time.

-   I would also suggest occasionally outputting artworks in question at a high resolution to better see the finer details that may have been missed at a lower scale.
-   The `Docs` folder holds many subfolders, of which include an enormous amount of reference material. Use as needed to help improve and aid your visual designs.
-   John - Me, I am your partner, use me as needed. Unsure about a design and need me to visual look at it? Can’t tell if something is an issue? I am here as needed. I often prefer to be contacted mid-turn, but that is in no way a rule.
-   **EXPECT ROUTINE COMPACTION** - can occur after any turn, so make sure things you need will not be lost due to this.