# CrawlBand ↔ FrogCrawl: Repository Architecture, Toolchain Audit & Cross-Game Sync Guide

**Status:** Engineering Governance & Decision Record · **Scope:** `MattyGPT/crawlband` + `MattyGPT/frogcrawl`  
**Companion Design Specs:**
- Master Blueprint & Roadmap: [`frogcrawl_blueprint.md`](./frogcrawl_blueprint.md)
- Content, Mechanics & Multi-Branch Spec: [`frogcrawl_content_and_branches.md`](./frogcrawl_content_and_branches.md)
- UX, Portal, Art Pipeline & Vultr WebTiles Ops: [`frogcrawl_ux_portal_and_ops.md`](./frogcrawl_ux_portal_and_ops.md)

---

## 1. Architectural Decision Record: Separate Sibling Repo (`frogcrawl`) vs. Monorepo

**Decision:** Create **FrogCrawl** in a dedicated sibling repository at `/home/mgarland/Work/frogcrawl` (`github.com/MattyGPT/frogcrawl`), forked directly from upstream `crawl/crawl` (`stone_soup-0.35` / tag `0.35.0`), while keeping **CrawlBand** + the shared **`crawlband.org`** portal in `/home/mgarland/Work/crawlband` (`github.com/MattyGPT/crawlband`).

### Why a Sibling Repo Beats a Monorepo

| Dimension | Monorepo (`crawlband/frogcrawl/`) | Sibling Repo (`MattyGPT/frogcrawl`) — **Chosen** |
|---|---|---|
| **Licensing Firewall** | Dangerous: mixes **GPLv2+** DCSS source trees alongside CrawlBand's **~70 legacy 1997 Ben Harrison non-commercial Angband C files** (`COPYING`), risking accidental cross-inclusion and confusing downstream packagers/contributors. | **Clean legal boundary:** `MattyGPT/frogcrawl` is 100% pure **GPLv2+** (plus CC0 1.0 tiles/audio); `MattyGPT/crawlband` explicitly documents its mixed Angband/GPLv2 boundary in `COPYING`. |
| **Upstream Git History & Merges** | Impossible to cleanly `git fetch upstream` / cherry-pick DCSS `0.35.x` point-release bugfixes without subtree/submodule friction and a massive ~1.5 GB `.git` blob bloat inside `crawlband`. | **First-class upstream git workflow:** `origin` (`MattyGPT/frogcrawl`) + `upstream-dcss` (`crawl/crawl`), enabling clean `git merge` / `git cherry-pick` of `0.35.x` fixes and clean PR diffs. |
| **Build Systems & CI Cadence** | CrawlBand is **C99 + CMake + SDL2 + Emscripten WASM** (~14.65 MiB Cloudflare static bundle). DCSS `0.35.0` is **C++17 + GNU Make + Lua 5.1/LuaJIT + YAML + Python Tornado WebTiles + Docker**. Coupling them slows every CI run and complicates release tags. | **Independent CI & Releases:** CrawlBand tags `v1.x.y` (desktop + WASM PWA); FrogCrawl tags `v0.x.y` (WebTiles Docker image + optional native Linux/Arch/macOS/Windows SDL2 tiles builds). |
| **Portal Integration** | Slightly easier file edits, at the cost of mixing ~500k LOC of C++ into the web portal repo. | **Clean contract:** `frogcrawl` exports pure JSON catalog snapshots + release metadata via a small PR into `crawlband/site/data/frogcrawl/`, keeping `crawlband.org` lightweight and zero-build on Cloudflare Workers Static Assets. |

### Recommended Local Workspace Layout

```text
/home/mgarland/Work/
├── crawlband/          # origin: MattyGPT/crawlband (C99 engine + crawlband.org portal)
│                       # upstream-frog: sulkasormi/frogcomposband
│                       # upstream-frox: Gliktch/froxcomposband
└── frogcrawl/          # origin: MattyGPT/frogcrawl (GPLv2+ DCSS 0.35.0 fork + WebTiles)
                        # upstream-dcss: crawl/crawl (branch stone_soup-0.35 / tag 0.35.0)
```

---

## 2. Local Environment & Build Toolchain Audit

Audited directly on this **Omarchy (Arch Linux)** workstation prior to bootstrapping Option 3:

### 2.1 Git, GitHub CLI & Storage

