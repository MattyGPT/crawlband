# FrogCrawl — UX, Twin-Pillars Portal, Art Pipeline & Vultr WebTiles Specification

> **Document Scope:** Implementation-ready specification for **FrogCrawl** (the DCSS `0.35.0`-first sibling of **CrawlBand**) covering brand & portal integration on `crawlband.org`, multi-branch UX/gameflow, production Vultr WebTiles + `cloudflared` operations, and the 3-tier CC0 art pipeline + v0.1 sprite manifest.  
> **Companion Specs:** [`frogcrawl_content_and_branches.md`](frogcrawl_content_and_branches.md) (mechanics, branches, species, sprints) · [`cross_game_sync_and_repo_guide.md`](cross_game_sync_and_repo_guide.md) (repo governance & sync) · [`frogcrawl_blueprint.md`](frogcrawl_blueprint.md) (master index & PR roadmap).  
> **Grounded In:** `site/css/crawlband.css`, `site/index.html`, `site/play.html`, `site/js/play.js`, `site/catalog.html`, `worker.js`, `wrangler.jsonc`, `deploy/site/`, `scripts/build_catalog.py`, `scripts/generate_custom_sprites.py`, `docs/design/sprite_audit_and_art_proposal.md`.

---

## 1. Twin-Pillars Brand & Portal Architecture (`crawlband.org`)

### 1.1 Brand Pairing: `CrawlBand` ↔ `FrogCrawl`

| Attribute | **CrawlBand** (Existing Flagship) | **FrogCrawl** (New Sibling) |
|---|---|---|
| **Core Formula** | Frog/FroxComposband base + DCSS `0.35` ergonomics & tiles | DCSS `0.35.0` base + FrogComposband worlds/species + Kimchi & BCadren systems |
| **Player Fantasy** | *"Seven Towns on the Surface. Forty-Three Dungeons Below."* — Sprawling sandbox buildcraft | *"Dungeon Crawl Stone Soup 0.35, Expanded with FrogComposband's Worlds, Species & Kimchi/BCadren Systems."* — Tight multi-branch tactical delve |
| **Leading Sigil** | `[ @ ]` in Torch Gold (`#e6b355`) | `[ f ]` / Rune-Frog Sigil in Frog Emerald (`#79bf95`) + Zot Violet (`#9b7be8`) |
| **Primary Accent** | **Torch Gold / Brass** (`#e6b355` / `#f5ce7a`) | **Frog Emerald** (`#4d8b66` / `#79bf95`) + **Arcane Zot Violet** (`#9b7be8` / `#bda4f5`) |
| **Web Delivery** | Client-side Emscripten WASM + Offline PWA (`crawlband.org/play`) | Live Stateful WebTiles on Vultr + `cloudflared` (`frogcrawl.crawlband.org`) + Native SDL2/Tiles Releases |

> **Messaging Guardrail:** Casual DCSS players who have never played FrogComposband may momentarily wonder if "FrogCrawl" is a frog-only novelty game. Always pair the **FrogCrawl** wordmark on heroes, OpenGraph tags, and lobby headers with the explicit subtitle: *"DCSS 0.35 + FrogComposband Worlds + Kimchi & BCadrenCrawl."*

### 1.2 Exact CSS Token & Theme Additions (`site/css/crawlband.css`)

`site/css/crawlband.css` already defines Warm Torchlit Obsidian Slate surfaces (`--bg-abyss: #0b0a0d`, `--bg-stone: #131117`, `--bg-elevated: #1a1720`, `--ink-parchment: #f2eadc`) along with `--pine-wild` (`#4d8b66`), `--pine-bright` (`#79bf95`), and `--rift-violet` (`#9b7be8`). FrogCrawl reuses the exact same layout, typography (`--font-display`, `--font-sans`, `--font-mono`), corner-tick plaques, and strict CSP (`style-src 'self'`, zero inline styles) via a single semantic body theme class:

```css
/* === FrogCrawl Sibling Theme Tokens (add to site/css/crawlband.css) === */
:root {
  --frog-emerald: #4d8b66;
  --frog-bright: #79bf95;
  --frog-glow: rgba(121, 191, 149, 0.16);
  --frog-hairline: rgba(121, 191, 149, 0.32);
  --zot-violet: #9b7be8;
  --zot-bright: #bda4f5;
  --zot-glow: rgba(155, 123, 232, 0.16);
  --shadow-glow-frog: 0 0 24px rgba(121, 191, 149, 0.18);
}

body.theme-frogcrawl {
  --accent-primary: var(--frog-bright);
  --accent-primary-dim: var(--frog-glow);
  --accent-primary-border: var(--frog-hairline);
  --accent-secondary: var(--zot-bright);
  --accent-secondary-dim: var(--zot-glow);
  background:
    radial-gradient(ellipse 92% 540px at 50% -90px, rgba(77, 139, 102, 0.10), transparent 70%),
    radial-gradient(ellipse 60% 420px at 14% 280px, rgba(155, 123, 232, 0.075), transparent 68%),
    radial-gradient(ellipse 60% 420px at 86% 300px, rgba(126, 158, 194, 0.055), transparent 68%),
    var(--bg-abyss);
}

/* Twin-Pillars Topbar Switcher ([ @ CrawlBand ] | [ f FrogCrawl ]) */
.game-switcher {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border-radius: var(--radius-md);
  background: var(--bg-inset);
  border: 1px solid var(--hairline-strong);
}
.game-switch-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: calc(var(--radius-md) - 2px);
  font-family: var(--font-mono);
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink-ash);
  text-decoration: none;
  transition: background 140ms var(--ease), color 140ms var(--ease);
}
.game-switch-pill.is-crawlband.is-active {
  background: var(--gold-soft);
  color: var(--gold-bright);
  box-shadow: inset 0 0 0 1px var(--gold-hairline);
}
.game-switch-pill.is-frogcrawl.is-active {
  background: var(--frog-glow);
  color: var(--frog-bright);
  box-shadow: inset 0 0 0 1px var(--frog-hairline);
}
.btn-emerald {
  background: linear-gradient(180deg, #5ca67a 0%, #3d7353 100%);
  color: #09110c;
  border: 1px solid var(--frog-bright);
  box-shadow: var(--shadow-glow-frog);
}
.badge-frog {
  background: var(--frog-glow);
  color: var(--frog-bright);
  border: 1px solid var(--frog-hairline);
}
```

