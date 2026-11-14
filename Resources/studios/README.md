# Studio / publisher marks
Priority used by the engine (`studio_mark`):
1. `Resources/studios/<slug>.png` : a transparent logo you supply (slug = lower-case studio name, non-alphanumerics -> `-`, e.g. `gsc-game-world.png`). Printed as a logo.
2. **Steam's own studio avatar** (`assets.studio_avatar`): the developer / publisher store page (`store.steampowered.com/developer/<slug>`) has a 184x184 avatar, usually the studio's mark. Slug comes from the links on the game's store page. Printed as a round badge. (Fetched by `steam_meta.fetch_studio_avatar`; TS helpers `studioSlugs` / `studioAvatarUrl`.)
3. A typeset wordmark (plain | bar | box).
Avatars are square JPGs (no transparency), so they become roundels; a PNG here gives the cleaner transparent-logo look.
