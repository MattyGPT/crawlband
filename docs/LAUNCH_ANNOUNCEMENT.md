# CrawlBand Community Launch Announcement Kit (Long-Form)

Ready-to-post detailed announcement copy for **`r/roguelikes`**, **Angband forums (`angband.live` / oook)**, and **DCSS communities**.

*(Need a quick-read ~220-word version for Discord/HN/forums? See [`LAUNCH_SHORT.md`](LAUNCH_SHORT.md). Need X / Threads / Bluesky / Mastodon drafts? See [`SOCIAL_POSTS.md`](SOCIAL_POSTS.md).)*

---

## Headline Options

1. **CrawlBand (`v1.2.0`) — FrogComposband's 74-race, 43-dungeon kitchen-sink sandbox + 8 15–35 min Sprints & Micro-Games + DCSS 0.35.0 ergonomics, playable right in your browser (`crawlband.org/play`)** *(Best for `r/roguelikes`)*
2. **Introducing CrawlBand `v1.2.0`: FroxComposband modernized with HiDPI 5-pane SDL2, 2,228 CC0 32×32 tiles, WebAssembly browser play, 8 Sprints & Micro-Games, Auto-Explore, Stash Search & Artifact Sets** *(Best for Angband/variant forums)*
3. **What if FrogComposband had DCSS 0.35's UX, 32×32 CC0 tiles, 8 bite-sized Sprints, and instant browser play — without cutting a single monster race? Meet CrawlBand (`crawlband.org`)** *(Discussion starter)*

---

## Ready-to-Post Body

Hey folks! I'm excited to share **CrawlBand (`v1.2.0` / engine `7.3.pipari.5`)** — an open-source desktop-and-browser roguelike uniting **FrogComposband's maximalist sandbox** with **Dungeon Crawl Stone Soup (`0.35.0`)-inspired anti-tedium ergonomics**, **8 15–35 minute Sprints & Micro-Games**, and a native **HiDPI 5-pane SDL2 client + 2,228 audited CC0 32×32 tiles**.

- **Play Instantly in Your Browser (Zero Install, Persistent Saves):** https://crawlband.org/play
- **Jump Straight into a 15–35 Min Sprint:** [Crucible of Pits](https://crawlband.org/play?sprint=pits) · [The Iron Corridor (LineSprint)](https://crawlband.org/play?sprint=linesprint) · [The Crucible Draft](https://crawlband.org/play?sprint=draft) · [Beam & Bowling Dojo](https://crawlband.org/play?sprint=dojo)
- **Live Spoiler-Shielded Compendium / Catalog:** https://crawlband.org/catalog *(1,404 monsters, 405 artifacts, 4 Artifact Sets, 169 egos, 43 dungeons, 74 races × 52 classes)*
- **Source & Desktop Releases (`v1.2.0` — Linux, Arch/Omarchy, macOS arm64, Windows x64):** https://github.com/MattyGPT/crawlband

![CrawlBand 5-Pane HiDPI SDL2 Workstation in 32x32 CC0 Layered Tile Mode](screenshots/crawlband-tiles.png)

### TL;DR — What Is CrawlBand?

CrawlBand builds directly on **Gliktch's FroxComposband (`v7.3.2`)** (323 bugfix/QoL commits on top of **sulkasormi's FrogComposband**) with one guiding rule: **keep the glorious kitchen-sink sandbox, cut the un-fun chores.**

- **Play Full CrawlBand Right in Your Browser (`https://crawlband.org/play`)**:
  - Full client-side **WebAssembly (Emscripten + Asyncify + SDL2)** build of the exact 5-pane HiDPI workstation — zero server latency, live viewport reflow, instant **`F10` Tiles ↔ ASCII** toggle, top-HUD **Modes / Sprints Switcher**, and **persistent IndexedDB (IDBFS) saves** with one-click Backup Export/Import.