| Check | Status | Verified Details |
|---|---|---|
| `crawlband` git remotes | **OK** | `origin` (`MattyGPT/crawlband`), `upstream-frog` (`sulkasormi/frogcomposband`), `upstream-frox` (`Gliktch/froxcomposband`) |
| `gh auth status` | **OK** | Logged in as **`MattyGPT`** (HTTPS, scopes: `repo`, `workflow`, `write:packages`, `read:org`, `gist`) — ready to create `MattyGPT/frogcrawl` via `gh repo create` |
| Disk space (`/home/mgarland/Work`) | **OK** | **2.5 TiB free** (`3.7T` total, `34%` used) — ample room for DCSS clones, debug builds, and Docker layers |

### 2.2 Compilers, Build Tools & Runtime Dependencies

| Component | Status | Installed Version | Needed For |
|---|---|---|---|
| `g++` / `clang++` | **OK** *(see note)* | GCC `16.2.1` / Clang `23.1.5` | DCSS `0.35.0` C++17 core & WebTiles binary |
| `make` / `cmake` | **OK** | GNU Make `4.4.1` / CMake `4.5.1` | DCSS `Makefile` (`crawl-ref/source`) & CrawlBand CMake |
| `bison` / `flex` / `perl` | **OK** | Bison `3.8.2`, Flex `2.7.9`, Perl installed | DCSS vault/parser generation & build scripts |
| `pkg-config` | **OK** | `3.0.11` | Library discovery |
| `sqlite3` (CLI + lib) | **OK** | `3.54.1` | DCSS saves, bones, milestones, WebTiles `passwd.db3` |
| `lua5.1` / `luajit` | **OK** | Lua `5.1.5` / LuaJIT `2.1` | DCSS embedded Lua vaults & RC scripting |
| `libpcre2-8` / `libpcre` | **OK** | PCRE2 `10.49` / PCRE `8.45` | DCSS regex engine |
| `libpng` / `zlib` / `freetype2` | **OK** | `1.6.59` / `1.4` / `26.7.20` | DCSS tile packing (`rltiles`) & font rendering |
| `sdl2` / `SDL2_ttf` / `gl` / `glu` / `x11` | **OK** | SDL2 `2.32.74`, TTF `2.24.0`, GL `1.2`, GLU `9.0.3` | Native desktop SDL2 builds |
| `ncursesw` | **OK** | `6.6.20251230` | Console/terminal DCSS & CrawlBand GCU builds |
| `python3` + `PyYAML` + `requests` | **OK** *(see note)* | Python `3.14.10`, PyYAML `6.0.4`, Requests `2.34.2` | DCSS `util/species-gen.py`, `dat/` YAML generators |
| `docker` | **OK** | Docker `29.10.1` | Reproducible WebTiles container & Vultr deployment |
| `node` / `npm` | **OK** | Node `v26.13.1` / npm `11.20.0` | Cloudflare `npx wrangler` deploy & JS linting |
| `magick` (ImageMagick 7) | **OK** | `7.1.2-36` | Sprite sheet packing & PNG conversion |
| `emsdk` (`emcc`) | **OK (inactive)** | Present at `~/.local/share/emsdk` (auto-sourced by `scripts/build_wasm.sh`) | CrawlBand WASM builds |
| **`python-tornado`** | **MISSING** | — | Required to run DCSS WebTiles (`webserver/server.py`) natively outside Docker |
| **`sdl2_image`** | **MISSING** | — | Required for native desktop `make TILES=1` DCSS builds |
| **`python-pillow` (`PIL`)** | **MISSING** | — | Needed for Python 5×5 DCSS contact-sheet art QA scripts |
| **`ccache`** | **MISSING** | — | Strongly recommended: cuts DCSS C++ rebuild times by 5–10× |
| **`ninja`** | **MISSING** | — | Optional: speeds up CrawlBand `scripts/build_wasm.sh` |
| **`wrangler`** (global) | **MISSING** | Usable via `npx wrangler` | Cloudflare Workers deploy for `crawlband.org` |

### 2.3 Actionable Pre-Flight Notes for Option 3

1. **One-line Arch/Omarchy dependency install (for native local dev + desktop tiles + art QA):**
   ```sh
   sudo pacman -S sdl2_image python-tornado python-pillow ccache ninja
   ```
