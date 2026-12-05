# What Is CrawlBand?

**CrawlBand (`v1.2.0`)** is a modern, desktop-and-browser roguelike uniting **FrogComposband's maximalist kitchen-sink sandbox** with **8 15–35 minute Sprints & Micro-Games**, **Dungeon Crawl Stone Soup (0.35.0)-inspired anti-tedium ergonomics**, and a native **HiDPI 5-pane SDL2 client** (also compiled to WebAssembly) backed by **2,228 audited CC0 32×32 tiles** (`2,199` DCSS `0.35.0` + `29` bespoke sprites).

> *Keep the glorious buildcraft, 113 body topologies, and sprawling 43-dungeon world. Cut the un-fun chores.*

- **Play in Browser (Zero Install):** [https://crawlband.org/play](https://crawlband.org/play) (Standard + all 8 Sprints & Micro-Games, IndexedDB saves + Export/Import)
- **Website & Live Compendium:** [https://crawlband.org](https://crawlband.org) ([Compendium / Catalog](https://crawlband.org/catalog))
- **Source & Releases (`v1.2.0`):** [https://github.com/MattyGPT/crawlband](https://github.com/MattyGPT/crawlband)
- **Current Engine Version:** `7.3.pipari.5` (retains backward compatibility with FroxComposband / FrogComposband `7.3.x` savefiles)

---

## Why CrawlBand Exists

For decades, the two great pillars of traditional roguelikes excelled at opposite things:

- **FrogComposband** (and its bugfix successor **FroxComposband**) is the grandest sandbox in the genre: **74 playable races** (47 standard + **27 monster races** where you can play as a Dragon, Beholder, Hydra, Ring, or Possessor), **52 active classes**, **113 distinct equipment body templates**, **7 towns**, **43 themed dungeons**, **1,404 monsters**, **405 fixed artifacts**, and **169 ego types**. Nothing else matches its sheer build variety and emergent wildness.
- **Dungeon Crawl Stone Soup (DCSS)** spent two decades pioneering modern anti-tedium roguelike UX: smart auto-explore, global stash search, instant clear threat/burst readouts, zero busywork hunger clocks, zero random pack destruction, crisp 32×32 tiles with status overlays, and hybrid mouse/keyboard ergonomics.

CrawlBand does **not** strip FrogComposband down into a minimalist game. Every weird monster race, exotic body plan, deep wilderness town, and opt-in parody quest stays intact (`classic_parody_content` is even ON by default, with a clean birth toggle for pure fantasy runs). Instead, CrawlBand removes the friction that gets between you and the tactical decisions:

| Keep (The Maximalist Sandbox) | Cut / Modernize (The Un-Fun Tedium) |
|---|---|
| 74 races (47 standard + 27 monster races) & 52 classes | Generic hunger clocks (racial food like Vampires/Ents/Androids stays!) |
| 113 body templates, 7 towns, 43 dungeons, 92 quests | Random elemental inventory destruction (equipment wear stays tactical) |
| 1,404 monsters, 405 artifacts, 4 Multi-Piece Artifact Sets | Tedious town-to-town wilderness hoofing (safe World Fast-Travel Atlas) |
| 169 egos (incl. 6 Branded Wizardstaves & 3 tactical egos) | Split Wand/Staff/Rod guesswork (unified Evoke + clear device mechanics) |
| Deep Angband resistance/speed/spellcraft math | Opaque ID chores, hidden burst math, and fragile legacy terminals |

---

## Key Highlights at a Glance

- **5-Pane HiDPI SDL2 Workstation (`-msdl2`) & Browser Web Edition (`crawlband.org/play`)**: Single docked workstation window (Main Dungeon, Monsters, Objects, Equipment, Messages) with draggable splitters, live `Ctrl+`/`Ctrl-`/`Ctrl+Wheel` zoom, `F11` fullscreen, bundled SIL OFL `LiberationMono-Regular.ttf`, and instant **`F10` toggle** between **32×32 CC0 Layered Tiles** and **Crisp 32-Color ASCII** — running natively on Linux/Arch/macOS/Windows, in any modern browser via Emscripten WebAssembly (with persistent IndexedDB saves + Export/Import and top-HUD Modes/Sprints Switcher), or in classic `ncurses` (`-mgcu`) terminals.
- **8 Moddable 15–35 Minute Sprints & Micro-Games (`docs/SPRINTS.md`)**: Short-form modes (*Crucible of Pits*, *The Iron Corridor*, *The Crucible Draft*, *Pocket Band*, *Apex Predator*, *The Four Vaults*, *Beam & Bowling*, *The Infinite Ziggurat*) driven by plain-ASCII `lib/edit/sprints/*.txt` files with isolated `sprint_<slug>` save slots.
- **2,228 Audited CC0 32×32 Layered Visuals (`6` Atlases)**: 5-layer GPU tile renderer (`2,199` audited DCSS `0.35.0` CC0 tiles + `29` bespoke DCSS-matched CC0 sprites in Atlas 5 including Beholder, Morgoth, Tonberry, Chest Mimic, and cozy Player Home cottage `F:81`) covering **100%** of all 1,404 monsters, 536 object kinds, 188 terrain features, 74 player races, and 43 dungeon branches — plus all 52 Classes & 169 Egos in the web Catalog.
- **DCSS 0.35.0-Inspired Ergonomics**: Smart BFS Auto-Explore (`^O`), Global Stash/Home/Museum/Floor Search (`^F`), Simulated Equipment Comparison Deltas (`[LOSES COVERAGE]` warnings), Unified Evoke (`h` / Original `x`), Safe World Fast-Travel Atlas (`|` / Original `X`), Sustained Utility Buffs (`P`), Dualswap (`K`), 0-turn Pet Orders & Recall (`p`), One-Key Ignore (`!`), Searchable Ego Glossary (`~g`), and Death Recaps.
- **Fairer, Deeper Tactical Combat**: Telegraphed 1-turn **Wind-Up Beams** you can physically sidestep, temporary **Slot-Suppression** auras instead of permanent gear destruction, **Multi-Piece Artifact Sets** (`4` sets / `13` pieces), **Elemental Immunity Shredding**, **Bunker Shields**, **Clawed Gauntlets**, **Ricochet Slings**, **Heavy Blunt Knockback-Bowling**, **Ice & Obsidian Terrain Bridges**, and tamed `DISPEL_MAGIC` / summon leashing.
- **Crash-Safe Engineering**: Atomic `.tmp` + `fsync` + `.bak` + `rename()` saves, strictly async-signal-safe crash handlers, Clang ASan/UBSan CI, and a 29,233-token C-table data/keymap validator (`scripts/validate_data.py`).

---

## Lineage & Provenance

CrawlBand stands gratefully on the shoulders of four decades of open-source roguelike development:

```text
Moria (Robert A. Koeneke, Jimmey Wayne Todd, Gary D. McAdoo)
  └─ UMoria / Angband (James E. Wilson, Alex Cutler, Andy Astrand,
       Sean Marsh, Geoff Hill, Charles Teague, Charles Swiger, Ben Harrison)
       └─ ZAngband
            └─ Hengband
                 └─ Chengband + Posband
                      └─ PosChengband (Chris Robertson)
                           └─ Composband (Gwarl / Gwilim Owen)
                                └─ FrogComposband (sulkasormi / Antero Sulka)
                                     └─ FroxComposband v7.3.2 (Gliktch — 323 bugfix & QoL commits)
                                          └─ CrawlBand (v1.2.0 / 7.3.pipari.5)
```

### External Inspirations & Audited Assets

- **[Dungeon Crawl Stone Soup (DCSS) `0.35.0`](https://github.com/crawl/crawl)**:
  - **Tileset**: CrawlBand's **2,228** 32×32 PNG sprites combine **2,199** sprites ingested reproducibly (`scripts/ingest_dcss_tiles.py`) strictly from the **CC0 1.0 Public Domain** subset of DCSS `rltiles/` (excluding all 112 files listed in [`TILES_UNDER_UNKNOWN_LICENSE.md`](https://github.com/crawl/tiles/blob/master/TILES_UNDER_UNKNOWN_LICENSE.md); zero unclear-license sprites shipped) plus **29** original CrawlBand CC0 1.0 bespoke sprites (`lib/xtra/dcss32/custom/`).
  - **UX & Anti-Tedium Design**: Clean-room inspiration for auto-explore, global stash search, unified evoke, targeting burst readouts, invisible-foe tracking, and streamlined consumables. **Zero GPLv2+ DCSS C++/Lua code or data is copied into CrawlBand.**
- **BcadrenCrawl & KimchiCrawl**: Clean-room mechanical inspiration for deployable terrain cover (Bunker Shields), ricochet slings, elemental immunity shredding, ice/obsidian terrain bridges, temporary slot suppression, and heavy-blunt knockback bowling.
- **Liberation Mono Font**: Bundled `lib/xtra/font/LiberationMono-Regular.ttf` (Google Corporation / Red Hat, Inc.) under the **SIL Open Font License 1.1** (`lib/xtra/font/LICENSE-FONT.txt`).

---

## Licensing & Asset Boundary

Because this codebase spans multiple generations of Angband variants, CrawlBand documents its exact licensing boundaries transparently in [`COPYING`](../COPYING):

1. **Original CrawlBand Code**: New code authored for CrawlBand (including `src/main-sdl2.c`, `src/sdl2-tiles.c`, `src/ui-tile-query.c`, `src/crawlband_ux.c`, `src/crawlband_sets.c`, `CMakeLists.txt`, and `scripts/*.py`) is licensed under **GPL-2.0-or-later**.
2. **GPLv2 / Dual-Licensed Angband Code**: Post-2009 Angband-derived and GPL-headered files remain under **GPLv2** (or later where noted).
3. **Legacy 1997 Angband / Moria Code (~70 files in `src/`)**: Roughly 70 legacy files inherited via `ZAngband -> Hengband -> PosChengband -> FrogComposband` predate Vanilla Angband's 2009 GPLv2 relicensing and retain the historical 1997 Angband/Moria notice (*educational, research, and not-for-profit distribution*). Accordingly, the combined work remains subject to that historical non-commercial notice unless and until those remaining files are replaced or cleared.
4. **Third-Party Assets**: All **2,228** tiles (`2,199` DCSS `rltiles` + `29` original CrawlBand bespoke sprites) are **CC0 1.0 Universal** (`lib/xtra/dcss32/LICENSE-CC0.txt`), and the bundled monospace font is **SIL OFL 1.1** (`lib/xtra/font/LICENSE-FONT.txt`).

---

## Next Steps

- Play immediately in your browser: **[crawlband.org/play](https://crawlband.org/play)** (or try a 15-minute Sprint in **[Sprints & Micro-Games](SPRINTS.md)**).
- Ready to dive into your first dungeon? Read the **[Modern First 30 Minutes Tutorial](TUTORIAL.md)**.
- Curious what changed from FroxComposband / FrogComposband? Read the **[Organized Change List](CHANGELOG.md)**.
- Sharing CrawlBand with friends or communities? Grab copy from **[Launch Announcement](LAUNCH_ANNOUNCEMENT.md)**, **[Short Launch Post](LAUNCH_SHORT.md)**, or **[Social Drafts](SOCIAL_POSTS.md)**.
- Want to browse all 1,404 monsters, 405 artifacts, 43 dungeons, and 74 races with a built-in Spoiler Shield? Visit **[crawlband.org/catalog](https://crawlband.org/catalog)**.
