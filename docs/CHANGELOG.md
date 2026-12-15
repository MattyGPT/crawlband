# CrawlBand Change List & Source Attribution

**Release:** **`v1.4.0`** · **Engine Version:** `7.3.pipari.5` (branched from **FroxComposband `v7.3.2`**, `d6de564d`)

This document organizes every major change in CrawlBand by **category and source attribution** rather than raw commit spam, so both FrogComposband veterans and newcomers can see exactly what changed and why.

---

## What's New in `v1.4.0` — Unified Tabbed Options, Live Explainers, Scoring Banner & Birth Presets

- **FrogCrawl-Parity Options Architecture (`src/cb_options.{h,c}`, `src/cmd4.c`, `src/py_birth.c`, `src/main-sdl2.c`)**:
  - Replaced legacy `"FroxComposband Options"` / `"New Options Introduced in Frox"` branding and typos with a unified 9-tab options screen (`Featured`, `Birth`, `Input`, `Map`, `Text`, `Play`, `Alerts`, `Destroy`, `Lists`) supporting `Tab`/`[`/`]` tab cycling, live `/` search across all options, in-place `Enter`/`Space` toggling, and SDL2/WebAssembly mouse hover, click, and wheel scrolling.
  - Added a fixed-height 3-line **Live Explainer Panel** below the option list with dynamic, value-aware descriptions for every option and filled in all 15 previously missing `lib/help/option.txt` entries (195/195 full coverage).
  - Replaced cryptic `(*)` score markers with a live **Run Scoring** header banner (`STANDARD (1.00x Scored)` / `CHALLENGE (1.xx Scored)` / `MODIFIED (0.xx Scored)` / `UNSCORED`) and clear per-option score/status badges.
  - Added 1-click **Birth Presets** (`Modern`, `Classic`, `Challenge`, `Relaxed`), unified `easy_id` + `auto_id_gear` into a single 3-mode **Item Identification** selector (`Standard` / `Auto-ID All` / `Classic`) while maintaining 100% `v7.3.pipari.5` savefile compatibility, fixed legacy `lib/pref/pref-opt.prf` overrides that were disabling CrawlBand's modern defaults, and separated birth-locked worldgen rules from live mid-game-safe QoL toggles.
  - Unlocked `=` options browsing & safe QoL editing during Beginner Mode character creation, and added automatic cross-run QoL preference persistence (`crawlband-opts.prf`, synced to IndexedDB on Web PWA).
- **Web PWA Settings Bridge (`site/play.html`, `site/js/play.js`, `site/sw.js`)**:
  - Added a direct **Open Options (`=`)** button and clear device-vs-gameplay explanation inside the Web Settings modal, added `=` to the Controls Cheatsheet, updated the modal badge to `v1.4.0`, and refreshed the PWA service worker cache for the rebuilt `v1.4.0` WebAssembly bundle.

---

## What's New in `v1.3.3` — Native macOS & Windows App Icons + Polish

- **Native Desktop App Icons (`share/crawlband-1024.png`, `share/crawlband.ico`, `share/crawlband.rc`, `CMakeLists.txt`, `.github/workflows/ci-and-release.yml`)**:
  - Generated an Apple HIG inset rounded obsidian-gold squircle icon (`1024×1024` master → native `Contents/Resources/CrawlBand.icns` + `CFBundleIconFile` in `CrawlBand.app/Contents/Info.plist`) and a 7-resolution RGBA Windows icon (`16..256px` `crawlband.ico`) embedded directly into `crawlband.exe` via `windres`.
- **UX & Documentation Polish (`src/dungeon.c`, `docs/TUTORIAL.md`, `README.md`, `docs/design/`)**:
  - Clarified the Wizard mode denial message to tell players how to enable `allow_debug_opts` in `=` → Gameplay options.
  - Added a verified **Where Are My Savefiles?** platform table across Windows, macOS, Linux, Arch/Omarchy, and Browser IndexedDB, and archived CrawlBand's foundational architecture & sprite audit blueprints in `docs/design/`.

---

## What's New in `v1.3.2` — Windows Launch & Packaging Fix + GCU Bounds Fix