2. **GCC 16.2.1 & Python 3.14 Pragmatic Guardrails:**
   - Host `g++` (`16.2.1`) and `python3` (`3.14.10`) are newer than DCSS `0.35.0`'s original CI matrix.
   - For local native C++ builds, pass `NOWERROR=y` (or use `CXX=clang++`) if GCC 16 introduces new pedantic warnings.
   - For **WebTiles production & CI**, always build and run inside a **pinned Debian/Ubuntu Docker image** (e.g., `debian:bookworm` / Python `3.11`–`3.12` + `tornado`) so production behavior on Vultr is 100% deterministic and insulated from rolling-release Python 3.14 quirks.

---

## 3. License-Safe Cross-Game Sync Rules (Hard Legal Firewall)

Because CrawlBand retains ~70 legacy 1997 non-commercial Angband C files (`COPYING`, `docs/WHAT_IS_CRAWLBAND.md:72-79`) while FrogCrawl is **GPLv2+**, both repositories enforce a strict two-way firewall:

| Asset / Artifact Type | Flow: `CrawlBand` → `FrogCrawl` | Flow: `FrogCrawl` → `CrawlBand` | Rule & Verification |
|---|---|---|---|
| **CC0 1.0 Bespoke 32×32 Sprites** (`lib/xtra/dcss32/custom/*.png`, `scripts/generate_custom_sprites.py`) | **ALLOWED** (drop straight into `rltiles/`) | **ALLOWED** (pack into `atlas_custom.png`) | Must be explicitly dedicated `CC0-1.0` with no non-CC0 reference art; tracked in `LICENSE-CC0.txt`. |
| **DCSS `0.35.0` CC0 `rltiles/` Subset** (excluding `TILES_UNDER_UNKNOWN_LICENSE.md`) | Native to FrogCrawl | **ALLOWED** (via `scripts/ingest_dcss_tiles.py` Check 7) | Zero tiles from `TILES_UNDER_UNKNOWN_LICENSE.md` may ever enter CrawlBand. |
| **CC0 Procedural Audio (`site/js/audio.js`) & Brand CSS/Portal JS (`site/css/crawlband.css`)** | **ALLOWED** | **ALLOWED** | Original authored code (GPLv2+/MIT/CC0-compatible); keep web chrome shared. |
| **Game Design Docs, Balance Specs, Branch Concepts, JSON Catalog Schemas** | **ALLOWED** | **ALLOWED** | Ideas, mechanics, and generated public JSON summaries carry no incompatible code linkage. |
| **DCSS / Kimchi / BCadrenCrawl C++, Lua, YAML, `.des` Vaults (GPLv2+)** | Native to FrogCrawl | **FORBIDDEN** | Never copy GPLv2+ code or `.des`/YAML files into CrawlBand. Mechanics ported to CrawlBand must be **clean-room C**. |
| **Frog/FroxComposband Legacy C Files (`src/*.c`, 1997 Angband notice)** | **FORBIDDEN** | Native to CrawlBand | Never copy legacy Angband C source or verbatim copyrighted text into FrogCrawl. Frog species/branches/uniques in FrogCrawl must be authored clean-room in DCSS C++/YAML/Lua. |

### Single-Source CC0 Custom Sprite Workflow
1. New bespoke 32×32 CC0 sprites (e.g., FrogCrawl runes, portals, Frog bosses, artifact sets) are authored via scripted pixel-grid (`generate_custom_sprites.py`-style) or verified CC0 PNGs and pass the **5×5 DCSS Contact-Sheet QA check**.
2. Each sprite carries a `CC0-1.0` manifest entry (`author`, `date`, `source: original` or `derived from CC0 rltiles/<path>`).
3. Whenever a new Frog monster/artifact sprite benefits CrawlBand too (e.g., an upgraded *Arthur Pendragon*, *Utgard-Loke*, or *Artifact Set* piece), copy the raw 32×32 CC0 PNG into `crawlband/lib/xtra/dcss32/custom/` and run `scripts/ingest_dcss_tiles.py --repack-custom-and-remap && python3 scripts/validate_data.py`.

---

## 4. Shared Tactical Vocabulary & Feature Parity Matrix

CrawlBand (`v1.3.3`) already implemented clean-room versions of several signature KimchiCrawl & BCadrenCrawl mechanics. Maintaining a **living parity ledger** ensures both games share an unmistakable sibling identity while respecting each engine's native math (Angband speed/blows/18-resists vs. DCSS `10 aut` / `AC/EV/SH`):

