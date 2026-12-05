# CrawlBand Sprints & Micro-Games Blueprint

> **Vision:** Pair CrawlBand's maximalist 74-race x 52-class sandbox and instant browser edition (`https://crawlband.org/play`) with **15-to-30-minute self-contained Sprints and original Micro-Games** — zero wilderness downtime, high tactical density, 100% data-driven in `lib/edit/sprints/*.txt`, and launchable in one click via desktop birth menu or direct URL (`crawlband.org/play?sprint=pits`).

---

## 1. Engine Audit: How Little C Plumbing CrawlBand Actually Needs

CrawlBand **already owns 85% of a full Sprint & Micro-Game engine** inside its existing quest, room-template, town, arena, speed-mode, and WebAssembly layers.

| Existing Subsystem | Exact CrawlBand Files & Symbols | What We Reuse Directly |
| :--- | :--- | :--- |
| **ASCII Map & Legend Parser** | [rooms.h](../../src/rooms.h#L83-L114), [rooms.c](../../src/rooms.c), [q_thieves.txt](../../lib/edit/q_thieves.txt#L21-L36) | Full `T:`, `L:`, `M:` ASCII map parsing with `MON(name, DEPTH+N, NO_SLEEP, HASTE, NO_GROUP)`, `OBJ(*)`, `EGO(...)`, `ART(...)`, `TRAP(...)`, and conditional `?:[EQU $CLASS ...]` / `?:[EQU $RACE ...]` scripting! |
| **In-Dungeon Shops & Services** | [t_pref.txt](../../lib/edit/t_pref.txt#L21-L45), [shop.c](../../src/shop.c), [bldg.c](../../src/bldg.c) | Any Sprint map can embed `GENERAL_STORE`, `ARMOURY`, `WEAPON_SMITHS`, `ALCHEMY_SHOP`, `MAGIC_SHOP`, `BLACK_MARKET`, `BOOKSTORE`, `SHROOMERY`, `HOME`, or Reforging buildings directly inside the dungeon via `L:` legends! |
| **Fixed Level Generation & Win Hooks** | [quest.h](../../src/quest.h#L19-L63), [quest.c](../../src/quest.c#L1271-L1335), [generate.c](../../src/generate.c#L1346-L1930) | `quests_generate()` / `quest_get_map()` builds deterministic single-screen or full `66x198` handcrafted levels; `quests_on_kill_mon()` and `quests_on_get_obj()` already track `QG_CLEAR_LEVEL`, `QG_KILL_MON`, and `QG_FIND_ART`! |
| **Accelerated Pacing / XP Scaling** | [py_birth.c](../../src/py_birth.c#L536-L601), [melee2.c](../../src/melee2.c#L4780-L4786), [object2.c](../../src/object2.c#L2130-L2134) | `coffee_break` (`SPEED_COFFEE`, `SPEED_INSTA_COFFEE`) already scales XP, loot quality (`f1`/`f2`), gold, and Reforging costs cleanly across the engine. |
| **Game Mode Birth Menu** | [py_birth.c](../../src/py_birth.c#L536-L915) | Birth flow already branches cleanly on `game_mode` (`GAME_MODE_BEGINNER`, `GAME_MODE_NORMAL`, `GAME_MODE_MONSTER`) — adding `GAME_MODE_SPRINT` (with a Sprint Picker screen) slots right in. |
| **WASM Browser Launch** | [play.js](../../site/js/play.js#L503-L508), [main.c](../../src/main.c#L441-L545) | `play.js` passes `arguments: ['-msdl2']` directly to `main(argc, argv)`. Reading `new URLSearchParams(location.search).get('sprint')` and passing `['-msdl2', '-S', slug]` launches straight into any Sprint's character creation! |

### Architecture: One Thin Data-Driven Sprint Spine (`src/sprint.h`, `src/sprint.c`)

```mermaid
flowchart LR
    A["Desktop Birth Menu or URL ?sprint=pits"] --> B["sprint_select(slug)"]
    B --> C["lib/edit/sprints/<slug>.txt"]
    C --> D["S: Declarative Headers (XP_MULT, WIN_CONDITION, DRAFT_MODE, ...)"]
    C --> E["Existing rooms.c L:/M: Map & Legend Parser"]
    D --> F["Active Sprint Runtime (sprint.c)"]
    E --> F
    F --> G["melee2.c XP_MULT / object2.c GOLD_MULT"]
    F --> H["generate.c Fixed Map / Multi-Floor Tower"]
    F --> I["Wave / Draft Pedestal / Boss Win Trigger"]
    F --> J["v7.3.5 Savefile + Separate WASM IDBFS Slot"]
```

### Declarative Sprint File Format (`lib/edit/sprints/*.txt`)

Every Sprint and Micro-Game is a **pure-text file** combining a small `S:` header block with CrawlBand's existing `L:`/`M:`/`?:` syntax:

```ini
# Example: lib/edit/sprints/pits.txt
S:ID:pits
S:NAME:Crucible of Pits
S:TAGLINE:Central shop hub + 14 escalating sealed encounter chambers
S:DURATION:20-35 min
S:DIFFICULTY:Standard
S:XP_MULT:500            # 5.0x XP (percentage, 100 = 1.0x)
S:GOLD_MULT:300          # 3.0x gold drops for rich shop decisions
S:START_LEVEL:1          # Optional head-start level (1..30)
S:START_GOLD:600         # Starting gold for hub shopping
S:PERMA_DEPTH:0          # 0 = per-room MON(DEPTH) scaling, or fixed DL
S:ALLOW_RECALL:0         # 0 = self-contained (no overworld escape)
S:ALLOW_TELEPORT_LEVEL:0 # Prevents cheesing single-map sprints
S:DRAFT_MODE:0           # 1 = enable pick-1-of-3 Draft Pedestals between waves
S:RACE_FILTER:ALL        # ALL | MONSTER_ONLY | STANDARD_ONLY
S:WIN_CONDITION:KILL_BOSS(1404) # KILL_BOSS(r_idx) | FIND_OBJ(k_idx/a_idx) | CLEAR_WAVES(N) | CLEAR_FLOOR(N)

# Reuse existing town shops + dungeon legends!
%:t_pref.txt
L:A:MON(ORCS, DEPTH=8, NO_SLEEP)
L:B:MON(TROLLS, DEPTH=25, NO_SLEEP)
L:Z:MON(1404, NO_SLEEP)   # Apex Rift Warden capstone
L:d:LOCKED_DOOR           # Sealed chamber doors
M:###########################################
...
```

**Total new C code needed for the entire Sprint Spine:** ~500–700 lines across `src/sprint.h` + `src/sprint.c`, plus tiny 3–10 line hooks in `src/py_birth.c`, `src/generate.c`, `src/dungeon.c`, `src/melee2.c`, `src/object2.c`, `src/xtra2.c`, `src/save.c`, `src/load.c`, and `src/main.c` (`-S <slug>`).

---

## 2. Clean-Room Flagship Sprints (Original Maps, Zero DCSS GPL Code/Maps)

All Sprint maps, encounters, and layouts below are **100% original CrawlBand designs** inspired by the *design philosophy* of classic DCSS sprints without copying any DCSS map files or code.

### Sprint 1: *Crucible of Pits* (The Pits Archetype)
- **Pitch:** A compact, tense single-floor dungeon (`~55 x 110`) built around a **central safe Sanctum Hub** surrounded by **14 sealed encounter chambers** arranged in concentric/radial difficulty tiers (`Tier I: DL 5-15`, `Tier II: DL 20-38`, `Tier III: DL 45-68`, `Tier IV: DL 75-92`) plus the **Final Boss Vault**.
- **Hub Economy:** The central Sanctum holds a `BLACK_MARKET`, `ALCHEMY_SHOP`, `MAGIC_SHOP`, `BOOKSTORE`, `WEAPON_SMITHS`, `ARMOURY`, and a **Reforging / Enchanting Anvil** — plus CrawlBand's `^F` Global Stash Search works across every shop and chamber pile on the floor!
- **Tactical Loop & Choice:** Every chamber has a visible glass-wall preview (`GLASS_WALL` / `PERMA_GLASS_WALL` — already in `f_info.txt`!) or inscription plaque showing what lives inside (e.g., *Spider Nest -> Free Action Gloves*, *Orc Foundry -> Branded Weapon*, *Rift Sanctum -> Wizardstaff of the Warped*, *Dragon Lair -> DSM + Speed Boots*). Players choose **which risk to take in which order** to assemble resistances and power before cracking the Boss Vault!
- **Pacing:** `XP_MULT:500`, `GOLD_MULT:350`, `START_GOLD:500`, `WIN_CONDITION:KILL_BOSS(MON_SERPENT_OF_CHAOS or Apex Rift Warden)` -> **20–35 minutes**.

```text
  [T3: Crypt]    [T4: Wyrm Vault]    [T3: Rift Lab]
       +                +                  +
  [T2: Trolls] - [   SANCTUM HUB   ] - [T2: Hydras]
       +         [ Shops + Reforge ]        +
  [T1: Kobolds]  [  Start @ Safe   ]  [T1: Spiders]
       +                +                  +
  [T1: Orcs]     [T2: Acid Turrets]  [T4: FINAL BOSS]
```

### Sprint 2: *The Iron Corridor* (`LineSprint` Archetype)
- **Pitch:** A relentless **1-tile-wide horizontal gauntlet** (`~15 x 185`, wrapping in 2–3 switchbacks to fit CrawlBand's `66 x 198` map cleanly) with **zero kiting room**. Every 15–20 tiles sits a sealed steel door opening into a **3x3 Tactical Alcove** (giving just enough lateral space to sidestep a Wind-Up Beam or visit a **Milestone Vending Shop** / Healing Fountain).
- **Why It Shines in CrawlBand:** Mechanics that feel situational in open Angband become **superstars** in a 1-tile corridor:
  - **Blunt Knockback-Bowling** slams dead frontline enemies straight down the pipe into the monster behind them!
  - **Piercing Bolts / Elemental Beams / Spell Lines** cleave 4–5 queued foes at once.
  - **Bunker Shield (`EFFECT_BUNKER_WALL`)** buys emergency breathing room in alcoves.
  - **Telegraphed Wind-Up Beams** (Rift Lancer, Solar Arcanist) force dramatic dashes into the nearest 1-tile side pocket!
  - **Venom Shred** lets poison builds melt high-resist chokepoint tanks.
  - **Pet Recall Adjacent** prevents summoned armies from stalling behind corners.
- **Pacing:** `XP_MULT:600`, `GOLD_MULT:300`, progressive monster tiers from DL 3 to DL 85, 5 Milestone Shops embedded in alcoves, `WIN_CONDITION:KILL_BOSS` at the far end of the Iron Corridor -> **15–25 minutes**.

```text
##############################################################
# @..o.o..+..p..R..+..[Alcove: Shop]+..U..D..+..W..[BOSS] > #
#########.#.######.#.###############.#.#####.#.###############
         #.#      #.#  (Sidestep     #.#     #.#
         ###      ###   pockets!)    ###     ###
```

### 3 Additional Sprint Archetypes (Phase 2)
1. ***The Red Citadel* (Stealth & Infiltration Sprint):** A multi-wing fortress of sleeping patrol guards, locked treasure vaults, and alarm traps rewarding Stealth, Digging, Teleport-Other, and assassin backstabs (`Shadowstalker's Kit` shines!).
2. ***The Infinite Ziggurat* (Escalating Wave Arena):** 12 themed compact floors (`Dragons`, `Demons`, `Undead`, `Constructs`, `Rift & Void`, `Pantheon`, etc.) with a one-way `>` staircase that unlocks only when the floor is cleared — plus an optional post-win **Endless Mode** with leaderboard depth!
3. ***The Elemental Crossing* (Terrain-Alchemy Gauntlet):** A magma-and-flooded chasm dungeon where every player starts with Cold & Water wands/scrolls, turning CrawlBand's **Dynamic Ice & Obsidian Terrain Bridges** into the core navigation mechanic!

---

## 3. Six Original CrawlBand-Native Micro-Games (Going Beyond DCSS!)

CrawlBand's engine supports entire **micro-roguelike genres** that DCSS simply does not have (74 races including 27 evolving Monster Races, Multi-Piece Artifact Sets, 113 body topologies, Reforging, and tactical M4 mechanics).

### 1. *Pocket Band* (The 10-Floor Speedrun Tower)
- **Concept:** The **complete Angband/FrogComposband experience** compressed into **10 compact floors (`33 x 80`) + 1 Hub Town**.
- **Structure:** Floor 1 = DL 10, Floor 2 = DL 20 ... Floor 9 = DL 90 (Oberon), Floor 10 = DL 100 (Serpent of Chaos). Guaranteed mini-boss + Acquirement/Reforge drop every 3 floors (DL 30, 60, 90).
- **Rules:** `XP_MULT:600`, `GOLD_MULT:400`, instant free Recall to Hub Town, `ALLOW_STAIRS:BOTH`.
- **Why players will love it:** Solves Angband's #1 barrier (a full run takes 15–40 hours) — now you can experience a complete Level 1 -> Level 50 endgame arc in **25–35 minutes** during a lunch break!

### 2. *Apex Predator* (Monster Evolution Gauntlet)
- **Concept:** A micro-game built **exclusively around CrawlBand's 27 playable Monster Races** (`RACE_FILTER:MONSTER_ONLY` — Dragon, Vampire, Lich, Beholder, Hydra, Golem, Ring, Sword, Mimic, Spider, Quylthulg, Angel, Demon, etc.).
- **Structure:** 6 themed predator arenas (`Swamp`, `Crypt`, `Forge`, `Volcano`, `Void Rift`, `Olympus`) at `XP_MULT:800`, letting a Hatchling Dragon evolve into an Ancient Great Wyrm (or a Copper Ring evolve into the One Ring) inside a single **20-minute session**!
- **Twist:** Between arenas, a **Mutagen Shrine** lets you pick 1 of 3 beneficial mutations or body-slot relics tailored to your monster's exotic body layout.

### 3. *The Crucible Draft* (Roguelite Pick-1-of-3 Boss Rush)
- **Concept:** Pure combat buildcraft — zero trash mobs, zero corridor walking. Inspired by modern deckbuilder/roguelite draft loops (Hades / Slay the Spire) inside CrawlBand's deep combat engine!
- **Structure:** Start at `START_LEVEL:12` in a compact tactical arena (`25 x 45`, with pillars, water/lava pools, and Bunker-friendly cover). Survive **10 escalating Boss Waves** (each featuring an iconic FrogComposband/CrawlBand boss + thematic escorts).
- **The Draft Pedestal Hook (`DRAFT_MODE:1`):** After each wave, **3 glowing Draft Pedestals** appear in the arena center (inspectable with live `equip_sim_diff` Comparison Delta!). Stepping onto / picking up **one** pedestal item dissolves the other two:
  - Pedestal A: **Offense** (Branded Wizardstaff, Ricochet Sling, Ego/Artifact Weapon, High Spellbook)
  - Pedestal B: **Defense / Utility** (Bunker Shield, High-Resist Armor, Speed Boots, Artifact Set piece)
  - Pedestal C: **Consumable / Power Pack** (Healing + Speed + Warding bundle, Stat Potion, or `+5` Instant Levels)
- **Runtime:** **12–20 minutes**, infinitely replayable with any of the 74 x 52 builds!

### 4. *The Four Vaults* (Artifact Set Heist)
- **Concept:** A focused **4-wing mini-dungeon** showcasing CrawlBand's 4 M4 Multi-Piece Artifact Sets (`398..410`).
- **Structure:** Four elemental wings branch off a central Vault Gate:
  - *Iron Foundry* -> guards the 4 pieces of **Golem Mech-Panoply**
  - *Astral Observatory* -> guards the 3 pieces of **Archmage's Regalia**
  - *Storm Spire* -> guards the 3 pieces of **Olympian Aegis**
  - *Umbral Catacomb* -> guards the 3 pieces of **Shadowstalker's Kit**
- **Win Hook:** Assembling **any complete Artifact Set** (or defeating 2 wing guardians) breaks the seal on the **Central Crown Vault** for a final high-powered showdown while wearing a full 4-piece or 3-piece set!

### 5. *Beam & Bowling* (Tactical Puzzle Chambers)
- **Concept:** A 10-room curated **puzzle-tactics micro-campaign** (`START_LEVEL:25`, fixed premade loadout per room) teaching and testing CrawlBand's signature mechanics:
  - *Room 1–2:* Dodge multi-angle **Rift Lancer Wind-Up Beams** while closing distance.
  - *Room 3–4:* Chain **Blunt Knockback-Bowling** kills to shatter an armored line in 3 turns.
  - *Room 5–6:* Freeze deep water and cool lava with **Dynamic Terrain Bridges** to reach an isolated summoner.
  - *Room 7–8:* Use a **Bunker Shield** barricade to split a lethal demon pack and survive a **Void Disruptor's** temporary slot suppression.
  - *Room 9–10:* Stack **Venom Shred** with a Flayed Wizardstaff / Poison weapon to bring down an immune construct boss.
- **Why it's awesome:** Doubles as an interactive **Advanced Tactics Dojo** directly linkable from `crawlband.org/guide`!

### 6. *Community Moddable Micro-Game Format* (`lib/edit/sprints/*.txt`)
- Because Sprints live as plain ASCII text files in `lib/edit/sprints/` (with an index in `lib/edit/sprints/index.txt`), players and contributors can author **brand-new Sprints, puzzle packs, or boss gauntlets without writing a single line of C**!
- Extending `scripts/validate_data.py` with **Check 8 (Sprint Validator)** automatically verifies every Sprint's `S:` headers, `L:` legends, `M:` map dimensions, monster/artifact IDs, and playability bounds in CI.

---

## 4. Seamless Desktop & Browser (`crawlband.org/play`) Integration

1. **Desktop Birth Menu (`src/py_birth.c`)**:
   - Add **`Sprint / Micro-Game`** alongside Standard, Beginner, and Monster modes on the opening Game Mode menu.
   - Displays a crisp `z-doc` Sprint Picker card showing each mode's name, duration (`15-25 min`), difficulty badge, tagline, and rules (`5x XP`, `Draft Pedestals`, `Monster Races Only`).
2. **One-Click Browser Launch (`site/play.html` & `site/js/play.js`)**:
   - Add a compact **Quick Launch Mode Selector** above/beside the browser canvas on `crawlband.org/play` (or a dedicated `/sprints` showcase section on `crawlband.org`):
     - `Standard CrawlBand` -> `crawlband.org/play`
     - `Crucible of Pits` -> `crawlband.org/play?sprint=pits`
     - `The Iron Corridor (LineSprint)` -> `crawlband.org/play?sprint=linesprint`
     - `The Crucible Draft` -> `crawlband.org/play?sprint=draft`
     - `Pocket Band (10-Floor Tower)` -> `crawlband.org/play?sprint=pocket`
   - `site/js/play.js` reads `URLSearchParams.get('sprint')`, validates it against an allowlist `[a-z0-9_-]+`, passes `['-msdl2', '-S', slug]` to `createCrawlBandModule`, and uses a **separate savefile name (`sprint_<slug>`)** in IndexedDB so playing a quick 15-minute Sprint **never overwrites your main Standard CrawlBand save!**

---

## 5. Phased Delivery Roadmap

### Phase 1 — Sprint Engine MVP + 3 Flagship Modes *(Estimated: 1 Focused Milestone)*
1. **Engine Spine (`src/sprint.h`, `src/sprint.c`, `v7.3.5` save compat)**:
   - Parse `lib/edit/sprints/index.txt` and `lib/edit/sprints/<slug>.txt` (`S:` headers + existing `rooms.c` `L:`/`M:` parser).
   - Hook `XP_MULT`, `GOLD_MULT`, `START_LEVEL`, `START_GOLD`, `ALLOW_RECALL`, `WIN_CONDITION`, and **Draft Pedestal (`DRAFT_MODE:1`)** 1-of-3 item dissolve trigger (`quests_on_get_obj` / `pickup_aux` hook).
   - Wire `GAME_MODE_SPRINT` in `src/py_birth.c`, `-S <slug>` CLI flag in `src/main.c`, and `?sprint=<slug>` + separate savefile naming in `site/js/play.js`.
   - Persist `sprint_id` (`byte` / string slug) & wave counter in `src/save.c` / `src/load.c` guarded by `!savefile_is_older_than(file, 7, 3, 0, 5)` (100% backward-compatible with v7.3.2–v7.3.4 saves!).
2. **3 Ship-Ready Phase 1 Modes**:
   - **`pits` — *Crucible of Pits*** (Central Sanctum Hub + 14 sealed glass-walled encounter chambers + Boss Vault).
   - **`linesprint` — *The Iron Corridor*** (1-tile linear gauntlet with sidestep alcoves & 5 milestone shops).
   - **`draft` — *The Crucible Draft*** (10-wave Boss Rush with interactive Pick-1-of-3 Draft Pedestals — instant CrawlBand signature hit!).
3. **CI & Web Integration**:
   - Add **Check 8** to `scripts/validate_data.py` validating all `lib/edit/sprints/*.txt` files.
   - Add Sprint Quick-Launch cards to `site/play.html` and `site/index.html`, rebuild WASM (`site/wasm/`), and test every mode in Clang ASan/UBSan + Playwright headless browser!

### Phase 2 — CrawlBand-Native Micro-Game Pack
- **`pocket` — *Pocket Band*** (10-floor compressed Angband speedrun tower).
- **`predator` — *Apex Predator*** (Monster Race rapid-evolution gauntlet + Mutagen Shrines).
- **`vaults` — *The Four Vaults*** (4-wing Artifact Set heist featuring `398..410`).
- **`dojo` — *Beam & Bowling*** (10 handcrafted tactical puzzle rooms).
- **`ziggurat` — *The Infinite Ziggurat*** (12-floor themed wave climb + Endless post-win score).

---

## 6. Key Balance, Save & Edge-Case Guardrails

1. **Save Isolation (Zero Risk to Main Characters):** Sprints store their active `sprint_slug` in v7.3.5 saves AND default to a separate savefile name (e.g., `sprint_<slug>`) on both desktop and WASM IDBFS so players can jump into a 15-minute Sprint mid-campaign without touching their main character.
2. **Teleport / Destruction / Recall Anti-Cheese:** Single-map Sprints (`pits`, `linesprint`, `draft`) set `ALLOW_RECALL:0` and `ALLOW_TELEPORT_LEVEL:0` and wrap outer boundaries and chamber dividers in `PERMANENT` / `PERMA_GLASS_WALL` so `Destruction`, `Stone to Mud`, and `Teleport` cannot bypass sealed progression doors (reusing `quests_allow_all_spells()` in [quest.h](../../src/quest.h#L121)).
3. **Exotic Body & Class Support:** Just like [q_thieves.txt](../../lib/edit/q_thieves.txt#L40-L120), Sprint starter kits and Draft Pedestals can adapt via `?:[EQU $RACE ...]` / `?:[EQU $CLASS ...]` (or `equip_can_wield()` filtering in Draft mode) so Rings, Beholders, Dragons, Monks, and Mages never receive unusable pedestal trash.
4. **Shop Restocking & Gold Curve:** Hub shops in *Crucible of Pits* and alcove shops in *The Iron Corridor* should stock curated consumables (Phase Door, Teleport, Healing, Speed, Warding, Resist Potions, Spellbooks) scaled by `S:SHOP_TIER` rather than low-level town junk, making every gold coin a crisp tactical choice.
5. **Victory Celebration & Replayability:** Triggering `WIN_CONDITION` records turns taken, kills, final level, and Sprint name in the character dump & score file (with a crisp `"Continue Exploring / Endless"` vs. `"Retire Victorious"` prompt), giving Sprints natural speedrun / low-turn-count replayability.