- **Windows Launch & Portable Bundle Fix (`src/variable.c`, `.github/workflows/ci-and-release.yml`)**:
  - Changed default `arg_webclient` from `TRUE` to `FALSE` (desktop sessions no longer default to hosted `angband.live` protected-session `flock()` mode, fixing the immediate *"can't create a protected session"* fatal error on Windows; hosted servers can still opt in with `-H`).
  - Updated the Windows x64 portable zip workflow to explicitly bundle MSYS2 UCRT64's dynamically loaded `SDL3.dll` (required by `sdl2-compat`) plus a full fixed-point `ldd` closure of all transitive DLLs, verified on every release by an isolated-`PATH` headless `crawlband.exe -msdl2 -t` smoke test on `windows-latest`.
- **Terminal (`-mgcu`) Bounds Fix & Layout Docs (`src/main-gcu.c`, `docs/TERMINAL_WINDOW_LAYOUT.md`, `src/cmd4.c`)**:
  - Fixed latent `MAX_TERM_DATA` (`10 -> 8`) out-of-bounds mismatch against `angband_term[8]` / `window_flag[8]`, added `@bivalence`'s GCU multi-window layout guide (`docs/TERMINAL_WINDOW_LAYOUT.md`), and updated `V` version info text from `FroxComposband` to `CrawlBand`.

---

## What's New in `v1.3.1` — Stability & Crash Hotfix

- **Store & Filtered Item-Prompt Crash Fix (`src/obj_prompt.c`, `src/shop.c`)**:
  - Fixed a `NULL` dereference in `_display_tiered_inv()` (`src/obj_prompt.c:357`) where empty inventory slots were passed directly to filter predicates without checking `obj != NULL`, resolving `SIGSEGV` crashes when selling/donating in shops (`_general_will_buy` and all 11 store callbacks) and across filtered item prompts (`q`/`r`/`w`/`h`).
  - Added defensive `NULL` guards across `_will_buy()`, all 11 store callbacks, and `_count_lines()`, plus safe `page_size >= 1` clamps preventing small-terminal division-by-zero (`SIGFPE`).
- **Terminal (`-mgcu`) Isolation & Multi-Window Hardening (`src/sdl2-vfx.c`, `src/main-gcu.c`)**:
  - Guarded all cosmetic VFX emitters and `sdl2_vfx_reset()` behind `vfx.initialized` so hybrid SDL2+GCU builds running in curses mode (`-mgcu`) make zero uninitialized SDL2 calls.
  - Clamped `Term_text_gcu()` copy lengths, fixed `Term_wipe_gcu()` width to use `td->r.cx`, and hardened `main-gcu.c` multi-window dimension checks against out-of-bounds terminal geometry.

---

## What's New in `v1.3.0` — Combat Juice, HD-2D Depth, Audio, Offline PWA & Handhelds

*(Clean-room UX & visual inspiration; zero third-party AGPL code, shaders, or non-CC0 assets copied.)*

- **Non-Blocking Combat Juice (`src/sdl2-vfx.{h,c}`, `< 120ms`, Zero Input Latency)**:
  - Fixed 64-slot ring buffer ticked at 60 FPS inside `sdl2_present()` strictly over already-resolved turn state (coalesces cleanly during fast keyboard hold — never stalls veteran play):
  - Melee lunges (`~85ms`) & target recoil (`~60ms` + hit flash + subtle crit micro-nudge), 1px-outlined floating `GF_*` color-coded damage/status popups (`-42`, `CRIT -118!`, `+85`, `IMMUNE`, `STUN`), elemental projectile trails & crisp `2×2` pixel sparks, **Knockback-Bowling slide** animations + impact dust rings, **pulsing Wind-Up Beam** lock-on vectors + discharge flashes, **trailing monster HP-bar drain** chunks, and a configurable **Low-HP crimson edge vignette** (`< 30% HP`, respects `no_screen_flash`).