| Shared Feature | CrawlBand (`v1.3.3` Status & Files) | FrogCrawl Target (`0.35.0` Fork) | Parity vs. Intentional Divergence |
|---|---|---|---|
| **Multi-Piece Artifact Sets** (4 iconic sets: *Golem Mech-Panoply*, *Archmage's Regalia*, *Olympian Aegis*, *Shadowstalker's Kit*) | **LIVE** (`src/crawlband_sets.{h,c}`, `lib/edit/a_info.txt` `398..410`) | **v0.1** (unrandart set registry in `artefact.cc` / `player-equip.cc`, placed in Frog branch vaults) | Keep identical set names, themes, and 2pc/3pc/4pc fantasy; scale numbers cleanly to DCSS `AC/EV/SH/rF/rC/Will`. |
| **Branded Caster Wizardstaves** (CrawlBand: *Warped, Energetic, Flayed, Shielded, Archmage, Chaos-Weaving*; FrogCrawl: *Warped, Scoped, Flayed, Shielded, Energetic, Chaos-Weaving*) | **LIVE** (`lib/edit/e_info.txt` `270..275`) | **v0.1** (BCadren-style branded staves in `item-prop.cc` / `spl-cast.cc`) | Match tactical identities (`Scoped` replaces `Archmage` for DCSS range/targeting play); tune spellpower/smite/shred math to DCSS spell schools. |
| **Bunker Shields** (deployable stone barricade) | **LIVE** (`e_info.txt` `276`, `EFFECT_BUNKER_WALL`) | **v0.1** (`SPARM_BUNKERING` evocable shield ego) | Identical box-in safety guard + temporary cover wall in LOS. |
| **Ricochet Slings** | **LIVE** (`e_info.txt` `278`, 40% ricochet) | **v0.1** (Ranged sweet-spot + sling ricochet ego) | FrogCrawl adds BCadren's 3–5 tile sweet-spot + piercing crossbows; CrawlBand keeps Angband archery math. |
| **Elemental Immunity Shredding** (`Venom Shred`) | **LIVE** (`venom_shred` stacks up to 3) | **v0.1** (Poison/elemental resist-tier shred debuff) | Shared design rule: dedicated elemental/poison builds can pierce 1 tier of immunity instead of hitting brick walls. |
| **Ice & Obsidian Terrain Bridges** | **LIVE** (Cold freezes water; Water/Cold cools lava) | **v0.1** (BCadren/Kimchi elemental terrain interactions) | Same intuitive tactical rule on shallow/deep water & lava tiles. |
| **Trade-Off Curses** | **LIVE** (non-junk risk/reward curses) | **v0.1** (Ashenzari-compatible + trade-off ego curses) | Never regress to sticky-junk Remove Curse taxes in either game. |
| **Telegraphed 1-Turn Wind-Up Beams** | **LIVE** (`RF7_TACTICAL_WINDUP`, `MFLAG2_WINDUP`, VFX lock-on) | **v0.1** (Frog branch bosses / Rift foes with 1-turn corridor telegraph) | Shared visual language (amber/red corridor highlight you can sidestep). |
| **Temporary Slot-Suppression Aura** | **LIVE** (`RF7_SLOT_SUPPRESS`, 6–10t ring/amulet silence) | **v0.1** (Kimchi-inspired non-destructive gear-pressure monsters & bosses) | Shared anti-frustration rule: tense temporary disruption, zero permanent item destruction. |
| **Live Equipment Comparison Diff (`equip_sim_diff`)** | **LIVE** (`src/obj_info.c`) | **v0.1 / v0.2** (`AC/EV/SH`, min-delay, spell-fail `%`, resist pip deltas) | Flagship shared UX signature across both games. |
| **0-Turn Pet/Ally Orders & Recall** | **LIVE** (`p` recall, `pet_no_friendly_fire=TRUE`) | Native `0.35.0` Divine Recall + ally AI polish | Harmonize ally UX without trivializing DCSS tactical positioning. |
| **Data-Driven Sprints** | **LIVE** (`src/sprint.{h,c}`, 8 Sprints) | **v0.1** (`dat/des/sprint/*.des`, 4+ Sprints incl. *Serpent's Spire* & *Camelot Siege*) | Cross-pollinate best Sprint concepts (*Crucible Draft*, *Pocket Band / Serpent's Spire*, *Apex Predator / Evolution*). |
| **Combat Juice & Procedural SFX** | **LIVE** (`src/sdl2-vfx.c`, `site/js/audio.js`, `Alt+J` / `Alt+A`) | **v0.1 WebTiles** (opt-in `audio.js` + lightweight non-blocking hit/vignette HUD toggle) | Same `SFX: ON/OFF` & `Juice: ON/OFF` top-bar toggles across both browser clients. |