### 1.3 Portal URL Topology, Headers, Service Worker & Telemetry

Keep `crawlband.org` 100% static edge + Offline PWA on Cloudflare Workers Static Assets (`wrangler.jsonc`), and host FrogCrawl's live WebTiles server on a clean sibling subdomain (`frogcrawl.crawlband.org`) backed by Vultr + `cloudflared`:

| Route / Host | Hosted By | Role & Caching Rules |
|---|---|---|
| `https://crawlband.org/` | Cloudflare Workers Assets | CrawlBand flagship landing (zero broken links) + prominent **Twin-Pillars Switcher** in `.topbar` and a compact *"Explore the Mirror Sibling: FrogCrawl"* callout band above the lineage section. |
| `https://crawlband.org/play` | Cloudflare Workers Assets | CrawlBand offline-capable WASM PWA (`site/sw.js` precaches `/wasm/crawlband.*` ONLY — never bloated by FrogCrawl). |
| `https://crawlband.org/frogcrawl` | Cloudflare Workers Assets (`site/frogcrawl/index.html`) | Dedicated FrogCrawl landing page (`body.theme-frogcrawl`): interactive **6-Tier Multi-Branch Cartography Explorer**, live *"Now Descending"* WebTiles ticker, 0.35 + Frog + Kimchi/BCadren plates, Sprints grid, native downloads, and 1-click **Play Live (Guest or Sign In)** CTA. |
| `https://crawlband.org/catalog` & `/frogcrawl/catalog` | Cloudflare Workers Assets | Shared `catalog.html` + `site/js/catalog.js` with top **Game Switcher** (`?game=frogcrawl` or `/frogcrawl/catalog` alias) + persistent Spoiler Shield + `F10` Tiles↔ASCII toggle. |
| `https://crawlband.org/frogcrawl/guide` & `/frogcrawl/changes` | Cloudflare Workers Assets | First-30-Minutes Field Manual (with *"Coming from CrawlBand?"* & *"Coming from DCSS 0.35?"* boxes) and structured release changelog. |
| `https://crawlband.org/ladder` & `/morgues` | Cloudflare Workers + D1 + R2 | Unified community Hall of Fame & Morgue Viewer with clean game tabs (`FrogCrawl Live` vs. `CrawlBand Runs & Sprints`). |
| **`https://frogcrawl.crawlband.org/`** | Vultr Docker + `cloudflared` | Dedicated stateful WebTiles host (`wss://frogcrawl.crawlband.org/socket`). Isolates WebSocket upgrades, Tornado session cookies, and WebTiles CSP completely from `crawlband.org`'s strict static `site/_headers` and `site/sw.js`. *(Optional future vanity alias: `frogcrawl.org` → `301` to `crawlband.org/frogcrawl` and `play.frogcrawl.org` → `frogcrawl.crawlband.org`.)* |

**Minimal Updates to Existing `crawlband.org` Edge Plumbing:**
- **`worker.js`:**
  1. Add `'frogcrawl.crawlband.org'` to `isAllowedOrigin()`.
  2. Add `'webtiles_launch'`, `'spectate_click'`, `'morgue_view'`, `'ladder_tab'` to `ALLOWED_EVENTS`.
  3. Add a 10-second edge-cached proxy endpoint **`GET /api/frogcrawl/live`** (fetching `https://frogcrawl.crawlband.org/api/live-games.json` via Cloudflare Cache API with `max-age=10, stale-while-revalidate=30`) so `crawlband.org/frogcrawl` loads live games over same-origin `/api/frogcrawl/live` while keeping `site/_headers` strictly at `connect-src 'self' data:`.
  4. Existing `blob2` (`path`) automatically distinguishes `/frogcrawl/*` vs. `/` in Workers Analytics Engine (`crawlband_events`) with zero cookie/privacy changes.
- **`site/sw.js`:** Add `if (url.pathname.startsWith('/frogcrawl/api/') || url.pathname.startsWith('/api/')) return;` and keep `PRECACHE_URLS` strictly scoped to CrawlBand's WASM PWA so mobile installs stay ~15 MiB.
- **`site/_redirects`:** Add `/frogcrawl/play https://frogcrawl.crawlband.org/ 302` for memorable share links.

### 1.4 Shared Spoiler-Shielded Compendium & FrogCrawl Python Extractor Spec

Instead of maintaining a second frontend codebase, extend `site/js/catalog.js` to accept a `dataRoot` (`data/` for CrawlBand vs. `data/frogcrawl/` for FrogCrawl) and a tab configuration manifest (`summary.json`).

