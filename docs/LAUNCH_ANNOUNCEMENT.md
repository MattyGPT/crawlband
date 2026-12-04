# CrawlBand Community Launch Announcement Kit

Ready-to-post announcement copy for **`r/roguelikes`**, **Angband forums (`angband.live` / oook)**, and **DCSS communities**.

---

## Headline Options

1. **CrawlBand (`v1.2.0`) — FrogComposband's 74-race, 43-dungeon kitchen-sink sandbox + 8 15–35 min Sprints & Micro-Games + DCSS 0.35.0 ergonomics + HiDPI SDL2 & instant browser play at `crawlband.org/play`** *(Best for `r/roguelikes`)*
2. **Introducing CrawlBand: FroxComposband modernized with HiDPI 5-pane SDL2, 2,199 CC0 32×32 tiles, Auto-Explore, Stash Search, Artifact Sets & telegraphed Wind-Up Beams** *(Best for Angband/variant forums)*
3. **What if FrogComposband had DCSS 0.35's UX, 32×32 CC0 tiles, and zero busywork — without cutting a single monster race? Meet CrawlBand (`crawlband.org`)** *(Punchy discussion starter)*

---

## Ready-to-Post Body

Hey folks! I'm excited to share **CrawlBand (`v1.2.0` / engine `7.3.pipari.5`)** — an open-source desktop-and-browser roguelike uniting **FrogComposband's maximalist sandbox** with **8 handcrafted 15–35 minute Sprints & Micro-Games**, **Dungeon Crawl Stone Soup (0.35.0)-inspired anti-tedium ergonomics**, and a native **HiDPI 5-pane SDL2 client + 2,227 audited CC0 32×32 tiles**.

- **Play Instantly in Browser (Standard + all 8 Sprints & Micro-Games, persistent saves):** https://crawlband.org/play (try the 10-min tactical dojo right now: https://crawlband.org/play?sprint=dojo)
- **Website & Live Spoiler-Shielded Compendium:** https://crawlband.org (browse all 1,404 monsters, 405 artifacts, 43 dungeons, 169 egos, and 74 races × 52 classes at https://crawlband.org/catalog)
- **GitHub & Source / Releases (`v1.2.0`):** https://github.com/MattyGPT/crawlband

![CrawlBand 5-Pane HiDPI SDL2 Workstation in 32x32 CC0 Layered Tile Mode](screenshots/crawlband-tiles.png)

### TL;DR — What Is CrawlBand?

CrawlBand builds directly on **Gliktch's FroxComposband (`v7.3.2`)** (323 bugfixes/QoL commits on top of **sulkasormi's FrogComposband**) with one guiding rule: **keep the glorious kitchen-sink sandbox, cut the un-fun chores.**

- **8 Moddable 15–35 Minute Sprints & Micro-Games (`lib/edit/sprints/`, `docs/SPRINTS.md`)**: Jump straight into short-form high-intensity runs with isolated `sprint_<slug>` saves — *Crucible of Pits*, *The Iron Corridor*, *The Crucible Draft* (Pick-1-of-3 Draft Pedestals), *Pocket Band* (10-floor compressed Angband tower DL 10–100), *Apex Predator* (Monster-Race-only 8× XP + Mutagen Shrines), *The Four Vaults* (M4 Artifact Set heist), *Beam & Bowling* (10-room CrawlBand tactics dojo), and *The Infinite Ziggurat* (+ Endless Mode).
- **100% of FrogComposband's Maximalist Sandbox Intact**: **74 playable races** (47 standard + **27 monster races** — Dragons, Beholders, Hydras, Golems, Rings, Possessors), **52 classes**, **113 body templates**, **7 towns**, **43 themed dungeons**, and `classic_parody_content` ON by default (with a clean birth toggle for pure fantasy runs).
- **Native 5-Pane HiDPI SDL2 Desktop Client (`-msdl2`) + `F10` Tiles ↔ ASCII Toggle**: Docked 5-pane workstation (Dungeon, Monsters, Objects, Equipment, Messages), draggable splitters, live `Ctrl+`/`Ctrl-`/`Ctrl+Wheel` zoom, bundled SIL OFL `LiberationMono-Regular.ttf`, optional floating GPU hover tooltips & mouse travel/inspect, and first-class `ncurses` (`-mgcu`) terminal support.
- **100% CC0 32×32 Layered Visuals**: 2,199 sprites audited strictly from DCSS `0.35.0`'s CC0 1.0 `rltiles/` subset (`0` excluded/unclear-license tiles), covering 100% of all 1,404 monsters, 536 object kinds, 188 terrain features, 74 player races, and 43 dungeon branches — with paperdoll hero overlays, 2px monster HP bars, status badges, and invisible-foe ghosts.
- **DCSS 0.35.0-Inspired Anti-Tedium Ergonomics**: Smart BFS Auto-Explore (`^O`), Global Stash/Home/Museum/Shop Search (`^F`), Safe World Fast-Travel Atlas (`|` / `X`) with `H:` theme/resist hints & `R:` capstone rewards on all 43 dungeons, Simulated Equipment Comparison Deltas (`[LOSES COVERAGE]` warnings), Zero generic hunger (racial diets stay!), Zero random elemental pack destruction, Unified Evoke (`h`/`x`), Sustained Utility Buffs (`P`), Dualswap (`K`), 0-turn Pet Orders & Recall (`p`), Smart Rest (`R&`), Ego Glossary (`~g`), and Death Recaps.
- **Clean-Room Tactical Content & Mechanics (BcadrenCrawl / KimchiCrawl inspired)**:
  - **4 Multi-Piece Artifact Sets** (`Golem Mech-Panoply`, `Archmage's Regalia`, `Olympian Aegis`, `Shadowstalker's Kit` — 13 pieces, fully integrated into `equip_sim_diff()` & `C` sheets)
  - **10 Tactical Monsters** featuring **1-turn Red-Telegraphed Wind-Up Beams** (sidestep to dodge!) and **Temporary Slot-Suppression Auras** (6–10 turns, non-destructive)
  - **6 Branded Caster Wizardstaves** + **3 Tactical Egos** (`of Bunkering` deployable barricade shields, `Clawed` martial-arts gauntlets, `of Ricochet` slings), **Venom Shredding**, **Heavy Blunt Knockback-Bowling**, and **Ice/Obsidian Elemental Terrain Bridges**