---

## 5. Portal, Compendium & Release Sync Contract (`frogcrawl` → `crawlband.org`)

`crawlband.org` stays **zero-build static edge hosting** on Cloudflare Workers Static Assets (`wrangler.jsonc`, `worker.js`), while live FrogCrawl WebTiles runs on Vultr (`frogcrawl.crawlband.org`) via `cloudflared`.

### 5.1 Compendium Data Contract (`site/data/frogcrawl/*.json`)

CrawlBand's live Compendium (`site/catalog.html`, `site/js/catalog.js`) is driven by flat JSON files in `site/data/` (`summary.json`, `weapons.json`, `armor.json`, `items.json`, `artifacts.json`, `egos.json`, `monsters.json`, `dungeons.json`, `builds.json`, `sprints.json`, `commentary.json`).

FrogCrawl MUST export a parallel, schema-compatible directory **`site/data/frogcrawl/`** via a deterministic Python extractor in `frogcrawl/scripts/build_frogcrawl_catalog.py`:

```text
site/data/
├── *.json                    # Existing CrawlBand datasets (unchanged, zero breaking URLs)
└── frogcrawl/
    ├── summary.json          # {"game":"frogcrawl","version":"0.35-fc0.1.0","dcss_base":"0.35.0","generated_utc":"...","counts":{...}}
    ├── branches.json         # Parent branch, depth, floors, [FROG] tag, rune, boss, set rewards, spoiler flag
    ├── builds.json           # Unified species[] + backgrounds[] + personalities[] (mirrors CrawlBand builds.json)
    ├── gods.json             # Altars, conduct summary, invocations, wrath, origin tag (incl. Pakellas & Altar Smashing)
    ├── spells.json           # Spell schools, levels, Frog/Kimchi/BCadren additions & DCSS 0.35 core spells
    ├── artifacts.json        # Unrandarts + Multi-Piece Artifact Sets + Frog branch rewards
    ├── monsters.json         # Frog uniques & branch monsters (spoiler-flagged)
    ├── sprints.json          # FrogCrawl Sprint cards & quick-launch metadata
    └── releases.json         # Latest FrogCrawl version, changelog highlights, GitHub Release binary URLs
```

### 5.2 Automated Portal Sync Workflow (PR-Based, Zero Direct Push)

1. On every tagged FrogCrawl release (`v0.x.y`) — or manually via `workflow_dispatch` — `frogcrawl` CI runs:
   ```sh
   python3 scripts/build_frogcrawl_catalog.py --out /tmp/frogcrawl-catalog
   ```
2. A lightweight sync script (or GitHub Action using a scoped PAT) opens a clean PR against `MattyGPT/crawlband` updating:
   - `site/data/frogcrawl/*.json`
   - Any newly approved CC0 sprites synced to `site/assets/tiles/frogcrawl/`
   - Version/release links on `site/frogcrawl.html` & `site/changes.html` (or `/frogcrawl/changes`)
3. `MattyGPT/crawlband` CI validates JSON schema + CSP cleanliness + asset size caps before merge, then Cloudflare Workers deploys `crawlband.org` automatically.
4. **Live WebTiles Status Feed (No Repo Sync Needed):** `frogcrawl.crawlband.org/api/live-games.json` exposes a tiny read-only JSON list of active public runs, proxied and edge-cached for 10 seconds through `worker.js` at `/api/frogcrawl/live` so `crawlband.org/frogcrawl` preserves `site/_headers`'s strict `connect-src 'self'` CSP intact.

---

## 6. Bugfix, Save-Compatibility & Release Triage Protocol

### 6.1 Four-Bucket Issue & PR Triage

Every bug report, balance change, or feature idea gets tagged into one of four buckets before coding:

1. **`[CrawlBand-Only]`** — Angband engine bugs, 43-dungeon balance, Frox/Frog compatibility, WASM/IDBFS saves.
   - *Action:* Fix & release in `MattyGPT/crawlband` on its own cadence.
