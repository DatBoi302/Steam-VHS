# Roadmap - Finalizing v2

You've truly outdone yourself recently. I am not sure what caused the massive level of improvements, but the differences have been night & day in quality level. As such, I think it will be SOON time to repackage the .exe and ship the new docs to the other agent so they can properly hook up the new command flags with the sidecar. Below I will detail a list of tasks that you will be conducting in order to get everything in-line.
**Note:** 

-   We will most likely be reconviening in the future for more iterations, improvements, along with the inclusion of styling things such as the wide artworks and such. However, that is for another day.
-   Some of the items listed below may have already been mildly addressed.

*Feel free to give you opinion on any of the items below that you feel you might have a better or improved idea on*

Reference Material Folder for the specific items listed below can be found at `D:\Code Projects\Steam Plugins\Artworks VHS Stylizer\Docs\Examples\RoadMapRef`

## New Family + SGDB Dump

- Conduct a final sweep of the SGDB dumps (somewhat already done, pass can be light, if at all)
    - Use any data/info/inspiration gained from this sweep as you see fit.
 - I am particularly interested in seeing you rip additional label variants from these artworks; such as: different styles of "VHS" labels, various additional logos (Steam, Hi-Fi, Dolby, and others), and other logos that might be common that I am failing to mention specifically here.
    - I actually took the effort of download additional `svg` logo assets, and even bitmapping a few that I could not find; the only logo I was not able to obtain was the specific stylized Hi-Fi logo seen on the *No Mans Sky* cover art.
 - Specific reference images that I (John) will be attaching to help you add additional variety to our existing library,and/or improvements to our existing stylings. | What you can expect to see from these reference images/what to pull from them (these are the images located in the `RoadMapRef` folder:
    - General Visuals and Designs
        - One design I am particularly interested in is the one featured on the *Arc Raiders* cover art. The design itself is extremely accurate to the games art-style, being a retro-space-age colorful Atari Logo style game. (the “Atari Logo style” is a phrase I coined about the game, because the games logo looks just like the Atari logo lol)
        - This *Arc Raiders* design looks A LOT like one of our existing designs, however I would like to re-create our own that is more faithful to the one featured on the *Arc Raiders* cover art.
    - Cutout variety; including shadowing on one side to add depth
        - The images with “Cutout” in their name show a VHS Tape cutout where the bottom has a slight shadowing to it. This might be a good addition to our cutouts, possibly a variable.
    - New & Improved logos/labels/glyphs for Steam, VHS, and Hi-Fi
        - As stated above, nearly all of this have already been retrieved for you in the form of MOSTLY `svg` files, although there are a few other image files and a few sheets aswell.
    - Specifically an inverse version of our existing steam logo, where there is no circle and it is JUST the middle piece of the logo.
        - *Already done - edited the `svg` myself, you’re welcome*
    - **IMPORTANT:** Plastic improvements. | It's been under our nose this whole time! We've have an amazingly good example of a game cover, wrapped in plastic, in our SGDB dump folder this entire time! And its for one of my most favorite games of all time, "Disco Elysium". I think you can use this example image to really really hone and improve the current plastic design. I had prior thought that it was okay, but the more I look at our design for palstic, the more I still feel it could look better. So use that reference to give us a better plastic wrap design with some variety. 

## Couple of Amendments, Notes, Comments, etc.

- I've been mulling over your recent change that moved labels from the artwork to bottom section (in that family you sent me an output of IAmYourBeast), and I honestly don't know if moving them was the right call, if we should revert, or if we should just make it a variable.
    - Looking at the most recent outputs, it would seem that the labels/stickers/glyphs sometimes appear in both areas; therefore I GUESS this issue is null.
- How many families do we have that do the cover-art bleed into the spine, but make the artwork blurred (family is the one with the globe in the spine, you sent me a The Invincible output recently, it had the Due Back sticker, Preview Copy stamp). If we only have one like that, then I believe we should look into creating one more family with that same kind of spine, as those blurred bleed spines look good.

## Presets

- Broken up into two subpresets (possibly 3, see below):
    - Level of Wear & Tear
    - Family Styles & Groups (This means making each family its own preset, but also include more broad groups such as multiple families that are similiar, or things by their level/type of stylization)
    - (Possible 3rd subpreset) Level of busy-ness, I.E., how much is going on, how many stickers, etc. You know the deal...
- Basically when it comes to using presets, the user will choose from a list of options within each of these 2 (maybe 3) categories. All of the categories will also have an All option.
 - What Kind of design they want, either family specific or general grouping, how busy they want the output to be, and what level of wear & tear they want on their output.
 - They will still be able to both just generate random artwork, OR conversely fine tune the output settings very specifically.
- Wear & Tear Levels: I was thinking 3 options? Let me know if that sounds good. | Pristine, Average, & Poor. Pristine would be in the upper ~75% wear & tear range, many of these items would be Mint with plastic, while some would show very very little wear and tear. Average would be the ~40%-75% wear & tear range. Poor would be every below, roughly ~40% and downward wear & tear range, beat up, heavily used.
- Families: Self explanatory.
- Groups: Basically you just grouping multiple families together under simliar styles.

## Preview Cards

- This will most likely have to be discussed with one another before settling on an exact output, just so we don't have to play guessing games. Additionally, the output will follow an easy to understand naming structre and/or folder structure, in a deliverable folder to the plugin agent.
- What they are: The preview cards are our curated artwork outputs that will be using within the UI to show users the various choices/options/outputs.
- Wear & Tear:
    - Family: Undecided
    - Game: The Invincible
    - Notes: No stickers (labels and glyphs are fine), but same seed other than the wear and tear level
    - Outputs: 3 Artworks, one in perfect condition, one in average condition, and one in poor condition.
- Families:
    - Family: All
    - Game: Undecided (multiple most likely)
    - Notes: Nothing too special here, most likely will try to curate the outputs in a way that shows the user the clear differences in families.
    - Output: 1-3 ouputs per family, dependent on the number of games selected
- Groups:
    - N/A - Just going to possibly raise the ouput of families to 4 games, and then use that additional output to group together in the groups preview.

## Obligatory Docs

Obviously cleaning up and updating our docs for future improvements, this includes:

-   Whatever your workflow has been that has allowed you to become so superbly good at iterating, critiquing, and improving your designs.
-   The Skill associated with this project.
-   Other general documentation.

---

*Note: Use this RoadMap as a Rough Guide; explicit decisions might be made in chat*