- **8 Moddable 15–35 Minute Sprints & Micro-Games (`lib/edit/sprints/*.txt`, `docs/SPRINTS.md`)**:
  - Every Sprint runs in an isolated `sprint_<slug>` save slot (never touching your Standard campaign!) via Desktop Birth Menu, CLI `-S <slug>`, or 1-click browser `?sprint=<slug>` links:
    1. **Crucible of Pits** (`?sprint=pits`): Stocked central shop hub + 14 escalating glass-walled chambers + boss vault.
    2. **The Iron Corridor** (`?sprint=linesprint`): Relentless 1-tile linear gauntlet with sidestep pockets + 5 milestone shop alcoves + corridor boss.
    3. **The Crucible Draft** (`?sprint=draft`): 10-wave gladiator arena with Pick-1-of-3 body-aware **Draft Pedestals** between waves.
    4. **Pocket Band** (`?sprint=pocket`): 10-floor compressed Angband tower (DL 10 → 100) + Hub Town Recall, Oberon at DL 90, Serpent at DL 100.
    5. **Apex Predator** (`?sprint=predator`): Monster-Race-only (`27` monster races!) 6-arena gauntlet at 8× XP + Pick-1-of-3 **Mutagen Shrines**.
    6. **The Four Vaults** (`?sprint=vaults`): 4 elemental wings guarding CrawlBand's 4 M4 Artifact Sets (`398..410`); completing any Set or slaying 2 wing guardians shatters the Central Crown Vault seal.
    7. **Beam & Bowling** (`?sprint=dojo`): 10-room curated tactics dojo teaching every new CrawlBand mechanic in 10 minutes.
    8. **The Infinite Ziggurat** (`?sprint=ziggurat`): 12 themed compact wave floors + optional post-win **Endless Mode**.
  - Plus, the entire Sprint engine (`src/sprint.c`) is **data-driven** — anyone can author a new micro-game in plain ASCII under `lib/edit/sprints/` with zero C code and validate it via `python3 scripts/validate_data.py`!
- **100% of FrogComposband's Maximalist Sandbox Intact**:
  - All **74 playable races** (47 standard + **27 monster races** — Dragons, Beholders, Hydras, Golems, Rings, Quylthulgs, Possessors), **52 classes**, **113 body templates**, **7 towns**, **43 themed dungeons**, and `classic_parody_content` ON by default (with a clean birth toggle for pure fantasy runs).
- **2,228 Audited CC0 32×32 Layered Tiles + Instant `F10` HiDPI ASCII**:
  - **2,199** strictly audited **CC0 1.0** sprites from DCSS `0.35.0` `rltiles/` (all 112 files in `TILES_UNDER_UNKNOWN_LICENSE.md` explicitly excluded) + **29 bespoke DCSS-matched CC0 32×32 sprites** packed into Atlas 5 (`atlas_custom.png`) including Beholder, Morgoth, Tonberry, Chest Mimic, Unicorn of Order, Sentient Ring, Quylthulg, Cyberdemon, and a cozy Player Home cottage (`F:81`).
  - 5-layer GPU renderer with paperdoll hero overlays (smartly skipped on non-humanoid monster races!), behind-body cloaks, branch floor underlays behind transparent features, 2px monster HP bars, status badges, invisible-foe ghosts, floating GPU hover tooltips, and instant **`F10`** Tiles ↔ ASCII switching (plus first-class `ncurses` `-mgcu` terminal support).
- **DCSS `0.35.0`-Inspired Anti-Tedium Ergonomics**:
  - Smart BFS Auto-Explore (`^O`), Global Stash/Home/Museum/Shop Search (`^F`), Safe World Fast-Travel Atlas (`|` / `X`) with `H:` theme/resist hints & `R:` capstone rewards on all 43 dungeons, Simulated Equipment Comparison Deltas (`[LOSES COVERAGE]` warnings), Zero generic hunger (racial diets stay!), Zero random elemental pack destruction, Unified Evoke (`h`/`x`), Sustained Utility Buffs (`P`), Dualswap (`K`), 0-turn Pet Orders & Recall (`p`), Smart Rest (`R&`), Ego Glossary (`~g`), Resistance `%` HUD (`C`), and Death Recaps.
- **Clean-Room Tactical Mechanics & Content (`BcadrenCrawl` / `KimchiCrawl` inspired)**:
  - **4 Multi-Piece Artifact Sets** (`398..410`, 13 pieces) live in `equip_sim_diff()` & `C`, **10 Tactical Monsters** (`1395..1404`) with **1-turn red-telegraphed dodgeable Wind-Up Beams** & non-destructive **Slot-Suppression Auras**, **6 Branded Caster Wizardstaves** + **3 Tactical Egos** (`of Bunkering` barricades, `Clawed` martial-arts gloves, `of Ricochet` slings), **Venom Shredding**, **Heavy Blunt Knockback-Bowling**, and **Ice/Obsidian Terrain Bridges**.
- **Desktop Packaging (`v1.2.0`) & Crash-Safe Engineering**:
  - Ready-to-play releases for **Linux x86_64**, **Arch / Omarchy Linux** (native `.pkg.tar.zst` + 1-line no-`sudo` `curl -fsSL https://crawlband.org/install.sh | sh` adding a `Super + Space` launcher icon), **macOS arm64**, and **Windows x64** — backed by atomic `.tmp` + `fsync` + `.bak` + `rename()` saves (backward-compatible with Frox/Frog `7.3.x` saves), Clang ASan/UBSan CI, and an 8-check data/keymap/sprite/sprint validator.