2. **`[FrogCrawl-Only]`** — DCSS `0.35.0` C++/Lua/YAML bugs, branch generation, WebTiles server/Tornado issues, upstream `0.35.x` cherry-picks.
   - *Action:* Fix & deploy in `MattyGPT/frogcrawl` (and rolling-update Vultr WebTiles container).
3. **`[Shared-Portal]`** — `crawlband.org` CSS/layout, `catalog.js` Spoiler Shield, `audio.js` SFX cues, Touch/Gamepad ergonomics, analytics (`worker.js`), unified `/ladder`.
   - *Action:* Land in `MattyGPT/crawlband`, verify both `/play` and `/frogcrawl` pages, and mirror any shared WebTiles JS overlay (`audio.js` / touch / gamepad) into `frogcrawl/crawl-ref/source/webserver/game_data/static/`.
4. **`[Dual-Game Parity]`** — Shared tactical systems (Artifact Sets, Branded Staves, Bunker Shields, Wind-Up Beams, Frog Uniques, new CC0 sprites, Sprints).
   - *Action:* Update the **Section 4 Parity Matrix**, open linked issues in both repos (`MattyGPT/crawlband#N` ↔ `MattyGPT/frogcrawl#M`), and verify license rules before sharing any art asset.

### 6.2 Co-Aligned Versioning (`v1.4.0+`) & Save-Compatibility Discipline

Beginning with **`v1.4.0`**, **CrawlBand**, **FrogCrawl**, and the shared **`crawlband.org`** portal follow a **Co-Aligned `Major.Minor` + Independent `Patch`** release scheme:
- **`Major.Minor` (`1.4`, `1.5`, …)** stay synchronized across shared portal and sibling milestones so players immediately see both games on the same generation (`CrawlBand v1.4.x` ↔ `FrogCrawl v1.4.x`).
- **`Patch` (`1.4.1`, `1.4.2`, …)** advances independently per repository for fast hotfixes without forcing empty sibling releases.
- **Upstream Base Attribution** is always displayed clearly as metadata rather than encoded into the product version (`CrawlBand v1.4.0 · Engine 7.3.pipari.5` and `FrogCrawl v1.4.0 · DCSS 0.35.0 Base`).

| Game | Version Scheme | Save-Compatibility Rule |
|---|---|---|
| **CrawlBand** | Release `v1.4.x` (Co-aligned `Major.Minor`) · Engine `7.3.pipari.N` | Maintain strict backward-compatible reading of `v7.3.x` binary saves (`src/save.c`, `src/load.c`, atomic `.tmp` + `fsync` + `.bak` + `rename`). |
| **FrogCrawl** | Release `v1.4.x` (Co-aligned `Major.Minor`) · `CRAWL_UPSTREAM_BASE "0.35.0"` | **Never break active WebTiles saves across minor/patch releases!** Keep `TAG_MAJOR_VERSION` (`34`) frozen and store additive FrogCrawl fields cleanly in `you.props`. Preserve `id: frogcrawl-0.1` / `dir_path: ./saves/frogcrawl-0.1` in `webserver/games.d/frogcrawl.yaml` while updating display `version: "1.4"` so live WebTiles saves survive version alignment untouched. |
| **`crawlband.org` Portal** | `ASSET_VER = '1.4.x'` (`site/sw.js` & query strings) | Bump `ASSET_VER` on every portal release while keeping `PRECACHE_URLS` lean (`site/sw.js`). |

### 6.3 Release Day Sync Checklist

- [ ] **Automated tests green:** CrawlBand (`scripts/validate_data.py` + Clang ASan/UBSan + WASM `< 25 MiB` check) or FrogCrawl (`./crawl -test` + `make FULLDEBUG=1 catch2-tests` + `TERM=dumb make WEBTILES=1 FULLDEBUG=1 test` + WebTiles smoke boot + 5×5 sprite contact-sheet check).
- [ ] **License audit clean:** Zero GPLv2+ code in `crawlband`; zero 1997 Angband C files in `frogcrawl`; all new sprites verified `CC0-1.0`.
- [ ] **Catalog & Docs updated:** Exported JSON matches live game data; `CHANGELOG.md` and `crawlband.org` download links updated.
- [ ] **Parity ledger updated:** Any shared feature change reflected in Section 4 above.
- [ ] **Save safety verified:** Existing saves load cleanly (or versioned WebTiles slot preserved on major bumps).