- **HD-2D Tabletop Wall Depth & Atmospheric Polish (`src/ui-tile-query.{h,c}`, `src/sdl2-tiles.{h,c}`)**:
  - 100% razor-sharp integer pixel art (`F10` ASCII mode untouched!): raised wall south-faces with 1px top highlight bevels and soft cast drop shadows onto open floor tiles south/east of walls, soft oval contact shadows under actors, detached shadows + phase-staggered strict integer `±1px` hover bob for `CAN_FLY` monsters (Beholders, Sentient Rings, Dragons, Angels, Vortices), warm amber torchlight near `@`, and smooth `120ms` LOS alpha cross-fades.
- **Opt-In Procedural Retro Audio (`src/sdl2-audio.{h,c}`, `site/js/audio.js`)**:
  - 100% original CC0 procedural PCM synthesizer (22050 Hz mono via `SDL_OpenAudioDevice` on desktop; Web Audio API in browser) covering combat hits/crits/misses, elemental spells, Knockback-Bowling, Wind-Up alerts, gold/artifact pickups, level-ups, stairs, doors, low-HP heartbeat, and Sprint victories — default OFF in browser until toggled in the HUD with volume control.
- **True Offline PWA (`site/manifest.webmanifest`, `site/sw.js`, `site/assets/icons/`)**:
  - Install `https://crawlband.org/play` as a standalone offline app on Android, iOS/iPadOS, Chromebook, or desktop (`Install App` / `Ready Offline` HUD badge) — precaching the WASM engine, all 2,228 CC0 tiles, and all 8 Sprints for full offline play with IndexedDB saves.
- **Native & Browser Gamepad / Steam Deck + Mobile Touch HUD (`src/main-sdl2.c`, `site/js/play.js`, `docs/STEAM_DECK.md`)**:
  - Native `SDL_GameController` (Steam Deck / Linux / Windows / macOS) and browser `navigator.getGamepads()` with full 8-way movement, `LB` Run, `RB` command chords, Right-Stick targeting, and bundled CC0 Steam Library artwork (`share/steam/`).
  - Automatic Mobile & Tablet Touch HUD (`pointer: coarse` or HUD toggle): 8-way thumb compass, Primary Action Cluster with **Melee / Caster / Ranged presets**, collapsible Command Drawer, two-finger pinch-to-zoom, and automatic single-pane compact collapse on narrow screens (`<= 820px`).
- **1-Click `Juice: ON/OFF` (`Alt+J`), `SFX: ON/OFF` (`Alt+A`), Action Hint Strip & Explored Minimap (`Alt+M`)**:
  - 1-click master **`Juice: ON/OFF`** HUD toggle & **`Alt+J`** desktop hotkey (bidirectionally synced, toggling VFX + HD-2D Wall Depth + Idle Motion + Low-HP Vignette together alongside granular **Settings** checkboxes), 1-click **`SFX: ON/OFF`** (`Alt+A`), 1-line adaptive bottom hint strip (Keyboard / Gamepad / Touch by context), optional compact **Explored Level Minimap (`Alt+M`)**, and persisted settings (`sdl2-layout.ini` & `localStorage`).

---

## What's New in `v1.2.0` — Sprints & Micro-Games Edition (`7.3.pipari.5`)

- **Data-Driven Sprint & Micro-Game Engine (`src/sprint.{h,c}`, Savefile `v7.3.5`)**:
  - Brand-new declarative Sprint engine supporting `MAP`, `WAVES`, `TOWER`, and `STAGES` modes directly from pure-ASCII `lib/edit/sprints/*.txt` definitions (`S:` headers + standard `T:`/`L:`/`M:` room blocks), with 100% backward savefile compatibility (`v7.3.2`–`v7.3.5`).
  - Integrated into the Desktop Birth Menu (**Sprint / Micro-Game** picker), CLI (`crawlband -S <slug>`), and **Browser `?sprint=<slug>` Launcher** with isolated save slots (`sprint_<slug>`) that never overwrite Standard campaign saves.
  - Built-in anti-cheese rules (`ALLOW_RECALL`, `ALLOW_TELEPORT_LEVEL`), `SHOP_TIER` stock scaling, Pick-1-of-3 **Draft Pedestals** (`equip_can_wield()` smart-filtered), between-arena **Mutagen Shrines**, **Vault Seal** shattering, optional post-win **Endless Mode**, and speedrun Victory summaries in character dumps (`py_info.c`).