![CrawlBand Instant F10 HiDPI ASCII Mode](screenshots/crawlband-ascii.png)

![CrawlBand Simulated Equipment Comparison Delta & Multi-Piece Artifact Set Card](screenshots/crawlband-gear-diff.png)

### Warm Two-Lane Attribution & Licensing

CrawlBand exists because of two remarkable open-source roguelike lineages:

- **The Angband Codebase Line (Direct Engine Lineage):** **Moria** → **Angband** → **ZAngband** → **Hengband** → **PosChengband** (*Chris Robertson*) → **Composband** (*Gwarl*) → **FrogComposband** (*sulkasormi*) → **FroxComposband** (*Gliktch*, 323 bugfix/QoL commits).
- **The Crawl Design & Art Line (Clean-Room Inspiration & CC0 Art):** **Dungeon Crawl Stone Soup (`0.35.0`)** (anti-tedium UX inspiration + 2,199 strictly audited CC0 1.0 `rltiles/` sprites; **zero GPLv2+ DCSS code or data is copied**), **BcadrenCrawl** (0-turn pets, trade-off curses, branded staves, 2H bonuses), and **KimchiCrawl** (Artifact Sets, Venom Shred, Bunker shields, loot tier colors, pet recall).
- **Licensing Transparency:** New CrawlBand code is **GPL-2.0-or-later**; all 2,228 tiles are **CC0 1.0** (`lib/xtra/dcss32/LICENSE-CC0.txt`); bundled `LiberationMono-Regular.ttf` is **SIL OFL 1.1**; and as documented openly in `COPYING`, ~70 legacy 1997 Angband/Moria source files inherited from the Hengband/PosChengband tree retain their historical non-commercial copyright notice.

---

## Frequently Asked Questions (FAQ)

**Q: Can I try CrawlBand right now without installing anything?**
A: Yes! Open **https://crawlband.org/play** for the full client-side WebAssembly edition (Standard + all 8 Sprints & Micro-Games) with persistent IndexedDB saves and Export/Import backups. If you only have 15 minutes, click straight into **Crucible of Pits** (`https://crawlband.org/play?sprint=pits`) or the **Beam & Bowling** dojo (`https://crawlband.org/play?sprint=dojo`).

**Q: Why build on FroxComposband instead of rebasing onto Vanilla Angband 4.2?**
A: FrogComposband's heart — 113 custom body topologies, 27 playable monster races, Possessor/Mimic/Dragon evolution, the 7-town / 43-dungeon wilderness, `z-doc` rich-text UI, and decades of wild class mechanics — is deeply woven into its `PosChengband` engine. Building on Gliktch's clean FroxComposband `v7.3.2` fork preserves 100% of that incomparable content (and existing `7.3.x` saves!) while modernizing the client, safety foundations, Sprints, and UX directly.

**Q: Did you remove monster races, parody quests, or weird classes?**
A: Not a single one! All 74 races (including all 27 monster races), 52 active classes, 113 body templates, and 43 dungeons are intact — and *Apex Predator* (`?sprint=predator`) even puts all 27 monster races center stage at 8× XP! Classic parody content is ON by default, with a clean `classic_parody_content` birth toggle if you ever want a purely straight-faced high-fantasy run.

**Q: Can I still play in pure ASCII or in a terminal?**
A: Yes! Press **`F10`** at any instant (both on desktop and in the browser!) to switch between **32×32 CC0 Layered Tiles** and **Crisp HiDPI 32-Color ASCII** (with Wind-Up danger overlays in both modes). On Linux/macOS terminals, `./build/crawlband -mgcu` ships first-class `ncurses` support.

**Q: How are the DCSS tiles licensed?**
A: Strictly **CC0 1.0 Universal (Public Domain)**! `scripts/ingest_dcss_tiles.py` scans DCSS `0.35.0` `rltiles/`, programmatically excludes every one of the 112 files listed in `TILES_UNDER_UNKNOWN_LICENSE.md`, and packs 2,199 verified CC0 sprites alongside 29 original CrawlBand CC0 1.0 sprites (`2,228` total). Full audit trail is in `lib/xtra/dcss32/LICENSE-CC0.txt`.

Would love feedback, bug reports, Sprint run stories, and custom micro-game ideas — especially from FrogComposband, Angband, and DCSS veterans!
