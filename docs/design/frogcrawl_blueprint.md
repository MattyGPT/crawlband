# FrogCrawl — Master Architecture Blueprint, Verification Log & Build Roadmap

> **Status:** Complete Implementation-Ready Blueprint (Option 1 Deliverable)  
> **Project:** **FrogCrawl** — Sibling DCSS `0.35.0`-first game to **CrawlBand** (`crawlband.org`)  
> **Repository:** Dedicated sibling repo `/home/mgarland/Work/frogcrawl` (`github.com/MattyGPT/frogcrawl`), forked from `crawl/crawl@stone_soup-0.35` (`0.35.0`, **GPL-2.0-or-later**)  
> **Hosting:** Live WebTiles on Vultr Docker + `cloudflared` (`https://frogcrawl.crawlband.org`) · Static Twin-Pillars Portal & Compendium on Cloudflare Workers Static Assets (`https://crawlband.org/frogcrawl`)

---

## 1. Executive Summary & Locked Decisions

**FrogCrawl** is the mirror image of **CrawlBand**:
- **CrawlBand** (`crawlband.org`) starts from **Frog/FroxComposband** (74 races, 43 dungeons, 7 towns) and brings in **DCSS `0.35` anti-tedium ergonomics, CC0 tiles, and Sprints** in a `$0` client-side Emscripten WASM PWA.
- **FrogCrawl** (`frogcrawl.crawlband.org`) starts from **Dungeon Crawl Stone Soup `0.35.0` ("Winds of Chaos")** and expands its tight tactical loop with **multi-floor FrogComposband dungeon branches** hung across every tier (`Dungeon → Orc → Lair → Vaults → Depths → Zot → Post-Zot`), **10 balanced Frog Personalities**, iconic **Frog/Kimchi/BCadren species & backgrounds**, and the sharpest mechanical highs of **Kimchi Crawl** and **BCadrenCrawl**.