- **8 Official Handcrafted Sprints & Micro-Games (`lib/edit/sprints/`, see [`docs/SPRINTS.md`](SPRINTS.md))**:
  1. **`pits` (*Crucible of Pits*)**: Central shop hub + 14 escalating glass-walled chambers + sealed boss vault.
  2. **`linesprint` (*The Iron Corridor*)**: 1-tile linear gauntlet with 3×3 tactical alcoves + 5 milestone shops + corridor boss.
  3. **`draft` (*The Crucible Draft*)**: 10-wave gladiator arena with Pick-1-of-3 body-aware Draft Pedestals between waves.
  4. **`pocket` (*Pocket Band*)**: 10-floor compressed Angband tower (DL 10 → 100) + Hub Town Recall, Oberon at DL 90, Serpent at DL 100.
  5. **`predator` (*Apex Predator*)**: Monster-Race-only (`RACE_FILTER:MONSTER_ONLY`) 6-arena gauntlet at 8× XP + Pick-1-of-3 Mutagen Shrines.
  6. **`vaults` (*The Four Vaults*)**: 4 elemental wings guarding CrawlBand's 4 M4 Artifact Sets (`398..410`); completing any Set or slaying 2 guardians unseals the Central Crown Vault.
  7. **`dojo` (*Beam & Bowling*)**: 10 curated tactical puzzle chambers teaching Wind-Up Beams, Bunker Shields, Blunt Knockback-Bowling, Ricochet Slings, Elemental Bridges, Venom Shred, and Slot-Suppression.
  8. **`ziggurat` (*The Infinite Ziggurat*)**: 12 themed compact wave floors + optional post-win Endless Mode.
- **Browser Mode Switcher, Check 8 Validator & Modding Docs**:
  - Live **Mode / Sprint Switcher** in `crawlband.org/play`'s top HUD bar, 1-click **Sprints & Micro-Games** cards on `crawlband.org`, `site/data/sprints.json` catalog export, **Check 8 Sprint Validator** in `scripts/validate_data.py`, and full modding guide in [`docs/SPRINTS.md`](SPRINTS.md).
- **Visual Polish (`v1.1.1`–`v1.2.1`)**: Purged all DCSS `*_i_*` inventory corner overlay badges across classes, egos, items, WASM, and Check 7 (`0` badge leaks), and added a bespoke 29th CC0 sprite (`custom/player_home`) for the cozy Player Home cottage (`F:81:HOME`, bringing total tiles to **2,228** across 6 atlases).

---

## What's New in `v1.1.0` — Browser Web Edition (WASM) & Visual Sprite Polish

- **Play CrawlBand in Any Browser (`https://crawlband.org/play`)**:
  - Full client-side **WebAssembly (Emscripten + Asyncify + SDL2)** build of the exact 5-pane HiDPI workstation with zero server latency, strict CSP (`'wasm-unsafe-eval'`, no COOP/COEP required), instant `F10` Tiles ↔ ASCII HUD toggle, live viewport reflow, and **persistent IndexedDB (IDBFS) saves** with one-click backup downloads/imports.
  - Automated `build-wasm` CI job (`scripts/build_wasm.sh`) keeping all 3 bundle files (`crawlband.js`, `crawlband.wasm`, `crawlband.data`) comfortably under Cloudflare's 25 MiB per-file cap.
- **Tier 1 Visual Audit & 250 Verified CC0 Sprite Remaps**:
  - Fixed major visual bugs across monsters, player races, items, and terrain: **Beholder / Hydra / Death-Sword / Mimic** monster-race base tiles, **`player/race_shadow`** mapping, all **50 `item/amulet_amethyst` fallback leaks**, mismatched monster hijacks, and terrain `TRAP_TRAPDOOR` / `MIRROR` / `INVIS` features, plus sharper variety across Mushrooms, Potions, Scrolls, Spellbooks, Dragon Scale Mails, Pantheon Deities, and all 43 dungeon branch themes.
