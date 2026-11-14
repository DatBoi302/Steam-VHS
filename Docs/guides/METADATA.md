# Metadata: what the covers print, and how it is retrieved

## Fields -> where they appear
| Meta field | Printed on | Source |
|---|---|---|
| title / subtitle | spine, band, title zone (subtitle from "Name: Edition" / "Name - Edition") | appdetails `name` (TM/R stripped) |
| dev / publisher | spine, credit line "PUBLISHER PRESENTS · A DEV PRODUCTION" (falls back to dev-only, then ellipsis) | `developers[0]`, `publishers[0]` (Inc./LLC/Ltd stripped; publisher dropped if == dev) |
| year | spine | `release_date.date` |
| tags (3 shown) | tag line `A // B // C`, horror/retro/etc. type | store community tags (store page `InitAppTagModal`), then genres; noise tags (Nudity, Great Soundtrack, Singleplayer...) filtered |
| all_tags | family choice only | same list, unfiltered, vote order |
| badge | `burst` starburst | categories: Free -> FREE TO PLAY, MMO, Co-op/Online Co-op -> CO-OP, Online PvP, Multi-player, Single-player -> 1 PLAYER |
| rating | `rating` box (+ MATURE/TEEN/EVERYONE/ALL AGES caption) | `required_age`, else ESRB/PEGI map, else mature content descriptors -> 18+ |
| score | `score` stamp | metacritic score ("CRITIC SCORE"), else >=200 reviews -> % positive ("USER SCORE") |
| slogan | budget-family header | original tagline table keyed by top-voted tag (`SLOGAN_BY_TAG`), fallback = first clause of short_description |
| catno | spine / band catalogue number | initials + appid % 10000 (stable per game) |
| runtime | header "NTSC HI-FI STEREO nnn MIN" | decorative, 90-150 min derived from appid |
| emblem | `emblem` label | hash of developer -> ring/shield/hex/star/globe + initials (no real logos) |

## Retrieval (Scipts\steam_meta.py, stdlib only, disk-cached per app)
1. `store.steampowered.com/api/appdetails?appids=ID&l=english&cc=us` -> name, developers, publishers, release_date, genres, categories, required_age, ratings, content_descriptors, metacritic, short_description, is_free.
2. `store.steampowered.com/appreviews/ID?json=1&num_per_page=0` -> `query_summary` (total_positive / total_reviews).
3. `store.steampowered.com/app/ID/` with age-gate cookies -> `InitAppTagModal([...])` = the community tags the store shows (needed: appdetails has genres only, no Horror/Anime/Souls-like).
4. Capsule: `cdn.akamai.steamstatic.com/steam/apps/ID/library_600x900.jpg` (+ `_2x`). Newer apps keep art in hash folders (see Millennium gotchas: `IStoreBrowseService`), so fallback may fail.
Rate limit ~200 req / 5 min / IP; the loader sleeps >= 1.1 s between uncached calls. Verified live on 24 apps (Docs\Corpus\cache).

## Inside Millennium (for P3; not built yet)
- Backend is **Lua**, not Python: the Python engine cannot run in the plugin as-is. Backend HTTP exists (`http.request`) but is serial/slow.
- Frontend `fetch` to `store.steampowered.com/api/appdetails`, `appreviews`, `api.steampowered.com/IStoreBrowseService/GetItems` works (CORS ok per Millennium notes) -> metadata can be fetched client-side and cached in the plugin's key-value store.
- Zero-network layer to try first (UNVERIFIED): `appStore.GetAppOverviewByAppID(id)` already holds display name, review percentage, store tag ids / category ids, playtime.
- Artwork application already exists: `SteamClient.Apps.SetCustomArtworkForApp(appid, base64, 'png', 0)` (type 0 = vertical capsule) -> a baked 600x900 PNG can be applied without touching Steam files.
- Decision needed: (a) bake covers offline with the Python engine, plugin only applies PNGs; (b) port the engine to canvas/WebGL in the frontend (needs fonts + the wear shaders rewritten).
