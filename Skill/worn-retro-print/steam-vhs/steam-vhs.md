# Steam library capsules as VHS sleeves

Scope: the 600x900 vertical library capsule. Heroes, wide capsules, logos and icons are separate slots (later); the thick-board look (`board=True`) is kept for box-set / wide capsules.

## Physical facts that decide the look
- A VHS sleeve is thick PAPER over a plastic case, not cardboard: tears and corner tips expose pale paper (board only for box sets). No dog-ears.
- Spine ~ 120 px of 600 (measured median 123; p10 97, p90 136). Real front panel ratio ~0.567, which is why margins/bands/extended canvas are authentic.
- Median real cover is clean; only ~10 % heavily worn.

## Asset sources (all key-less unless noted)
| Asset | Source | Notes |
|---|---|---|
| capsule | `cdn.akamai.steamstatic.com/steam/apps/<id>/library_600x900.jpg` (+`_2x`) | newer games sit in hash folders: use `IStoreBrowseService/GetItems` `assets.asset_url_format` + `library_capsule_2x` |
| logo (title) | `.../apps/<id>/logo.png` | RGBA, 42/50 test games; `library_logo.png` 404s |
| hero (title-free key art) | `GetItems assets.library_hero(_2x)` | carries NO title: needed for logo overlays |
| icon (emblem) | community icon `https://cdn.fastly.steamstatic.com/steamcommunity/public/images/apps/<id>/<hash>_full.jpg` (184 px, not all games) else SteamGridDB `icons/steam/<id>` png >= 128 | flat plain-disc icons are rejected for the subject crop |
| logo / hero fallback | SteamGridDB API v2 with the user's key, `logos/steam/<id>`, `heroes/steam/<id>` | selection policy below |
| metadata | `appdetails` (name, developers, publishers, release_date, genres, categories, required_age, ratings, metacritic, short_description), `appreviews` (user score), tag NAMES via store page `InitAppTagModal` (Python) or `GetItems.tagids` + `IStoreService/GetTagList` (frontend) | studio marks: see the studio mark row |
| studio mark | (1) `Resources/studios/<slug>.png` supplied by the user; (2) the studio's own Steam AVATAR: game store page links `/developer/<slug>` + `/publisher/<slug>`, that page's `og:image` = `avatars.fastly.steamstatic.com/<hash>_full.jpg` (184 px, usually the logo mark; verified GSC, Valve, Supergiant, Arrowhead, Activision, Massive Monster); printed as a round badge; (3) typeset wordmark | avatar is a square JPG: roundel, not a transparent logo |

Rate limits: appdetails ~200 req / 5 min / IP: sleep >= 1.1 s between uncached calls and cache every response on disk.

## SteamGridDB selection policy
Query static, sfw (`nsfw=false&humor=false&epilepsy=false`). Sort, first difference wins: English > style `official` > `white` > `black` > `custom` > fewer "odd" notes (shadow, purple, edited, translated, fan, remake, glow) > score > width (capped) > upvotes. Reject: animated, width < 200, aspect < .6 or > 9. Heroes: aspect 1.7-3.4, width >= 1200. A Hebrew "official" logo won before the language rule existed.
Priority for the LOGO in the plugin: user's own custom logo > SteamGridDB (chosen by policy or by the user in the browser) > Steam `logo.png` > typeset title. Per-game override fields: logo source, logo colours, title as logo/text.

## Metadata -> print mapping
title/subtitle (split on `:` or ` - `, strip TM/R), developer/publisher (strip Inc./LLC/Ltd; drop publisher if equal), year, tags (3 shown; noise tags like Singleplayer/Great Soundtrack hidden), badge (FREE TO PLAY / MMO / CO-OP / ONLINE PVP / MULTIPLAYER / 1 PLAYER from categories), rating (required_age > ESRB/PEGI map > mature descriptors), score (metacritic > >= 200 reviews as %), catno (initials + appid % 10000), runtime (decorative 90-150), tagline.
**Taglines are real or absent**: override > curated `taglines.json` by appid > first short store sentence (heuristics reject descriptions) > print tags. An invented tag-keyed table exists only behind `invent=True`.

## Steam / Millennium plugin facts
Backend is Lua (no Python), frontend `fetch` to store APIs works (CORS ok), RPC returns must be `json.encode`d, RPC answers cap at 8 MiB, plugin HTTP is serial. Apply art with `SteamClient.Apps.SetCustomArtworkForApp(appid, base64, 'png', 0)` (type 0 = vertical capsule; keep the original for "Reset"). See [plugin-integration.md](plugin-integration.md).