**FrogCrawl Extractor Script (`scripts/build_frogcrawl_catalog.py`, run in the `frogcrawl` repo CI and synced via PR to `crawlband/site/data/frogcrawl/`):**
- **Inputs (parsed directly from live FrogCrawl `0.35.0` sources so the wiki never drifts):**
  - `crawl-ref/source/branch-data.h` + `dat/des/branches/*.des` → **`branches.json`** (id, name, parent branch, entrance depth range, floor count, origin `[DCSS|FROG]`, recommended XL range, rune name, reward tags, guardian boss, spoiler tier).
  - `crawl-ref/source/dat/species/*.yaml` + `dat/jobs/*.yaml` + `personality-data.h` → **`builds.json`** (species stats, HP/MP mods, aptitudes, slots, XL milestones, backgrounds, 10 Frog Personalities).
  - `crawl-ref/source/god-data.h` / `dat/descript/gods.txt` → **`gods.json`** (piety powers, conducts, wrath, Pakellas + Altar Smashing summary).
  - `crawl-ref/source/spl-data.h` + `dat/descript/spells.txt` → **`spells.json`** (level, schools, range, noise, tags).
  - `crawl-ref/source/art-data.txt` + `artifact-sets.h` + `item-prop.cc` → **`artifacts.json`** (fixed unrandarts + Multi-Piece Artifact Sets + Branded Caster Staves + Bunker Shields).
  - `crawl-ref/source/mon-data.h` + `dat/descript/monsters.txt` → **`monsters.json`** (HD, HP, AC/EV, speed, spells, uniques, Frog guardians; auto-masked by Spoiler Shield for `HD >= 18` or uniques/bosses).
  - `crawl-ref/source/dat/des/sprint/*.des` → **`sprints.json`** (slug, title, category, est duration, difficulty, tagline, direct WebTiles launch URL).
  - **`summary.json`** (game version, `0.35.0` base tag, entity counts, tab definitions, atlas paths pointing to FrogCrawl's CC0 tile sheets).
- **Spoiler Shield Parity:** Reuses the exact `localStorage` toggle from `site/catalog.html`, masking deep branches (`Depths+` / Extended / Post-Zot), bosses (`Arthur`, `Shelob`, `Diamond Dragon`, `Oberon`, `Serpent of Chaos`), unrandarts, and Artifact Set spoilers until revealed.

### 1.5 Unified `/ladder` & `/morgues` Architecture (Cloudflare D1 + R2)

CrawlBand currently writes local character dumps to `/persist/user/` with no online archive, while FrogCrawl WebTiles natively writes verified `morgue-*.txt` files and `milestones` logs on Vultr. Bridging both under `crawlband.org/ladder` and `crawlband.org/morgues` creates a shared community hub at near-$0/month:

- **Storage Bindings (add to `wrangler.jsonc`):**
  - `MORGUES_BUCKET` (Cloudflare R2): stores raw immutable text morgues (`frogcrawl/<user>/<morgue-id>.txt`, `crawlband/<id>.txt`).
  - `LADDER_DB` (Cloudflare D1): indexed relational table `runs(id, game, version, world_preset, mode, player, species, background, personality, god, xl, runes, score, turns, duration_sec, outcome, victory_tier, killer, branch, morgue_key, verified, created_at)`.
- **Ingestion Paths:**
  1. **FrogCrawl (Verified Automatic):** A lightweight sidecar on Vultr watches WebTiles's `logfile` / `milestones` and pushes finished runs + morgue files to `POST https://crawlband.org/api/morgue/ingest` signed with an HMAC-SHA256 bearer secret (`verified = 1`).
  2. **CrawlBand (Opt-In Client Submit):** Add a **"Share Run to Hall of Fame"** button in `site/play.html`'s Exit & Saves modal (`site/js/play.js` reads `/persist/user/*.txt` dumps) submitting parsed summary + dump to `POST /api/morgue/submit-crawlband` (rate-limited, `verified = 0` self-submitted badge, cleanly separated tab).
- **Ladder Tabs:**
  - `FrogCrawl — Standard (3-Rune)` · `FrogCrawl — Extended (15+)` · `FrogCrawl — Chaos Sovereign (Post-Zot)` · `FrogCrawl — Sprints` (filterable by `World Preset`: *Curated Rotation* / *Frog-Forward* / *Grand Atlas*, and *Version*).
  - `CrawlBand — Standard Campaigns` · `CrawlBand — 8 Sprints` (sorted by turns / score / Ziggurat depth).

---

## 2. Multi-Branch UX & Gameflow Specifications

### 2.1 Upgraded Dungeon Overview (`^O`) → Interactive "Branch Atlas"

When FrogCrawl places multi-floor FrogComposband branches across **Dungeon, Lair, Orc, Vaults, Depths, Zot, and Extended**, vanilla DCSS's flat text `^O` list becomes unreadable. Replace it in `dgn-overview.cc` (for console/ASCII) and mirror it as a rich clickable HTML panel in WebTiles:

```text
╔════════════════════════════ FROG-CRAWL BRANCH ATLAS (Curated Rotation) ════════════════════════════╗
║  You are at: Lair:3 (XL 13)   Runes: 0/3 for Zot   Active Preset: Curated Rotation                 ║
╠════════════════════════════════════════════════════════════════════════════════════════════════════╣
║  Dungeon (D:1–12)                                        [DCSS]  Visited D:12/12   ✓ Spine         ║
║   ├─ Temple (D:5)                                        [DCSS]  Cleared ✓         ★ Altars        ║
║   ├─ Camelot (D:10 → 3F)                  [FROG]  Rec XL 11–15  [ON-PACE]  ⚑ Boss  ✦ Set  ⚒ Anvil  ║
║   ├─ Orcish Mines (D:9 → 2F)              [DCSS]  Visited 2/2   [SAFE]     ★ Shops                 ║
║   ├─ Lair of Beasts (D:8 → 4F)            [DCSS]  Visited 3/4   [SAFE]     Hub                     ║
║   │   ├─ Witch Wood (Lair:3 → 4F)         [FROG]  Rec XL 13–17  [ON-PACE]  ⬦ Bramble Rune  ⚑ Boss  ║
║   │   └─ Snake Pit (Lair:4 → 4F)          [DCSS]  Unvisited     [ON-PACE]  ⬦ Serpentine Rune       ║
║   ├─ Vaults (D:12 → 4F)                   [DCSS]  Unvisited     [WARN 18+] ⬦ Silver Rune           ║
║   └─ Depths (D:12 → 4F)                   [DCSS]  Unvisited     [LETHAL]   Hub                     ║
║       ├─ Crystal Castle (Depths:2 → 3F)   [FROG]  Rec XL 21–25  [LETHAL]   ⬦ Crystal Rune  ✦ Set   ║
║       └─ Realm of Zot (Depths:4 → 5F)     [DCSS]  Locked (0/3⬦) [LETHAL]   ◉ Orb of Zot            ║
╚════════════════════════════════════════════════════════════════════════════════════════════════════╝
  Legend: ⬦ Rune   ⚒ Reforge Anvil   ✦ Artifact Set Wing   ⚑ Unique Boss   ★ Shops/Altars
  [Enter/Click] Travel to branch   [/] Filter   [Tab] Show Shops & Altars   [Esc] Close
```

**Data Schema & Color Rules (both Terminal & WebTiles):**
- **Origin Tag:** `[FROG]` in emerald (`#79bf95`), `[DCSS]` in muted slate (`#938b81`).
- **Dynamic XL Threat Pill** computed against `you.experience_level`:
  - `SAFE` (green): `you.xl >= branch.rec_xl_max`
  - `ON-PACE` (amber): `branch.rec_xl_min - 1 <= you.xl < branch.rec_xl_max`
  - `WARN` (orange): `branch.rec_xl_min - 4 <= you.xl < branch.rec_xl_min - 1`
  - `LETHAL` (crimson): `you.xl < branch.rec_xl_min - 4`
- **WebTiles Interactivity:** Clicking any discovered branch row dispatches an interlevel travel (`G` + branch id) command; hovering displays a full card with resistance hints (`rPois`, `rElec`, `Will+++`, `SInv`) and known boss status.

### 2.2 Anti-YASD Stair Plaques & Entry Confirmation

To prevent accidental XL 10 deaths from stepping into a lethal Frog branch blind:
1. **Stair Tooltip / `xv` Plaque:** Examining any Frog branch entrance prints a structured 2-line plaque:
   - *Line 1:* `Entrance to Crystal Castle [FROG · 3 Floors · Rec. XL 21–25]`
   - *Line 2:* `Hazards: Reflective glass halls, high crystal/elemental burst · Rewards: Crystal Rune, Artifact Set piece`
2. **Dynamic Under-Level Confirmation:** Descending into an unvisited Frog branch when `you.experience_level < branch.rec_xl_min - 2` triggers an explicit DCSS-style confirmation prompt (`"Crystal Castle is recommended for XL 21+ (you are XL 14). Enter anyway? (y/N)"`), configurable via `frog_branch_warn_xl = true` in `init.txt`.

### 2.3 Grouped & Fuzzy Interlevel Travel (`G`)

With 15–25+ branches in *Grand Atlas* mode, vanilla single-character branch shortcuts can become cramped. Upgrade the `G` travel screen:
- **Grouped Columns:** `Core Spine` (`D, T, O, L, V, U, Z`) · `Mid & Lair Branches` (`Camelot, Witch Wood, Swamp, Snake, Shoals, Spider, Elf, Slime`) · `Deep & Extended` (`Crystal Castle, Dragon's Lair, R'lyeh, Crypt, Tomb, Pan, Hells, Throne of Chaos`).
- **Preserved Vanilla Keys + Fuzzy Filter:** Keep 100% of vanilla DCSS 1-key branch letters (`D`, `L`, `O`, `V`, `U`, `Z`, `S`, `P`, etc.) intact so veteran muscle memory never breaks; assign clean mnemonic letters for Frog branches AND support pressing **`/`** inside `G` to type-filter any branch name (`cam` → `Camelot`, `cry` → `Crystal Castle`).

### 2.4 Live Gear Comparison Diff (`equip_sim_diff` for DCSS)

Bring CrawlBand's most praised UX innovation (`obj_info.c:equip_sim_diff`) into FrogCrawl's item inspection screen and WebTiles hover tooltip:
- **Simulated Metrics Shown Before Equipping/Wielding:**
  - **Defense Triad Delta:** `AC +6 | EV -2 | SH +9` (with Shield penalty warning if skill is below threshold).
  - **Offense Delta (Weapons & `EQ_OFFHAND` Dual-Wield):** `Avg Dam 18.4 → 24.1 (+31%) | Delay 1.0 → 0.7 (Min-Delay at Skill 14)` and offhand dual-wield penalty note when equipping a second weapon.
  - **Spellcasting Delta:** Computes exact failure `%` delta across currently memorized spells (`Fireball: 4% → 19% [!]`) so casters never equip heavy armor by accident.
  - **Resistance Pip Delta:** `rF: + → ++  |  rPois: + → . [LOSES COVERAGE!]` in bold crimson whenever swapping drops a covered resist, `SInv`, or drops `Will` by a pip.
  - **Artifact Set Progress:** `Golem Mech-Panoply (2/3 pieces — equip to activate 3pc bonus!)`.

### 2.5 Birth Flow, World Presets & Visual `init.txt` RC Editor

**Streamlined 4-Step Birth Screen (`Species → Background → Personality → World & Options`):**
1. **Species** (grouped clearly: *Core DCSS*, *FrogCrawl New*, *Evolving Monster Species* with aptitude preview).
2. **Background** (including *Noble* Bazaar start and *Mirror-Master*, with CrawlBand-style synergy hints).
3. **Personality (3rd Axis)** — defaults cleanly to `Ordinary` (1 keypress `Enter` to accept!) or choose from the 10 balanced Frog Personalities with exact stat/HP/MP/special delta table.
4. **World & Options Strip** (remembered per player, 1 keypress `Enter` to start with defaults):
   - **World Preset:** `Curated Rotation` *(Default — balanced randomized Frog subset per tier)* · `Frog-Forward` *(Frog branches replace optional DCSS side branches)* · `Grand Atlas` *(All Frog branches spawned — tagged `[Grand Atlas]` on ladder)*.
   - **Birth Toggles:**
     - `Attacks of Opportunity (AoO)`: `0.35 Modern` / `Classic (Off)`
     - `Zot Clock`: `Standard` / `Relaxed (2×)` / `Off`
     - `Frog Flavor / Parody`: `Curated Fantasy` / `Classic Frog Humor`
     - `Pacing`: `Standard` / `Coffee-Break (2× XP)`

**Visual `init.txt` RC Editor Modal (in WebTiles Lobby):**
- **Tab 1 — Visual Controls (zero syntax needed):**
  - `autofight_stop` HP% slider (default `35%`)
  - `explore_auto_rest` toggle + HP/MP rest threshold
  - `show_resist_percent` / `equip_sim_diff` toggle
  - `no_screen_flash` accessibility toggle
  - **Smart Auto-Skill Breakpoint Hints** (highlights Weapon Min-Delay, `<5%` Spell Failure, and Shield penalty breakpoints inside the `m` Skills menu)
  - **Autopickup Profile:** `Smart Modern (0.35+)` / `Minimalist` / `Evoker-Heavy`
- **Tab 2 — Raw `init.txt` Editor + 1-Click Starter Profiles:**
  - *Modern Anti-Tedium (Default)* · *Coming from CrawlBand* · *Competitive Streak* · *Pure Caster / Summoner*
  - Generates clean commented blocks in the user's `init.txt`, preserving any custom Lua hooks below a `# --- Custom User RC ---` divider.

---

## 3. Vultr WebTiles + `cloudflared` Production Architecture (`frogcrawl.crawlband.org`)

### 3.1 Security-Hardened Docker Compose Stack (`deploy/frogcrawl/compose.yml`)

Mirrors `deploy/site/compose.yml`'s zero-public-port loopback + `cloudflared` architecture while accounting for WebTiles's stateful subprocess requirements (`crawl` spawns child processes and writes saves, morgues, RCs, and `passwd.db3`):

```yaml
services:
  frogcrawl-webtiles:
    build:
      context: ../..
      dockerfile: deploy/frogcrawl/Dockerfile
    image: frogcrawl-webtiles:latest
    container_name: frogcrawl-webtiles
    restart: unless-stopped
    user: "10002:10002"
    read_only: true
    tmpfs:
      - /tmp:size=128m,nosuid,nodev
      - /run:size=16m,nosuid,nodev
    volumes:
      - frogcrawl_data:/var/lib/frogcrawl   # saves/, morgues/, rcs/, ttyrecs/, db/passwd.db3
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    mem_limit: 3072m                        # hard cap on 4 GB Vultr VPS (leaves 1 GB for OS + sidecars)
    memswap_limit: 3072m
    cpus: "1.75"
    pids_limit: 160                         # prevents fork-bomb / runaway crawl subprocesses
    ulimits:
      nproc: 160
      nofile:
        soft: 4096
        hard: 8192
    environment:
      - FROGCRAWL_STATE_DIR=/var/lib/frogcrawl
      - FROGCRAWL_MAX_CONNECTIONS=64
      - FROGCRAWL_MAX_GUESTS=16
      - FROGCRAWL_MAX_GAMES_PER_IP=2
    networks:
      - frogcrawl_internal
    healthcheck:
      test: ["CMD", "python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]
      interval: 30s
      timeout: 5s
      retries: 3

  frogcrawl-nginx:
    image: nginxinc/nginx-unprivileged:1.27-alpine
    container_name: frogcrawl-nginx
    restart: unless-stopped
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:size=16m,noexec,nosuid
      - /var/cache/nginx:size=64m,noexec,nosuid
      - /var/run:size=4m,noexec,nosuid
    volumes:
      - ./nginx-webtiles.conf:/etc/nginx/conf.d/default.conf:ro
      - frogcrawl_data:/var/lib/frogcrawl:ro   # read-only mount to serve /morgues/* directly via Nginx
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "127.0.0.1:8090:8080"                  # loopback only; never exposed publicly
    depends_on:
      frogcrawl-webtiles:
        condition: service_healthy
    networks:
      - frogcrawl_internal

  frogcrawl-backup:
    image: alpine:3.21
    container_name: frogcrawl-backup
    restart: unless-stopped
    volumes:
      - frogcrawl_data:/var/lib/frogcrawl:ro
      - ./scripts/backup_r2.sh:/usr/local/bin/backup_r2.sh:ro
    env_file:
      - .env.backup                            # R2_ENDPOINT, R2_BUCKET, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY (untracked, chmod 600)
    command: ["sh", "-c", "echo '15 4 * * * /usr/local/bin/backup_r2.sh' | crontab - && crond -f"]
    networks:
      - frogcrawl_internal

  cloudflared:
    image: cloudflare/cloudflared:2025.2.1
    container_name: frogcrawl-tunnel
    restart: unless-stopped
    command: tunnel --no-autoupdate run
    environment:
      TUNNEL_TOKEN: "${CLOUDFLARED_TUNNEL_TOKEN:?Set CLOUDFLARED_TUNNEL_TOKEN in .env}"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    depends_on:
      - frogcrawl-nginx
    networks:
      - frogcrawl_internal

volumes:
  frogcrawl_data:

networks:
  frogcrawl_internal:
    driver: bridge
```

### 3.2 Nginx WebSocket & Security Config (`deploy/frogcrawl/nginx-webtiles.conf`)

Key rules differing from static `deploy/site/nginx.conf`:
- **WebSocket Proxy (`/socket`):**
  ```nginx
  map $http_upgrade $connection_upgrade {
      default upgrade;
      ''      close;
  }

  limit_conn_zone $http_cf_connecting_ip zone=ws_per_ip:10m;
  limit_req_zone  $http_cf_connecting_ip zone=guest_mint:10m rate=4r/m;

  server {
      listen 8080;
      server_tokens off;

      add_header X-Content-Type-Options "nosniff" always;
      add_header X-Frame-Options "DENY" always;
      add_header Referrer-Policy "strict-origin-when-cross-origin" always;
      add_header Content-Security-Policy "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self' wss://frogcrawl.crawlband.org; frame-ancestors 'none'; base-uri 'self'; form-action 'self'" always;

      # WebTiles WebSocket endpoint
      location = /socket {
          limit_conn ws_per_ip 4;
          proxy_pass http://frogcrawl-webtiles:8080;
          proxy_http_version 1.1;
          proxy_set_header Upgrade $http_upgrade;
          proxy_set_header Connection $connection_upgrade;
          proxy_set_header Host $host;
          proxy_set_header X-Real-IP $http_cf_connecting_ip;
          proxy_set_header X-Forwarded-For $http_cf_connecting_ip;
          proxy_set_header X-Forwarded-Proto https;
          proxy_read_timeout 3600s;
          proxy_send_timeout 3600s;
          proxy_buffering off;
      }

      # Rate-limited guest provisioning endpoint
      location = /api/guest-session {
          limit_req zone=guest_mint burst=4 nodelay;
          proxy_pass http://frogcrawl-webtiles:8080;
          proxy_set_header X-Real-IP $http_cf_connecting_ip;
      }

      # 10s edge-cached "Now Descending" public spectating feed (proxied via crawlband.org/api/frogcrawl/live in worker.js so site/_headers keeps connect-src 'self')
      location = /api/live-games.json {
          proxy_pass http://frogcrawl-webtiles:8080;
          add_header Cache-Control "public, max-age=10, stale-while-revalidate=30" always;
      }

      # Direct static morgue serving (immutable after game end)
      location ^~ /morgues/ {
          alias /var/lib/frogcrawl/morgues/;
          default_type text/plain;
          charset utf-8;
          add_header Cache-Control "public, max-age=3600" always;
      }

      # Static WebTiles tile atlases & JS/CSS
      location ^~ /static/ {
          proxy_pass http://frogcrawl-webtiles:8080;
          add_header Cache-Control "public, max-age=86400, stale-while-revalidate=604800" always;
      }

      location / {
          proxy_pass http://frogcrawl-webtiles:8080;
          proxy_set_header Host $host;
          proxy_set_header X-Real-IP $http_cf_connecting_ip;
          proxy_set_header X-Forwarded-Proto https;
      }
  }
  ```

### 3.3 Zero-Friction Guest Play → Claim Account & Abuse Guardrails

Stock WebTiles gates play behind manual registration. FrogCrawl removes the wall without sacrificing Vultr stability:

1. **1-Click Guest Flow:**
   - User clicks **"Play Now as Guest"** on `crawlband.org/frogcrawl` (or `frogcrawl.crawlband.org`).
   - `POST /api/guest-session` checks active guest count (`< 16`) and per-IP quota (`<= 2` active games), generates an unpredictable guest ID `guest_<6hex>` + 256-bit random password stored in `passwd.db3` with `flags = GUEST`, sets a `SameSite=Lax; Secure; HttpOnly` resume cookie (`fc_guest`), and auto-authenticates the WebSocket session directly into the Birth Screen.
   - **Tab Refresh Safety:** Returning within 24 hours automatically re-attaches the guest's active save slot.
2. **Seamless Account Claim:**
   - A subtle emerald banner in the lobby & death screen offers **"Claim Account & Keep Saves / Morgues"**: user enters desired `username` + `password`; Tornado atomically renames the `passwd.db3` row, clears the `GUEST` flag, and moves `/saves/guest_*`, `/rcs/guest_*`, and `/morgues/guest_*` to the new username.
3. **Hard Resource & DoS Guardrails (4 GB Vultr VPS):**
   - `max_connections = 64` (Tornado WebSocket cap), `max_guest_concurrent = 16`, `max_games_per_ip = 2` (keyed off `CF-Connecting-IP`).
   - `RLIMIT_AS = 1024 MB` applied to each spawned `crawl` game subprocess in `process_handler.py` (64-bit C++17 + LuaJIT + SQLite virtual mappings reserve >300–512 MB even at 60–120 MB RSS; real RAM isolation is enforced by Docker `mem_limit: 3072m` + `pids_limit: 160`).
   - `max_idle_time = 900` (15 min idle auto-save & subprocess reap; player resumes seamlessly on reconnect).
   - Nightly reaper removes unclaimed `GUEST` accounts and their saves after 24 hours of inactivity.

### 3.4 Versioned Game Slots (`TAG_MAJOR_VERSION` Save Safety) & R2 Backups

DCSS savefiles break whenever `TAG_MAJOR_VERSION` bumps (e.g., adding new branch/species enums; keep `TAG_MAJOR_VERSION 34` frozen across v0.1). Protect active players from wipeouts by declaring **three explicit game slots** in **`webserver/games.d/frogcrawl.yaml`** (mirroring DCSS `0.35.0`'s `webserver/games.d/base.yaml` convention):

| Lobby Slot ID | Display Name | Binary & Save Path | Policy |
|---|---|---|---|
| `frogcrawl-0.1` | **FrogCrawl v0.1 (Stable)** | `/opt/frogcrawl/v0.1/crawl` → `/var/lib/frogcrawl/saves/v0.1/` | Frozen `TAG_MAJOR_VERSION`; only save-compatible bugfixes (`TAG_MINOR_VERSION`) deployed here. |
| `frogcrawl-sprint-0.1` | **FrogCrawl Sprints (v0.1)** | `/opt/frogcrawl/v0.1/crawl -sprint` → `/var/lib/frogcrawl/saves/sprint-0.1/` | Dedicated 15–25 min Sprint roster (*The Pits, Line Sprint, Serpent's Spire, Camelot Siege*). |
| `frogcrawl-dev` | **FrogCrawl Dev (Trunk)** | `/opt/frogcrawl/dev/crawl` → `/var/lib/frogcrawl/saves/dev/` | Preview upcoming v0.2 branches/species; lobby card explicitly notes *"saves may reset on major updates."* |

**Daily R2 Backup Job (`backup_r2.sh`):**
- Uses `sqlite3 /var/lib/frogcrawl/db/passwd.db3 ".backup '/tmp/passwd.db3'"` (hot-safe consistent snapshot — never raw `cp` on live SQLite!).
- Archives `/tmp/passwd.db3`, `saves/`, `rcs/`, and `morgues/` (excluding bulky `ttyrecs/` or archiving separately) with `tar --zstd`, uploads to `r2://frogcrawl-backups/daily/YYYY-MM-DD.tar.zst`, prunes snapshots older than 14 days, and logs exit status to a Cloudflare health check.

### 3.5 Live Spectating Ticker, Top Workstation Chrome, Touch & Steam Deck Ergonomics

1. **10-Second Edge-Cached *"Now Descending"* Feed:**
   - WebTiles exposes `/api/live-games.json` returning sanitized public runs: `[{ "user": "mgarland", "game": "v0.1", "char": "BhMi", "personality": "Shrewd", "xl": 14, "place": "Witch Wood:3", "god": "Pakellas", "spectators": 2, "watch_url": "https://frogcrawl.crawlband.org/#watch-mgarland" }]`.
   - `crawlband.org/frogcrawl` fetches same-origin **`/api/frogcrawl/live`** (10s edge-cached proxy in `worker.js` → `https://frogcrawl.crawlband.org/api/live-games.json`), keeping `site/_headers` strictly at `connect-src 'self' data:` while letting visitors click **Watch Live** (zero account required!) without hammering Vultr.
2. **Obsidian & Emerald WebTiles Workstation Chrome (Porting `site/play.html` + `site/js/play.js`):**
   - Wrap the WebTiles canvas in a collapsible **40px Top HUD Bar** matching `site/play.html`: `[ ← crawlband.org ] [ FrogCrawl v0.1 ] | [ SFX: OFF ] [ Juice: ON ] [ Controls ] [ Fullscreen ] [ Lobby ]`.
   - **Procedural CC0 Web Audio (`audio.js`):** Port CrawlBand's zero-asset procedural Web Audio synthesizer to hook WebTiles's structured JSON `msgs`/`player` events (hit/crit, level-up, rune pickup, altar, low-HP pulse — default OFF, opt-in 1-click).
   - **"Coming from CrawlBand?" Dual-Column Controls Modal:** Shows side-by-side keys (`Explore: ^O → o`, `Rest: R& → 5`, `Travel: | → G`, `Evoke: h → V`, `Sheet: C → %`, `Skills: (auto) → m`, `Auto-Fight: — → Tab`, `Stash: ^F → ^F`).
   - **Mobile & Tablet Touch HUD:** Reuse `site/js/play.js`'s exact 8-way Touch Compass + pinch-to-zoom + 3 thumb presets adapted to DCSS keys:
     - *Primary Row:* `Explore (o)` · `Auto-Fight (Tab)` · `Rest (5)`
     - *Quick Presets:* **Melee** (`Inv i` / `Swap '` / `Evoke V`), **Caster** (`Cast z` / `Abil a` / `Evoke V`), **Ranged** (`Fire f` / `Quiver Q` / `Evoke V`)
     - *Drawer:* `Travel G`, `Atlas ^O`, `Stash ^F`, `Skills m`, `Sheet %`, `Stairs >/<`, `Esc`, `Enter`.
   - **Steam Deck & Gamepad Poller:** Mirror `site/js/play.js`'s `navigator.getGamepads()` chord map 1:1 (`X = o Explore`, `LB+X = 5 Rest`, `A = Tab / Confirm`, `B = Esc`, `Y = V Evoke / z Cast`, `RB+A = i Inv`, `RB+X = G Travel`, `RB+Y = ^F Stash`, `Right Stick = xv Look/Target`, `Start = % Sheet`), plus publish native Linux/Arch/macOS/Windows `TILES=1` SDL2 builds on GitHub Releases for zero-latency offline Steam Deck / Omarchy play.

---

## 4. 3-Tier Seamless CC0 Art Pipeline & v0.1 Sprite Manifest

### 4.1 DCSS `0.35.0` Visual House Rules (Strict Unity Standard)

Codified directly from `scripts/generate_custom_sprites.py` and `docs/design/sprite_audit_and_art_proposal.md` so every FrogCrawl tile blends invisibly alongside native DCSS `0.35.0` `rltiles/`:

1. **Canvas & Alpha Discipline:** Exact `32×32` 8-bit RGBA PNG (`color-type=6`). **Hard binary alpha (`0` or `255`)** on all silhouettes — zero fuzzy anti-aliased outer fringes. The *only* permitted translucent pixels are DCSS's grounded floor contact shadow (`rgba(6, 8, 14, 205)`) at `y=27–30`.
2. **Framing & Grounding:** Safe silhouette inside `26×28` px. Standing actors ground their feet at `y=28–30`; floating actors (*Beholder, Fairy, Sentient Ring*) hover at `y=4–24` above a detached oval shadow at `y=27–29`; items and runes center at `y=15–16`.
3. **Outline & Lighting:** Crisp **1px dark silhouette outline** (`#0a080e` or hue-shifted deep umber/indigo — never muddy gray) around all exposed edges, consistent **45° top-left directional light**, 3–4 stepped value stops per material ramp, and 1–2px crisp specular glints on steel, glass, gold, and eyes.
4. **Palette Restraint:** Match DCSS's weathered, earthy dark-fantasy saturation — **no** neon anime gradients, **no** chibi head proportions, **no** flat vector fills.
5. **100% CC0 1.0 Provenance:** Every FrogCrawl custom sprite is released under **CC0 1.0 Public Domain** (enabling bidirectional sharing with CrawlBand!), and every reused DCSS tile is checked against `crawl/tiles/TILES_UNDER_UNKNOWN_LICENSE.md` (`0` excluded tiles).

### 4.2 The 3-Tier Asset Creation Workflow

| Tier | Method | Target Share | When to Use |
|---|---|---|---|
| **Tier 1 — Reuse, Kitbash & Palette-Remap** | Directly reference DCSS `0.35.0`'s **8,239 audited CC0 PNGs** (`rltiles/`) + CrawlBand's **29 existing custom CC0 PNGs** (`lib/xtra/dcss32/custom/`), or apply deterministic Python ramp-remapping / 2-layer compositing (e.g., adding a crown/aura/tint to an existing base). | **~75–80%** of v0.1 | Default first choice for every wall, floor, monster, weapon, staff, set piece, and icon. Guarantees zero stylistic drift! |
| **Tier 2 — Scripted 32×32 Pixel-Grid Art** | Pure-Python deterministic pixel-grid definitions using `render_grid()` + `auto_outline=True` (exact pattern from CrawlBand's `scripts/generate_custom_sprites.py`). | **~15–20%** of v0.1 | Iconic FrogCrawl-exclusive silhouettes with no faithful DCSS match (e.g., *Bramble Rune*, *Crystal Rune*, *Arthur Pendragon*, *Shelob*, *Reforge Anvil*, *Bunker Shield*, *Dragon XL evolution forms*). Reproducible in git with zero opaque binary drift. |
| **Tier 3 — AI Concept + Mandatory Pixel Cleanup** | Use image generation **strictly for silhouette/pose inspiration**; never ship raw downscaled PNGs. Must be manually/script-redrawn onto a 32×32 hard-alpha grid, quantized to 4-stop ramps, outlined cleanly, and validated by the QA script. | **≤ 5%** (optional) | Complex unique bosses only if Tier 2 needs pose ideation first. |

### 4.3 Mandatory 5×5 DCSS Contact-Sheet QA Gate (`scripts/qa_sprite_sheet.py`)

No custom or kitbashed tile may merge into `crawl-ref/source/rltiles/` until it passes `scripts/qa_sprite_sheet.py` in CI / PR review:
1. **Automated Technical Assertions (Fail-Fast CI):**
   - Exact dimensions `32×32`, 8-bit RGBA PNG.
   - Zero semi-transparent halo pixels (`1 <= alpha <= 239` forbidden outside shadow rows `y >= 25` or explicitly tagged translucent terrain like crystal glass/water).
   - Silhouette bounding box check (not clipped by 0px margin unless full-bleed wall/floor tile).
   - Color-count sanity check (`<= 28` unique opaque colors per sprite — catches accidental raw AI/downscaled gradients!).
   - License provenance manifest check (every filename recorded in `rltiles/FROGCRAWL-CC0-MANIFEST.txt`; zero hits in `TILES_UNDER_UNKNOWN_LICENSE.md`).
2. **Visual 5×5 Context Contact Sheet Output (`scratch/qa/<slug>_sheet.png`):**
   - Automatically composites the candidate sprite at **1×** and **2× nearest-neighbor** in the center of a **5×5 dungeon tile vignette** surrounded by real DCSS `0.35.0` branch walls, floors, neighboring monsters, and items — rendered in both **full LOS illumination** and **dimmed fog-of-war** — so reviewers immediately spot outline thickness, brightness, or scale mismatches before merging.

### 4.4 Concrete v0.1 Sprite Manifest (Branches, Species, Bosses, Runes, Sets & Systems)

Every v0.1 content deliverable mapped cleanly to its verified **Tier 1** source (DCSS `0.35.0` CC0 `rltiles/` or CrawlBand `lib/xtra/dcss32/custom/`) vs. a disciplined **Tier 2** bespoke queue (**only 11 new custom sprites needed for the entire v0.1 launch!**):

| Category | Entity / Asset | Tier | Exact Source / Bespoke 32×32 Brief |
|---|---|---|---|
| **Branch 1: Camelot (3F)** | Walls, Floors, Banners & Doors | **Tier 1** | DCSS `dngn/wall/cathedral_*`, `dngn/floor/marble_*` / `cobble_blood*`, `dngn/gateways/dngn_enter_vaults` (palette-tinted royal gold-blue) |
| | Knights, Paladins, Squires, Merlin-type Casters | **Tier 1** | DCSS `mon/humanoids/humans/vault_guard`, `paladin`, `ironbrand_convoker`, `vault_warden`, `deep_elf_high_priest` |
| | **Arthur Pendragon (Boss)** | **Tier 2 (#1)** | Crowned silver-and-royal-blue plate sovereign wielding radiant Excalibur + crimson mantle (`#2a4d8f` / `#e8c55a` ramp) |
| **Branch 2: Witch Wood (4F)** | Walls, Floors, Tangled Vines & Bog | **Tier 1** | DCSS `dngn/wall/wall_vines*`, `dngn/floor/grass*` + `swamp*`, `dngn/trees/mangrove*` / `dead_tree*` |
| | Witches, Spriggans, Thorn Horrors, Spiders & **Gertrude** (`Wood:4` Co-Guardian) | **Tier 1** | DCSS `mon/humanoids/humans/kirke`, `enchantress` (*Gertrude*), `spriggan_druid`, `fungi_plants/thorn_hunter`, `animals/redback`, `jumping_spider` |
| | **Shelob, Spider of Darkness (Boss)** | **Tier 2 (#2)** | Hulking obsidian-violet broodmother (`#1c1626`→`#584273`) with 8 gleaming crimson eyes, barbed legs, and glistening venom fangs (distinct from normal DCSS spiders) |
| | **Bramble Rune** | **Tier 2 (#3)** | Thorny emerald-and-silver knotted briar sigil glowing with pale witchlight centered at `y=15` |
| **Branch 3: Crystal Castle (3F)** | Crystal Walls, Reflective Floors & Prism Pillars | **Tier 1** | DCSS `dngn/wall/crystal_wall*`, `dngn/floor/crystal_floor*` / `glass_floor*`, CrawlBand `custom/mirror_crystal.png` |
| | Crystal Guardians, Golems, Prismatic Casters | **Tier 1** | DCSS `mon/nonliving/crystal_guardian`, `glass_eye`, `shining_eye`, `orb_guardian`, `vault_master_elementalist` |
| | **Diamond Dragon (Boss)** | **Tier 2 (#4)** | Faceted crystalline-white & pale-cyan great wyrm (`#9ecae6`→`#f2fbff`) with prismatic specular glints and razor tail |
| | **Crystal Rune** | **Tier 2 (#5)** | Faceted octahedral ice-diamond prism rune with inner violet-cyan refraction |
| **v0.1 Species (5)** | **Beholder** | **Tier 1** | **Reuse CrawlBand `custom/beholder.png`** directly (already DCSS `0.35.0`-matched CC0!) |
| | **Hydra** (scaling heads) | **Tier 1** | DCSS `mon/dragons/hydra1`..`hydra5` (dynamic head-count sprite already built into DCSS `rltiles/`!) |
| | **Goblin** | **Tier 1** | DCSS `player/base/goblin_*` / `mon/humanoids/goblin` (full paperdoll-compatible base) |
| | **Fairy** | **Tier 1 / 2 (#6)** | Tier 1 bridge: `mon/nonliving/shadow_spriggan` (tinted iridescent); Tier 2 (#6): crisp luminous winged Fey base (`player/base/fairy_m/f`) |
| | **XL-Evolving Dragon** (Hatchling → Drake → Wyrm) | **Tier 1 / 2 (#7–#8)** | Tier 1 for Juvenile/Adult (`mon/dragons/fire/ice/storm/shadow_dragon` + `draconian` paperdoll); Tier 2 (#7 Hatchling, #8 Elder Great Wyrm) for distinct XL 1 & XL 21+ evolution milestones |
| **v0.1 Backgrounds (2)** | **Noble** (Bazaar) & **Mirror-Master** | **Tier 1** | DCSS `item/misc/misc_voucher` / `armour/headgear/urand_crown_of_vainglory`; CrawlBand **`custom/mirror_crystal.png`** (for Mirror-Master + floor mirrors!) |
| **Gods & Systems** | **Pakellas** Altar & Icon | **Tier 1** | DCSS `rltiles/` already includes legacy CC0 Pakellas altar/icon (`dngn/altars/pakellas*`, `gui/invocations/*`) — verify against unknown-license list, else palette-remap Forgecraft/Qazlal altar |
| | **Shattered Altar** (Kimchi Altar Smashing) | **Tier 2 (#9)** | Cracked, rubble-strewn stone altar split down the middle with rising violet-gold residue sparks |
| | **Reforge Anvil** (Dungeon Feature) | **Tier 2 (#10)** | Heavy dark-iron runed smithing anvil with glowing amber rune inlay on stone pedestal |
| | **Bunker Shield** (Item + Deployable Barricade) | **Tier 2 (#11)** | Reinforced riveted tower-pavise shield + matching 32×32 planted barricade terrain overlay |
| | **6 Branded Caster Staves** | **Tier 1** | DCSS `item/staff/staff_*` (distinct staves for *Warped, Scoped, Flayed, Shielded, Energetic, Chaos-Weaving*) |
| | **4 Multi-Piece Artifact Sets (13 pcs)** | **Tier 1** | Reuse exact verified CC0 `urand_*` / `spwpn_*` mappings from `docs/design/sprite_audit_and_art_proposal.md` §5C (*Golem Mech-Panoply*, *Archmage's Regalia*, *Olympian Aegis*, *Shadowstalker's Kit*) |
| | **Future v0.2/v0.3 Frog Icons (Already Ready!)** | **Tier 1** | CrawlBand `custom/` already ships CC0 **`morgoth.png`**, **`sentient_ring.png`**, **`chest_mimic.png`**, **`tonberry.png`**, **`unicorn_of_order.png`**, **`quylthulg.png`**, **`xorn.png`**, **`cerberus.png`**, **`filthy_rag.png`**, and **`hand_of_vecna.png`**! |

**Total v0.1 Bespoke Art Budget:** **11 Tier 2 sprites** (all scriptable in ~1 day using `scripts/generate_custom_sprites.py`'s `render_grid()` engine and verified by `scripts/qa_sprite_sheet.py`), unlocking 100% visual cohesion across all 3 flagship Frog branches, 5 new species, 2 backgrounds, and every v0.1 system.