- **Tier 2 Custom Art Pack — 28 Bespoke DCSS-Matched 32×32 CC0 Sprites (`atlas_custom.png`)**:
  - Original **CC0 1.0** pixel-art sprites crafted to match DCSS `0.35.0`'s 1px dark outlines, top-left lighting, and fantasy palette (`lib/xtra/dcss32/custom/`), packed into **Atlas 5 (`atlas_custom.png`)** with dedicated **`A:<art_id>`** artifact-specific overrides for CrawlBand's signature fixed artifacts and Multi-Piece Artifact Sets.
- **In-Game SDL2 Layered Tile Engine Fixes (`src/sdl2-tiles.{h,c}`, `src/ui-tile-query.c`)**:
  - Added **Atlas 5 (`atlas_custom.png`)** support and **`A:<art_id>`** artifact tile lookups ahead of `(tval, sval)` base kinds.
  - Skipped humanoid paperdoll armor/weapon/cloak overlays on non-humanoid `mon/*` and custom monster-race base sprites so Dragons, Beholders, and Hydras look crisp instead of wearing floating human armor.
  - Fixed player **cloak Z-order** (drawn *behind* the base body), added **branch floor underlays** behind transparent doors/trees/shops/mirrors/glyphs, and fixed the `"item/gold"` fallback key (`"item/gold_01"`).
- **Full `crawlband.org/catalog` Visual Parity**:
  - Synced `atlas_custom.png` and `A:<art_id>` artifact art into the live web Compendium, and added tailored 32×32 sprites to all **52 Class** cards and **169 Ego** cards (100% visual coverage across every catalog tab).
- **Seamless Omarchy / Arch Linux Packaging**:
  - One-line no-`sudo` installer (`curl -fsSL https://crawlband.org/install.sh | sh`) registering the `Super + Space` launcher icon, native Arch `.pkg.tar.zst` release packages, and `crawlband-bin` AUR packaging templates.

---

## 1. Inherited Base: FroxComposband (`v7.3.2`)