- **Crash-Safe Engineering**: Atomic `.tmp` + `fsync` + `.bak` + `rename()` saves (preserving Frox/Frog `7.3.x` savefile compatibility), async-signal-safe crash handling, Clang ASan/UBSan CI, and a 29,233-token C-table data validator.

![CrawlBand Instant F10 HiDPI ASCII Mode](screenshots/crawlband-ascii.png)

![CrawlBand Simulated Equipment Comparison Delta & Multi-Piece Artifact Set Card](screenshots/crawlband-gear-diff.png)

### Lineage, Attribution & Licensing

CrawlBand stands gratefully on the shoulders of **Moria** → **Angband** → **ZAngband** → **Hengband** → **PosChengband** (*Chris Robertson*) → **Composband** (*Gwarl*) → **FrogComposband** (*sulkasormi*) → **FroxComposband** (*Gliktch*).

- **Clean-room inspiration only**: Zero GPLv2+ code or data from DCSS, BcadrenCrawl, or KimchiCrawl is copied into CrawlBand.
- **Tileset**: Strictly the audited **CC0 1.0 Public Domain** subset of DCSS `0.35.0` `rltiles/` (all 112 files in `TILES_UNDER_UNKNOWN_LICENSE.md` explicitly excluded; reproducible via `scripts/ingest_dcss_tiles.py`).
- **Code licensing**: New CrawlBand code is **GPL-2.0-or-later**; as documented transparently in `COPYING`, ~70 legacy 1997 Angband/Moria source files inherited from the Hengband/PosChengband tree retain their historical non-commercial copyright notice.

---

## Frequently Asked Questions (FAQ)

**Q: Why build on FroxComposband instead of rebasing onto Vanilla Angband 4.2?**
A: FrogComposband's heart — 113 custom body topologies, 27 playable monster races, Possessor/Mimic/Dragon evolution, the 7-town / 43-dungeon wilderness, `z-doc` rich-text UI, and decades of wild class mechanics — is deeply woven into its `PosChengband` engine. Building on Gliktch's clean FroxComposband `v7.3.2` fork lets us preserve 100% of that incomparable content (and existing `7.3.x` saves!) while modernizing the client, safety foundations, and UX directly.

**Q: Did you remove monster races, parody quests, or weird classes?**
A: Not a single one! All 74 races (including all 27 monster races), 52 active classes, 113 body templates, and 43 dungeons are intact. Even FrogComposband's classic parody content is ON by default — with an opt-out `classic_parody_content` birth toggle if you ever want a purely straight-faced high-fantasy run.

**Q: Can I still play in pure ASCII or in a terminal?**
A: Yes! Press **`F10`** at any instant in the SDL2 desktop client to switch between **32×32 CC0 Layered Tiles** and **Crisp HiDPI 32-Color ASCII** (with Wind-Up danger overlays supported in both modes!). And if you prefer a classic terminal, `./build/crawlband -mgcu` ships first-class `ncurses` support with multi-pane layouts.

**Q: How are the DCSS tiles licensed? Is that compatible with Angband's license?**
A: Yes! CrawlBand ships *only* the **CC0 1.0 Universal (Public Domain)** subset of DCSS `0.35.0` `rltiles/`, verified programmatically by `scripts/ingest_dcss_tiles.py` against upstream's `TILES_UNDER_UNKNOWN_LICENSE.md` audit list (8,351 PNGs scanned → 112 excluded → 2,199 verified CC0 sprites packed). Full details are in `lib/xtra/dcss32/LICENSE-CC0.txt`.

**Q: Can I play CrawlBand in a browser without installing anything?**
A: Yes! Visit **https://crawlband.org/play** to launch the full 5-pane HiDPI WebAssembly (Emscripten + SDL2) edition directly in your browser, complete with 32×32 CC0 tiles, instant `F10` ASCII toggling, and persistent IndexedDB saves (`Ctrl+S` + one-click backup export/import).

Would love feedback, bug reports, build stories, and ideas — especially from FrogComposband, Angband, and DCSS veterans!