### Locked Architectural Decisions
1. **Sibling Game & Repo (`MattyGPT/frogcrawl`):** Separate GPLv2+ repo (clean legal firewall from CrawlBand's ~70 legacy 1997 non-commercial Angband C files; clean upstream `stone_soup-0.35` git history; independent C++17/WebTiles vs. C99/WASM CI pipelines).
2. **Engine Base (`crawl/crawl@stone_soup-0.35` / tag `0.35.0`):** Forked from the **stable `0.35` release branch** (Dec 4, 2026 release), NOT unstable trunk (`0.36-a0`) and NOT dormant/diverged `0.2x` forks (Kimchi/BCadren). Enables clean merges of post-tournament `0.35.1` bugfixes while inheriting `0.35.0`'s native `SLOT_WEAPON_OR_OFFHAND` / `MUT_WIELD_OFFHAND` dual-wield plumbing, Gale Centaur XL-5 branching evolution, unlimited consumables, zero piety decay, Talismans/Shapeshifting, Alchemy/Forgecraft, Xom overhaul, and The Gulch mutation catalysts.
3. **Web Delivery (`Vultr WebTiles + cloudflared` + Native Desktop CI):** Launch on live stateful WebTiles (`frogcrawl.crawlband.org`) with **Zero-Friction Guest Play → Claim Account**, live spectating, and server-verified morgues/leaderboards — paired with native Linux/Arch/macOS/Windows `TILES=1` releases for 0 ms offline play. *(Defer headless `pocketzot-engine`-style WASM WebWorker offline mode to v0.3 only if demand justifies it.)*
4. **Broader Multi-Floor Branch World (Anti-Inflation First):** Real multi-floor FrogComposband branches across 6 tiers, balanced by a condensed vanilla spine (`D:1–12`, `Lair:1–4`, `Vaults:1–4`), tier rotation pools (`Curated Rotation` default), specialized strategic rewards (Alt Runes, Reforge Anvils, Artifact Sets, Catalysts), and an opt-in `Grand Atlas` (all branches) preset.

---

## 2. Master Document Index

| Document | Scope & Ownership |
|---|---|
| **[`frogcrawl_blueprint.md`](./frogcrawl_blueprint.md)** *(this file)* | Executive index, cross-spec verification & canonical discrepancy resolutions, verified DCSS `0.35.0` codebase seam map, automated test gates, and ordered PR-by-PR v0.1 → v0.3 build/deploy roadmap. |
| **[`frogcrawl_content_and_branches.md`](./frogcrawl_content_and_branches.md)** | DCSS `0.35.0` delta table, complete 6-tier multi-floor Frog Branch DAG, implementation-ready specs for the 3 flagship v0.1 branches (*Camelot*, *Witch Wood*, *Crystal Castle*), 10 Frog Personalities, 5 v0.1 species, 2 backgrounds, core mechanics, 4 Sprints, and 4 Birth toggles. |
| **[`frogcrawl_ux_portal_and_ops.md`](./frogcrawl_ux_portal_and_ops.md)** | Twin-Pillars brand tokens (`crawlband.css`), `/frogcrawl` portal & shared Spoiler-Shielded Compendium, unified `/ladder` & `/morgues` (D1 + R2), Branch Atlas (`^O`) / Anti-YASD plaques / `equip_sim_diff` / RC editor UX, Vultr Docker + Nginx + `cloudflared` + R2 backup ops, Guest Play flow, Touch/Gamepad port, and 3-tier CC0 art pipeline + 11-sprite v0.1 manifest. |
| **[`cross_game_sync_and_repo_guide.md`](./cross_game_sync_and_repo_guide.md)** | Separate-repo ADR, live Omarchy workstation toolchain audit, strict GPLv2+ vs. 1997 Angband license firewall, 13-item Dual-Game Parity Matrix, PR-based catalog sync workflow, and 4-bucket bugfix/save-compat governance. |

---

## 3. Cross-Spec Consistency Audit & Canonical Resolutions

Before starting Option 3 implementation, all three companion specs were cross-checked against each other and directly against the live `crawl/crawl@0.35.0` repository tree. **The canonical rules below supersede any minor drift across individual companion specs:**

| # | Caught Discrepancy / Risk | Affected Spec(s) | Canonical Resolution (Authoritative for Option 3) |
|---|---|---|---|
| **1** | **64-bit Linux `RLIMIT_AS = 256 MB` crash footgun:** Setting virtual address space (`RLIMIT_AS`) to 256 MB will crash 64-bit C++17 + LuaJIT + SQLite `crawl` processes at startup/mapgen (virtual mappings easily exceed 300–512 MB even when RSS is 60–120 MB). | `ux_portal_and_ops.md:438` | Set **`RLIMIT_AS = 1024 MB`** (1 GiB virtual guard) in `process_handler.py` and enforce real RAM ceilings via Docker **`mem_limit: 3072m`**, **`pids_limit: 160`**, `max_connections = 64`, `max_games_per_ip = 2`, and idle reaping (`max_idle_time = 900`). |
| **2** | **DCSS `0.35.0` Equipment Slot & File Names:** Content spec cites legacy `EQ_OFFHAND`/`EQ_BOOTS`/`EQ_WEAPON` and `newgame_def.h` (underscore). | `content_and_branches.md:18,196,221,296` | Real `0.35.0` symbols are **`newgame-def.h`** (hyphen) and **`equipment-slot.h`** flexible slots (**`SLOT_WEAPON`**, **`SLOT_OFFHAND`**, **`SLOT_WEAPON_OR_OFFHAND`**, **`SLOT_BARDING`**, **`SLOT_WEAPON_STRICT`**, **`SLOT_TWOHANDER_OFFHAND`**) gated by **`MUT_WIELD_OFFHAND: 1`** (`dat/species/coglin.yaml`). |
| **3** | **Exact `0.35.0` Species YAML Skill Keys:** Content spec uses shorthand prose (`Poison/Alchemy`, `Slings/Ranged`, `Air`). | `content_and_branches.md:222,232,242` | `util/species-gen.py` requires exact `0.35.0` keys: `xp, hp, mp_mod, wl`, `short_blades, long_blades, axes, maces_and_flails, polearms, staves, unarmed_combat, ranged weapons` *(space!)*, `throwing, armour, dodging, stealth, shields, spellcasting, conjurations, hexes, summoning, forgecraft, necromancy, translocations, shapeshifting, fire_magic, ice_magic, air_magic, earth_magic, alchemy, invocations, evocations`. |
| **4** | **WebTiles Game Slot Config Location:** Ops spec mentions `webserver/config.py` for defining game slots. | `ux_portal_and_ops.md:444` | In DCSS `0.35.0`, declare versioned game & Sprint slots cleanly in **`webserver/games.d/frogcrawl.yaml`** (mirroring upstream `webserver/games.d/base.yaml`), keeping `config.py` for server/auth settings. |
| **5** | **Catalog Extractor Name & JSON Schema Drift:** UX spec names `scripts/build_frogcrawl_catalog.py` (`builds.json` + `spells.json`), while Sync guide names `scripts/export_portal_catalog.py` (`species.json`/`backgrounds.json`/`personalities.json` + `releases.json`, no `spells.json`). | `ux_portal_and_ops.md:125-134` vs. `cross_game_sync:138-154` | **Canonical script:** `scripts/build_frogcrawl_catalog.py`. **Canonical output (`site/data/frogcrawl/`):** `summary.json`, `branches.json`, `builds.json` *(containing `species[]`, `backgrounds[]`, `personalities[]` — matching CrawlBand's `builds.json`)*, `gods.json`, `spells.json`, `artifacts.json`, `monsters.json`, `sprints.json`, `releases.json`. |
| **6** | **6th Branded Caster Staff Name Drift:** Content spec has `Chaos-Weaving`, Sync guide swaps `Scoped` for `Archmage`, UX manifest swaps `Chaos-Weaving` for `Life`. | All 3 specs | **Canonical v0.1 6 Branded Staves:** **`Warped`**, **`Scoped`**, **`Flayed`**, **`Shielded`**, **`Energetic`**, **`Chaos-Weaving`** (matches `content_and_branches.md` §3.4 #4). |
| **7** | **Wind-Up Beams & Slot-Suppression Phasing:** Sync guide schedules both for `v0.2`, while Content spec puts both on v0.1 branch bosses (*Arthur*, *Gertrude*, *Refraction Weaver*, *Diamond Dragon*). | `content_and_branches.md:89,118,144,146` vs. `cross_game_sync:121-122` | **Ship minimal Wind-Up Telegraph + Temporary Slot-Suppression in v0.1 (PR #2/#5)** so all 3 flagship branches ship complete as designed (update Parity Matrix row to `v0.1`). |
| **8** | **Cross-Origin Live Feed CSP on `crawlband.org/frogcrawl`:** `site/_headers` locks `connect-src 'self' data:`. Direct browser fetch to `frogcrawl.crawlband.org/api/live-games.json` would be blocked unless CSP is loosened or proxied. | `ux_portal_and_ops.md:400` & `cross_game_sync:167` | **Proxy cleanly in `worker.js`:** Add `GET /api/frogcrawl/live` in `worker.js` fetching `https://frogcrawl.crawlband.org/api/live-games.json` with a 10-second Cloudflare edge cache (`cf: { cacheTtl: 10 }`). Keeps `crawlband.org`'s `connect-src 'self'` 100% locked down! |
| **9** | **Test CLI Flag & Minor v0.2 Boss Notes:** Sync guide writes `crawl --test` (double-dash) and `TILES=y`; Content spec names v0.2 bosses *Ubbo-Sathla* / *Loch Ness Monster* where `d_info.txt` uses *The Icky Queen* / *Grendel*, and UX sprite manifest leaves *Gertrude* (Wood:4 co-guardian) implicit. | `cross_game_sync:69,195`, `content_and_branches:158-159`, `ux_portal_and_ops:515` | Use **`./crawl -test`** (single dash) + **`make WEBTILES=1 FULLDEBUG=1 catch2-tests`** + **`TERM=dumb make WEBTILES=1 FULLDEBUG=1 test`** (with **`TAG_MAJOR_VERSION 34`**). Use Tier 1 `mon/humanoids/humans/enchantress` (or palette-tinted witch) for **Gertrude** in v0.1; align v0.2 *Icky Cave* (*The Icky Queen*) and *Tidal Cave* (*Grendel*) to `d_info.txt` when building v0.2. |

---

## 4. Verified DCSS `0.35.0` Codebase Seams, Pre-Flight & Automated Test Gates

### 4.1 Local Pre-Flight (Omarchy Host — Audited in `cross_game_sync_and_repo_guide.md` §2)
- **Ready:** `gh` authenticated as `MattyGPT`, **2.5 TiB free** on `/home/mgarland/Work`, `g++ 16.2.1`, `clang++ 23.1.5`, `make`, `bison`, `flex`, `perl`, `sqlite3`, `lua5.1`/`luajit`, `libpcre2`, `libpng`, `zlib`, `freetype2`, `sdl2`, `ncursesw`, `python3` + `PyYAML`, `docker 29.10`, `node`/`npm`, `magick`.
- **One-line install before PR 0:**
  ```sh
  sudo pacman -S sdl2_image python-tornado python-pillow ccache ninja
  ```
- **Host compiler/Python guardrails:** Pass `NOWERROR=y` (or `CXX=clang++`) locally if GCC `16.2.1` emits new pedantic warnings on `0.35.0`; always run CI & Vultr production WebTiles inside a **pinned Debian Bookworm + Python 3.11/3.12 Docker image** (avoiding rolling-release Python `3.14` Tornado edge cases).

### 4.2 Exact DCSS `0.35.0` Source Seams (`crawl-ref/source/`)

| Subsystem | Verified `0.35.0` Files | Implementation Notes |
|---|---|---|
| **Branches & Atlas** | `branch-type.h`, `branch-data.h`, `branch.h/.cc`, `ng-init-branches.h/.cc`, `dgn-overview.h/.cc`, `branch-data-json.h/.cc`, `dat/des/branches/*.des` | Keep `TAG_MAJOR_VERSION == 34` (`tag-version.h`); append all `BRANCH_FROG_*` right before `NUM_BRANCHES`. Reuse `branch-data-json.cc` for catalog/WebTiles branch metadata. |
| **Species & Backgrounds** | `dat/species/*.yaml`, `util/species-gen.py`, `species-def.h`, `species.h/.cc`, `dat/jobs/*.yaml`, `util/job-gen.py`, `util/form-gen.py` | Mirror `gale-centaur.yaml` for XL-5 branching evolution (*Dragon*) and `coglin.yaml` (`MUT_WIELD_OFFHAND: 1`) for offhand weapon slots. |
| **Birth & Saves** | `newgame-def.h`, `newgame.h/.cc`, `ng-setup.h/.cc`, `ng-init.h/.cc`, `ng-input.h/.cc`, `ng-restr.h/.cc`, `player-save-info.h`, `tags.h/.cc`, `tag-version.h` | Add `personality_type`, `world_preset`, and 4 birth toggles to `newgame_def`; guard serialization with `TAG_MINOR_FROG_*` entries. |
| **Combat & Dual-Wield** | `equipment-slot.h`, `player-equip.h/.cc`, `melee-attack.h/.cc`, `beam.cc`, `throw.cc`, `spl-cast.cc`, `terrain.cc` | Generalize `SLOT_WEAPON_OR_OFFHAND` + `MUT_WIELD_OFFHAND`; add once-per-turn retaliation cap, ranged sweet-spot, ricochet/piercing, branded staves, immunity shredding, ice/obsidian bridges, wind-up beams. |
| **Gods, Altars & Items** | `god-type.h`, `religion.h/.cc`, `god-prayer.cc`, `god-abil.cc`, `god-passive.cc`, `god-conduct.cc`, `art-data.txt`, `util/art-data.pl`, `mon-data.h`, `util/mon-gen.py`, `spl-data.h` | Altar Smashing hooks cleanly into `god-prayer.cc`; Pakellas aligns with `0.35` zero-decay / zero-gift-tax / forbidden-action rules. |
| **Sprints & WebTiles** | `sprint.h/.cc`, `dat/des/sprint/*.des`, `webserver/server.py`, `webserver/config.py`, `webserver/games.d/*.yaml`, `webserver/webtiles/`, `webserver/templates/`, `webserver/game_data/static/`, `tileweb.h/.cc` | Versioned game & Sprint slots live in `webserver/games.d/frogcrawl.yaml`. |

### 4.3 Mandatory Automated Verification Gates (Run on Every PR)

All commands run from `crawl-ref/source/`:

1. **Static Lint Gate (seconds):**
   ```sh
   util/checkwhite -n && util/unbrace -n && util/tiledef_lint && util/db_lint
   make -C webserver lint
   ```
2. **Art QA Gate (whenever touching `rltiles/`):**
   ```sh
   python3 scripts/qa_sprite_sheet.py --verify-all
   ```
3. **Fast C++ Unit Test Gate (Catch2 — every PR):**
   ```sh
   make -j$(nproc) FULLDEBUG=1 catch2-tests
   # Executes ./catch2-tests-executable (test_branch, test_ng-init-branches, test_species, test_player, test_items, test_mon-util, test_tags, etc.)
   ```
4. **Full Engine & Lua Integration Test Gate (every branch/species/content PR):**
   ```sh
   TERM=dumb make -j$(nproc) WEBTILES=1 FULLDEBUG=1 test
   # Targeted fast iteration: ./crawl -test rune-gen / ./crawl -test bstair-gen / ./crawl -test vault_catalog / ./crawl -test mut_species / ./crawl -test uniquegen
   ```
5. **Production Build Gate (WebTiles + Native Desktop):**
   ```sh
   make -j$(nproc) WEBTILES=1 USE_DGAMELAUNCH=1
   make -j$(nproc) TILES=1
   ```

---

## 5. Sequenced Delivery Plan: Option 2 → Option 3 PR Train

Every step is scoped to be **independently reviewable, strictly verified by automated gates, and ship-safe**. Estimated effort to live v0.1 launch: **~4–6 focused weeks**.

### Option 2 — Pre-Build Lock, Toolchain Setup & Art Verification (~1–2 Days)

1. **Install Missing Omarchy Dev Dependencies** *(or run strictly inside the pinned Debian Bookworm / Python 3.12 Docker image)*:
   ```sh
   sudo pacman -S sdl2_image python-tornado python-pillow ccache ninja
   ```
2. **Prototype & Verify the 11 Bespoke v0.1 CC0 Sprites:**
   - Implement `scripts/qa_sprite_sheet.py` (32×32 binary-alpha, color-count, CC0 manifest assertions + 5×5 DCSS `0.35.0` contact-sheet compositor in full LOS and dimmed fog-of-war).
   - Generate and visually approve all **11 Tier 2 sprites** (*Arthur Pendragon*, *Shelob*, *Bramble Rune*, *Diamond Dragon*, *Crystal Rune*, *Fairy base*, *Dragon Hatchling*, *Elder Great Wyrm*, *Shattered Altar*, *Reforge Anvil*, *Bunker Shield/Barricade*) alongside CrawlBand's reused Tier 1 CC0 sprites (`beholder.png`, `mirror_crystal.png`, `velvet_curtain.png`).
3. **Lock Option 1 Specs in Git:** Apply the 9 cross-spec consistency cleanups (§3) and commit/PR the 4 design docs under `docs/design/` in `MattyGPT/crawlband`.

---

### Option 3 — Ordered PR Train Across Both Repos (Automated Gates on Every PR)

| PR | Repo | Title & Primary Deliverables | Key Files Touched | Automated Verification Gate |
|---|---|---|---|---|
| **PR-0** | `MattyGPT/frogcrawl` | **Repo Bootstrap, Docker Toolchain & CI Baseline** — Fork/clone `crawl/crawl@stone_soup-0.35` (`0.35.0`) into `/home/mgarland/Work/frogcrawl`, create `MattyGPT/frogcrawl`, configure `upstream-dcss`, add pinned Debian Bookworm + Python 3.12 WebTiles `Dockerfile`, GitHub Actions CI (`Lint + Catch2 + Lua test + WEBTILES=1 + TILES=1`), and `FROGCRAWL-LICENSE.md`. | `.github/workflows/frogcrawl-ci.yml`, `deploy/frogcrawl/Dockerfile`, `README.md` | Baseline `make WEBTILES=1 FULLDEBUG=1 catch2-tests`, `TERM=dumb make WEBTILES=1 FULLDEBUG=1 test`, `make TILES=1`, and Docker WebTiles boot all green with zero gameplay diffs. |
| **PR-1** | `MattyGPT/frogcrawl` | **Birth & World Foundation** — Condense vanilla spine (`D:12`, `Lair:4`, `Vaults:4`); add 3rd birth axis (`Species × Background × Personality`) in `newgame-def.h` with **10 balanced Frog Personalities**, **3 World Presets** (`Curated Rotation`, `Frog-Forward`, `Grand Atlas`), and **4 Birth Toggles** (`AoO`, `Zot Clock`, `Frog Flavor/Parody`, `Coffee-Break`); keep `TAG_MAJOR_VERSION 34` with `TAG_MINOR_FROG_*` save guards. | `branch-data.h`, `newgame-def.h`, `newgame.cc`, `ng-setup.cc`, `ng-input.cc`, `tags.cc`, `tag-version.h`, `personality-data.h`, `catch2-tests/test_player.cc`, `test_tags.cc` | `util/checkwhite -n`, `catch2-tests` (personality + save round-trip unit tests), and `TERM=dumb make WEBTILES=1 FULLDEBUG=1 test`. |
| **PR-2** | `MattyGPT/frogcrawl` | **Core Kimchi & BCadren Tactical Systems** — Generalize `0.35.0` `SLOT_WEAPON_OR_OFFHAND` / `MUT_WIELD_OFFHAND` dual-wielding + once-per-turn retaliation cap + 2H bonus randart slot; Kimchi **Altar Smashing** (`god-prayer.cc`); zero-decay **Pakellas**; 6 canonical **Branded Caster Staves** (`Warped, Scoped, Flayed, Shielded, Energetic, Chaos-Weaving`); Ranged sweet-spot + Ricochet Slings + Piercing Crossbows + Mangonels; Bunker Shields & Sai; Trade-Off Curses; Immunity Shredding; Ice/Obsidian Bridges; **4 Multi-Piece Artifact Sets**; **Reforge Anvils**; minimal **Wind-Up Telegraph + Slot-Suppression** monster primitives. | `equipment-slot.h`, `player-equip.cc`, `melee-attack.cc`, `beam.cc`, `throw.cc`, `spl-cast.cc`, `terrain.cc`, `item-prop.cc`, `god-type.h`, `god-prayer.cc`, `god-abil.cc`, `god-passive.cc`, `art-data.txt`, `artifact-sets.h/.cc`, `mon-cast.cc`, `catch2-tests/test_items.cc` | `catch2-tests` (dual-wield timing, retaliation cap, set bonuses, altar smash, Pakellas piety) + full `WEBTILES=1 FULLDEBUG=1 test`. |
| **PR-3** | `MattyGPT/frogcrawl` | **Roster, 3 Flagship Multi-Floor Frog Branches & Multi-Branch UX** — Add 5 YAML species (*Hydra*, *Goblin*, *Fairy*, *Beholder*, *XL-Evolving Dragon* using Gale Centaur XL-5 evolution & exact `0.35.0` YAML skill keys) + 2 YAML backgrounds (*Noble* Bazaar, *Mirror-Master* + 4 reflection spells); append `BRANCH_CAMELOT` (3F off `D:10–12`), `BRANCH_WITCH_WOOD` (4F Lair S-branch, `RUNE_BRAMBLE`), and `BRANCH_CRYSTAL_CASTLE` (3F off `Depths:1–2`, `RUNE_CRYSTAL`) before `NUM_BRANCHES`; add `.des` vaults, monsters & bosses (*Arthur*, *Gertrude* + *Shelob*, *Ethereal Dragon* + *Diamond Dragon*); import Tier 1 + 11 Tier 2 CC0 sprites; ship **Branch Atlas (`^O`)**, **Anti-YASD Stair Plaques**, **Grouped/Fuzzy `G` Travel**, and DCSS **`equip_sim_diff`**. | `dat/species/*.yaml`, `dat/jobs/*.yaml`, `branch-type.h`, `branch-data.h`, `ng-init-branches.cc`, `dgn-overview.cc`, `travel.cc`, `describe.cc`, `mon-data.h`, `spl-data.h`, `dat/des/branches/{camelot,witch_wood,crystal_castle}.des`, `rltiles/`, `catch2-tests/test_{branch,ng-init-branches,species}.cc` | `qa_sprite_sheet.py --verify-all`, `util/tiledef_lint`, `catch2-tests`, `./crawl -test rune-gen bstair-gen mut_species vault_catalog uniquegen`, and full `WEBTILES=1 FULLDEBUG=1 test`. |
| **PR-4** | `MattyGPT/frogcrawl` | **4 v0.1 Sprints, Catalog Exporter & WebTiles UX/Ops Polish** — Add *Camelot Siege* & *Serpent's Spire* sprints + tune *The Pits* & *Line Sprint*; implement `scripts/build_frogcrawl_catalog.py` exporting canonical `site/data/frogcrawl/*.json`; configure versioned **`webserver/games.d/frogcrawl.yaml`** (`frogcrawl-0.1`, `frogcrawl-sprint-0.1`, `frogcrawl-dev`); wrap WebTiles in the 40px Obsidian & Emerald bar, add **1-Click Guest Play → Claim Account**, Visual `init.txt` RC editor, `/api/live-games.json`, Mobile Touch Compass, Steam Deck/Gamepad chords, and opt-in procedural `audio.js`; ship hardened `deploy/frogcrawl/{compose.yml,nginx-webtiles.conf,scripts/backup_r2.sh}` (`RLIMIT_AS = 1024 MB`, `mem_limit: 3072m`, `pids_limit: 160`, daily hot SQLite R2 backup, `cloudflared` tunnel). | `dat/des/sprint/*.des`, `sprint.cc`, `scripts/build_frogcrawl_catalog.py`, `webserver/games.d/frogcrawl.yaml`, `webserver/webtiles/`, `webserver/templates/`, `webserver/game_data/static/`, `deploy/frogcrawl/*` | `make -C webserver lint` + automated WebSocket Guest Play / Claim / Sprint smoke test + live soak-test & R2 backup restore drill on `frogcrawl.crawlband.org`. |
| **PR-5** | `MattyGPT/crawlband` *(Site & Portal Specialist)* | **Twin-Pillars `crawlband.org` Portal Redesign & Vultr Deployment Integration** — Add Frog Emerald / Zot Violet tokens in `site/css/crawlband.css`, `[ @ CrawlBand ] \| [ f FrogCrawl ]` topbar switcher, `/frogcrawl` landing + `/frogcrawl/guide` + `/frogcrawl/changes`, shared Spoiler-Shielded `catalog.html` consuming synced `site/data/frogcrawl/*.json`, live *"Now Descending"* strip via `worker.js` `GET /api/frogcrawl/live` edge-cached proxy (keeping `connect-src 'self'`), `site/sw.js` exclusion for `/frogcrawl/api/`, and `deploy/site/` docs/tunnel alignment for the sibling `frogcrawl` Vultr compose stack. | `site/css/crawlband.css`, `site/index.html`, `site/frogcrawl/*`, `site/catalog.html`, `site/js/catalog.js`, `site/sw.js`, `site/_redirects`, `worker.js`, `site/data/frogcrawl/*.json`, `deploy/site/README.md` | `python3 scripts/validate_data.py`, CSP cleanliness check, WASM `< 25 MiB` check, headless browser visual QA across desktop/mobile, and `npx wrangler deploy`. |
| **PR-6** *(Post-Launch / v0.1.1)* | Both Repos | **Native Desktop Releases (`v0.1.0`) & Unified `/ladder` + `/morgues`** — Tag `v0.1.0` in `frogcrawl` with Linux/Arch/macOS/Windows `TILES=1` GitHub Release binaries; add Cloudflare D1 (`LADDER_DB`) + R2 (`MORGUES_BUCKET`) to `crawlband/wrangler.jsonc`, Vultr HMAC verified morgue pusher, and opt-in CrawlBand `/persist/user/` Hall of Fame submit. | `frogcrawl`: release CI + morgue pusher<br>`crawlband`: `wrangler.jsonc`, `worker.js`, `site/ladder.html`, `site/morgues.html`, `site/js/play.js` | Full Release Day Sync Checklist (`cross_game_sync_and_repo_guide.md` §6.3) passing across both repos. |

---

## 6. Post-v0.1 Horizon (v0.2 → v0.3)

- **v0.2 (Full Multi-Branch Rotation & Extended Frog World — +6–8 weeks):**
  - Add 6–8 more multi-floor Frog branches (*Icky Cave* [`The Icky Queen`], *Tidal Cave* [`Grendel`], *Troll Cave*, *Snow Castle*, *Lonely Mountain*, *Anti-Magic Cave*, *Dark Cave*, *Dragon's Lair/Volcano*) + full `Curated Rotation` / `Frog-Forward` / `Grand Atlas` pools.
  - Add Tier 5/6 Extended & Post-Zot **Throne of Chaos** (*Oberon → The Serpent of Chaos*) with **"Chaos Ascended"** victory ladder.
  - Add BCadren god overhauls (*Bahamut & Tiamat*, Ritual *Kikubaaqudgha*, Twisted *Yredelemnul*), Kimchi *Two-Headed Ogre*, Frog *Possessor* prototype, and structured `tileweb.cc` JSON combat VFX/juice.
  - Open parallel `frogcrawl-0.2` WebTiles slot alongside frozen `frogcrawl-0.1` for 30–60 days on any `TAG_MAJOR_VERSION` bump.
- **v0.3 (Pantheons, Super-Extended & Optional Offline WASM):**
  - Add *Numenor/Atlantis*, *R'lyeh* (Doom + non-Euclidean vaults), and the 4-wing **Pantheon Vestibule** (*Mount Olympus, Asgard, Pyramidal Mound, Mount Meru*).
  - Evaluate `pocketzot-engine`-style headless `USE_TILE_WEB` WASM WebWorker offline mode (splitting tile PNGs out of `.data` to stay under Cloudflare's 25 MiB per-file cap) if player demand justifies the Emscripten build effort.