CrawlBand builds directly on **Gliktch's [FroxComposband](https://github.com/Gliktch/froxcomposband)** (`v7.3.2`), preserving all **323 upstream bugfixes, UI/pet/Mogaminator/journey-travel QoL improvements, and clean LF history** on top of **sulkasormi's [FrogComposband](https://github.com/sulkasormi/frogcomposband)** (`PosChengband -> Composband -> FrogComposband`).

Retained 100% intact:
- **74 playable races** (47 Standard + **27 Monster Races**) and **52 active classes**
- **113 equipment body templates**, **7 towns**, **43 themed dungeons**, **92 quests**
- **Backward savefile compatibility** with FroxComposband / FrogComposband `7.3.x` savefiles (cleanly version-gated up through `v7.3.4`)

---

## 2. Desktop Client & Visuals *(Original CrawlBand + DCSS 0.35.0 CC0 Tiles)*

- **Full-Window HiDPI 5-Pane SDL2 Workstation (`-msdl2`)**:
  - Single docked desktop window with **5 live panes** (Main Dungeon, Monsters, Objects, Equipment, Messages), dynamic resize, draggable pane splitters, and `u16b` extended `z-term` glyph support.
  - **`F10`** instant toggle between **32×32 CC0 Layered Tiles** and **Crisp 32-Color ASCII**; **`F11`** borderless fullscreen; **`Ctrl+` / `Ctrl-` / `Ctrl+Wheel`** live HiDPI zoom.
  - Bundled **SIL OFL 1.1 `LiberationMono-Regular.ttf`** (`lib/xtra/font/`) with portable executable-relative asset discovery across Linux, Windows, and macOS.
  - First-class **`ncurses` (`-mgcu`)** terminal support preserved alongside SDL2.
- **2,199 Audited DCSS `0.35.0` CC0 32×32 PNG Tiles**:
  - Reproducibly ingested (`scripts/ingest_dcss_tiles.py`) strictly from the **CC0 1.0 Public Domain** subset of DCSS `0.35.0` `rltiles/`, excluding all 112 files listed in `TILES_UNDER_UNKNOWN_LICENSE.md` (`0` excluded files shipped).
  - Packed into 5 compact RGBA atlases (`1,296.7 KB` total) with **100% coverage** across all **1,404 monsters**, **536 object kinds**, **188 terrain features**, **74 player races**, and **43 dungeon branches**.
- **5-Layer GPU Tile Renderer & Hybrid Mouse UX**:
  - Layered compositing: Branch-themed terrain → Items & stack `+` badges → Paperdoll hero (weapon/shield/armor/cloak/helm/boots overlays) & monsters with 2px HP bars → Status badges (sleep, unaware, fleeing, confused, blind, haste, slow, friendly, summoned, poison, stun, invisible-foe ghost) → Red/amber **Wind-Up Beam** danger overlays (rendered in both Tile and ASCII modes; steady non-flashing mode when `no_screen_flash` is enabled).
  - Optional **floating GPU hover tooltips** (monster HP, speed delta, max burst vs. player resists, `VenomShred` stacks, Wind-Up danger warning, Artifact Set cards), **left-click smart travel**, and **right-click inspect** — never slowing down pure keyboard play.

---

## 3. Anti-Tedium & QoL Modernizations *(DCSS 0.26–0.35.0 Clean-Room Inspirations)*

*(Zero GPLv2+ DCSS code or data is copied into CrawlBand; every feature is implemented clean-room in CrawlBand's C engine.)*

- **Smart BFS Auto-Explore (`^O`)**: Explores nearest reachable unseen tiles, unopened doors, and wanted floor loot; halts immediately on hostiles, damage, traps, stairs, vaults, or `hitpoint_warn`; auto-rests first when hurt (`explore_auto_rest`).
- **Global Stash Search (`^F`)**: Live search across inventory, Home, Museum, town shops, and seen dungeon floors in one filterable menu.
- **World Fast-Travel Atlas (`|` / Original `X`)**: Tabbed Atlas of all 7 towns and 43 dungeons showing depth ranges, `H:` theme/resist hints, `R:` capstone rewards, and conquered/guardian state; safe zero-ambush fast-travel from town/surface (with pets intact) and read-only route planning underground.
- **Zero Generic Hunger Clocks**: Removed tedious calorie/starvation busywork while preserving tactical food items (mushrooms, Waybread) and fun racial feeding mechanics (Vampires, Ents, Androids, etc.).
- **Zero Random Elemental Pack Destruction**: Eliminated random fire/acid/cold/elec destruction of backpack potions, scrolls, and spellbooks (tactical equipment wear and gameplay balance remain intact).
- **Hybrid Streamlined Identification & `Scroll of Warding`**: Smooth single-step identification without busywork ID chores, plus `Scroll of Warding` (`tval 70, sval 63`) and `Quiver of Conservation` (`e_info 266`).
- **Unified Evoke (`h` / Original `x`, Roguelike `\h`) & Pruned Devices**: Single evoke menu for Wands, Staves, and Rods, deduplicated device clutter, unified Magic-Eater, and sharpened Devicemaster identity.
- **Simulated Equipment Comparison Deltas (`equip_sim_diff`)**: Live inspection/wielding diffs powered by the real stats engine (`calc_bonuses()`), surfacing AC, Speed, HP, Damage, Active Artifact Set changes, and bright **`[LOSES COVERAGE]`** warnings before swapping gear.
- **Sustained Utility Buffs (`P`) & Dualswap (`K`)**: Toggleable auto-maintained utility buff menu (`P`) and 1-key primary/secondary weapon/shield loadout swap (`K`).
- **Smart Status-Clearing Rest (`R&`) & One-Key Ignore (`!`)**: `R` defaults to `&` (clears HP, SP, and all temporary negative statuses including slot suppression); `!` ignores unwanted item types directly inside menus.
- **DCSS 0.35 Targeting Burst Readouts, Invisible-Foe Ghost & Death Recap**: Live max burst damage vs. your resists on targeting/recall, persistent last-known ghost marker for invisible attackers, searchable **Ego Glossary (`~g`)**, live **Resistance `%` HUD** on `C`, `no_screen_flash` accessibility toggle, and structured **Death Recaps** (last 10 events + unused escape items).
- **Modern Birth Onboarding**: Beginner Mode (`b`), color-coded `[Starter]` / `[Exotic]` / `[Challenge]` / `[Monster]` badges, live Race+Class synergy notes, and opt-in `classic_parody_content` birth toggle (default ON).

---

## 4. Combat Fairness, Gear & Pet Systems *(BcadrenCrawl & KimchiCrawl Clean-Room Inspirations)*

- **Multi-Piece Artifact Sets (`src/crawlband_sets.{h,c}`)**: Data-driven set registry integrated directly into `calc_bonuses()`, `calc_hitpoints()`, `equip_sim_diff()`, item inspection cards (`obj_info.c`), and `C` character sheets (`py_info.c`).
- **Telegraphed 1-Turn Wind-Up Beams (`RF7_TACTICAL_WINDUP`)**: Hostile planar foes lock a target corridor for 1 turn (`MFLAG2_WINDUP`), highlight the exact beam path in red/amber, and fire on the next turn — sidestepping out of the highlight dodges cleanly.
- **Temporary Slot-Suppression Aura (`RF7_SLOT_SUPPRESS`)**: Non-destructive tactical disruption that briefly silences 1 worn ring/amulet/cloak for 6–10 turns (magic-saveable, `R&`-restable, persisted in v7.3.4 saves) instead of permanently destroying gear.
- **Elemental Immunity Shredding**: Player `GF_POIS` hits, `OF_BRAND_POIS` melee/ammo/martial-arts strikes, and wielded `of the Flayed` Wizardstaves stack `venom_shred` (up to `3`), piercing Poison & Acid immunity/resistance by 1 tier and letting poison slays land through immunity.
- **Signature Tactical Egos & Melee Physics**:
  - **`of Bunkering` Shields (`276`)**: Activates `EFFECT_BUNKER_WALL` to raise a stone barricade on an adjacent floor tile (with box-in safety guard).
  - **`Clawed` Gauntlets (`277`)**: Rolls a random melee brand/slay and merges into unarmed martial arts (`tot_dam_aux_monk()`).
  - **`of Ricochet` Slings (`278`)**: `SV_SLING`-only ego giving a 40% chance on hit to ricochet for 75% damage to the nearest visible hostile within 4 tiles.
  - **Heavy Blunt Knockback-Bowling**: Killing a foe with a heavy `TV_HAFTED` weapon (`weight >= 120`) slams any hostile directly behind it along the attack vector for 25% killing-blow damage + brief stun.
  - **2H Bonus Property Slots & Trade-Off Curses**: Meaningful two-handed weapon incentives and high-risk/high-reward trade-off curses.
- **Dynamic Elemental Terrain Bridges**: Player `GF_COLD`/`GF_ICE` (power `>= 40`) freezes non-permanent water into walkable ice floor; `GF_WATER`/`GF_COLD`/`GF_ICE` (power `>= 60`) cools non-permanent lava into walkable stone floor.
- **Fairer Late-Game Magic & Pets**: Tamed `DISPEL_MAGIC` / summon leashing / retaliation fairness, **0-turn pet orders & Recall (`p`)**, and `pet_no_friendly_fire` ON by default.

---

## 5. Kitchen-Sink Content Pack (`lib/edit/`)

- **4 Multi-Piece Artifact Sets (`a_info.txt`, IDs `398..410`, 13 pieces)**:
  - **Golem Mech-Panoply (4 pcs, `398..401`)**: Golem Helm `'Aegis Core'`, Golem Plate `'Iron Bastion'`, Golem Gauntlets `'Piston Fist'`, Golem Greaves `'Treadplate'` *(2pc: +25 AC, rShards; 3pc: +3 STR/CON, Free Action; 4pc: +60 AC, +100 Max HP, Stun/Cut Immunity, +5 Speed)*.
  - **Archmage's Regalia (3 pcs, `402..404`)**: Wizardstaff `'Astral Conduit'`, Robe `'Starweave Mantle'`, Circlet `'Mind's Eye'` *(2pc: +2 INT/WIS, DEC_MANA; 3pc: +2 Spellpower, Mana Regen, rDisen)*.
  - **Olympian Aegis (3 pcs, `405..407`)**: Spear `'Skybreaker'`, Shield `'Stormwall'`, Cloak `'Galewing'` *(2pc: +10 To-Hit/To-Dam, rElec; 3pc: +8 Speed, Reflection, Telepathy, Hold Life)*.
  - **Shadowstalker's Kit (3 pcs, `408..410`)**: Dagger `'Nightfang'`, Soft Leather Armour `'Umbral Shroud'`, Pair of Boots `'Silent Step'` *(2pc: +5 Stealth, See Invisible; 3pc: +6 Speed, rDark, rBlind, +15 To-Hit, +30 thn/thb)*.
- **6 Branded Caster Wizardstaves (`e_info.txt`, IDs `270..275`)**: `of the Warped`, `of the Energetic`, `of the Flayed`, `of Shielding`, `of the Archmage`, `of Chaos-Weaving`.
- **3 Tactical Egos (`e_info.txt`, IDs `276..278`)**: `of Bunkering` (Shield), `Clawed` (Gloves), `of Ricochet` (Sling).
- **10 Clean-Room Tactical Monsters (`r_info.txt`, IDs `1395..1404`)**: Rift Lancer, Solar Arcanist, Null-Weave Orb, Void Disruptor, Acid-Spore Turret, Venom-Shred Basilisk, Harpoon Marauder, Ironclad Charger, **Golem Forgemaster** (`UNIQUE | GUARDIAN`), and **Apex Rift Warden** (`UNIQUE | TACTICAL_WINDUP | SLOT_SUPPRESS`).
- **All 43 Dungeons Annotated (`d_info.txt`)**: Added `H:` theme/recommended-resistance hints and `R:` capstone reward summaries across all 43 dungeons, plus 5 new capstone rewards on previously rewardless dungeons (`Castle`, `Anti-magic cave`, `Mount Olympus`, `Pyramidal mound`, `Asgard`).
- **Expanded Safe Caps (`misc.txt`)**: Raised headroom cleanly (`R:1800`, `K:900`, `F:320`, `A:512`, `D:64`) for future expansions.

---

## 6. Engineering, Safety & CI Foundations

- **Crash-Safe Atomic Savefiles & Signals**: Saves write `.tmp` + `fsync` + `.bak` + atomic `rename()`, check `EOF` on load, persist M2–M4 fields cleanly in `v7.3.3` / `v7.3.4` format without breaking `v7.3.2` saves, and use strictly async-signal-safe crash handling.
- **Security & Correctness Fixes**: Removed legacy `system()` shell-out sound hooks, added HTML `<meta>` escaping on character dumps, removed `easy_damage`/`easy_id` score penalties, fixed `monfear.txt` 1059/1060 label swap and spoilers UBSan issues, and enforced strict pure-ASCII across all C sources, help docs, and edited `lib/edit/` files.
- **Modern Build, Validator & Automated Releases**:
  - Out-of-tree **CMake** build (`-O2` Release default, optional `-DENABLE_SANITIZERS=ON` ASan/UBSan).
  - **7-Check Data & Keymap Integrity Validator (`scripts/validate_data.py`)**: Validates `misc.txt` headroom, 102 `d_info.txt` cross-refs, 982 `MON()`/141 `ART()` quest refs, `mon*.txt` IDs, `dungeon.c` ↔ `pref-key.prf` keymap reachability, **29,233 `F:`/`M:` flag tokens** & `B:`/`A:`/`S:` monster spells directly against live `src/init1.c`/`gf.c`/`monspell.c` tables, pure-ASCII guards, and 100% CC0 tile coverage (`R:1404/1404`, `K:536/536`, `F:188/188`, `P:74/74`, `B:43/43`).
  - **Cross-Platform CI & Release Matrix (`.github/workflows/ci-and-release.yml`)**: Automated GCC Release, Clang ASan/UBSan + headless SDL2 smoke tests, and tagged Linux/Windows/macOS release bundles.
