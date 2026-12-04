# CrawlBand Sprints & Micro-Games (`v1.2.0`)

Traditional FrogComposband campaigns can span 20–40 hours across 7 towns and 43 dungeons. **CrawlBand Sprints & Micro-Games** distill the full power of CrawlBand's 74 races, 52 classes, Multi-Piece Artifact Sets, and tactical combat into **8 self-contained 15–35 minute experiences** — playable in your desktop client, terminal, or directly in any browser with zero install.

- **Play Any Sprint in Your Browser:** [https://crawlband.org/play](https://crawlband.org/play) (click **Modes / Sprints** in the top HUD, or jump straight in via `?sprint=<slug>`!)
- **Launch on Desktop / Terminal:** Pick **Sprint / Micro-Game** at character birth, or pass `-S <slug>` on the command line:
  ```sh
  ./build/crawlband -msdl2 -S pits
  ./build/crawlband -mgcu  -S draft
  ```
- **Isolated Saves:** Every Sprint automatically saves to its own `sprint_<slug>` slot (both locally and in browser IndexedDB) so experimenting with Sprints **never** overwrites your Standard campaign save.

---

## The 8 Official Sprints & Micro-Games

| Slug | Name | Category | Duration | Difficulty | Browser Quick-Launch |
|---|---|---|---|---|---|
| `pits` | **Crucible of Pits** | Sprint | 20–35 min | Standard | [crawlband.org/play?sprint=pits](https://crawlband.org/play?sprint=pits) |
| `linesprint` | **The Iron Corridor** | Sprint | 15–25 min | Hard | [crawlband.org/play?sprint=linesprint](https://crawlband.org/play?sprint=linesprint) |
| `draft` | **The Crucible Draft** | Micro-Game | 15–25 min | Standard | [crawlband.org/play?sprint=draft](https://crawlband.org/play?sprint=draft) |
| `pocket` | **Pocket Band** | Micro-Game | 25–40 min | Standard | [crawlband.org/play?sprint=pocket](https://crawlband.org/play?sprint=pocket) |
| `predator` | **Apex Predator** | Micro-Game | 15–25 min | Exotic | [crawlband.org/play?sprint=predator](https://crawlband.org/play?sprint=predator) |
| `vaults` | **The Four Vaults** | Micro-Game | 20–35 min | Hard | [crawlband.org/play?sprint=vaults](https://crawlband.org/play?sprint=vaults) |
| `dojo` | **Beam & Bowling** | Micro-Game | 10–20 min | Starter | [crawlband.org/play?sprint=dojo](https://crawlband.org/play?sprint=dojo) |
| `ziggurat` | **The Infinite Ziggurat** | Sprint | 20–35 min+ | Hard | [crawlband.org/play?sprint=ziggurat](https://crawlband.org/play?sprint=ziggurat) |

---

### 1. Crucible of Pits (`pits`) — *Classic Sealed-Chamber Sprint*
- **Mode:** Single handcrafted `MAP` · **Win:** Slay the final boss in the sealed boss vault.
- **How It Plays:** You start in a central shop hub surrounded by **14 glass-walled encounter chambers** of escalating threat. Inspect every chamber through the glass before cracking its door, choose your own order of engagement, spend boosted gold in high-tier shops, and snowball your build to take down the final boss vault.
- **Tip:** Use hover tooltips and `*` targeting through glass walls to check monster burst damage and resistances before opening the next chamber!

### 2. The Iron Corridor (`linesprint`) — *Relentless 1-Tile Gauntlet*
- **Mode:** Single handcrafted `MAP` · **Win:** Fight to the end of the corridor and slay the corridor boss.
- **How It Plays:** Inspired by DCSS's beloved *Line Sprint* — a narrow 1-tile linear gauntlet punctuated by 3×3 tactical alcoves and **5 milestone shop alcoves**. There is no staircase escape and no easy retreat: positioning, chokepoint discipline, and consumable pacing decide everything.
- **Tip:** Watch for `RF7_TACTICAL_WINDUP` enemies in straight corridors — duck into a 3×3 side alcove before their red Wind-Up Beam fires!

### 3. The Crucible Draft (`draft`) — *Roguelite Pick-1-of-3 Arena*
- **Mode:** `WAVES` (10 waves, `DRAFT_MODE:1`) · **Win:** Clear all 10 escalating boss waves.
- **How It Plays:** A compact gladiator arena with **10 handcrafted waves**. Every time you clear a wave, **3 Draft Pedestals** materialize with smart-filtered upgrades (`equip_can_wield()` ensures items fit your race's body topology!). Picking up one pedestal dissolves the other two — turning every run into a rapid, high-agency roguelite buildcraft draft.
- **Tip:** Use `equip_sim_diff()` (`I`) on all three pedestals before picking so you never accidentally drop a critical resistance (`[LOSES COVERAGE]`) right before a high-elemental wave.

### 4. Pocket Band (`pocket`) — *10-Floor Compressed Angband*
- **Mode:** `TOWER` (Hub Town + 10 floors, DL 10 → DL 100, `ALLOW_RECALL:1`) · **Win:** Slay The Serpent of Chaos on Floor 10 (DL 100).
- **How It Plays:** The full FrogComposband progression arc compressed into **10 compact tower floors** stepping cleanly by 10 dungeon levels per floor (with Recall back to the Hub Town allowed between dives!). Floor 9 brings **Oberon, King of Amber** (DL 90); Floor 10 culminates against **The Serpent of Chaos** (DL 100) with accelerated XP and guaranteed boss/acquirement loot.
- **Tip:** Recall to town after clearing key depth milestones to re-evaluate your Resistance `%` totals on `C` before diving into DL 70–100.

### 5. Apex Predator (`predator`) — *Monster-Race Evolution Gauntlet*
- **Mode:** `STAGES` (6 themed predator arenas, `RACE_FILTER:MONSTER_ONLY`, `MUTAGEN_SHRINE:1`) · **Win:** Conquer all 6 predator arenas.
- **How It Plays:** Restricted exclusively to CrawlBand's **27 Monster Races** (Dragon, Beholder, Hydra, Golem, Spider, Ring, Quylthulg, Possessor, and more!) at **8× XP** so you blast through your full monster evolution tree in 20 minutes. Clearing each arena spawns a **Pick-1-of-3 Mutagen Shrine** offering permanent stat/combat mutations before descending to the next habitat.
- **Tip:** Remember that non-humanoid monster races have custom body slots — check `e` (Equipment) after each evolution stage!

### 6. The Four Vaults (`vaults`) — *Artifact Set Heist*
- **Mode:** Single handcrafted `MAP` (`VAULT_SEAL:1`) · **Win:** Unseal the Central Crown Vault and defeat its sovereign.
- **How It Plays:** Four themed elemental wings guard CrawlBand's **4 Multi-Piece Artifact Sets** (`Golem Mech-Panoply`, `Archmage's Regalia`, `Olympian Aegis`, and `Shadowstalker's Kit`, IDs `398..410`). **Completing any Artifact Set OR slaying any 2 wing guardians** shatters the glass seal around the Central Crown Vault for the final showdown.
- **Tip:** Inspect your active set progress on Page 1 of `C` — chasing a full 3pc or 4pc set bonus lets you crack the Crown Vault with massive stat spikes!

### 7. Beam & Bowling (`dojo`) — *10-Room CrawlBand Mechanics Dojo*
- **Mode:** `STAGES` (10 puzzle chambers with curated `S:STAGE_ITEM` kits) · **Win:** Clear all 10 tactical puzzle chambers.
- **How It Plays:** The fastest, most fun way for new and returning players to master every CrawlBand signature mechanic! Each room hands you a tailored toolset (`S:STAGE_ITEM`) and challenges you to solve a crisp tactical puzzle: sidestepping **Wind-Up Beams**, raising **Bunker Shield** barricades, slamming foes with **Heavy Blunt Knockback-Bowling**, curving **Ricochet Slings**, freezing **Ice/Obsidian Terrain Bridges**, stacking **Venom Shred**, and surviving **Slot-Suppression**.
- **Tip:** Start here if you're brand new to CrawlBand — you'll learn every unique mechanic in 10 minutes!

### 8. The Infinite Ziggurat (`ziggurat`) — *12-Floor Wave Gauntlet + Endless Mode*
- **Mode:** `WAVES` (12 themed waves, `ALLOW_ENDLESS:1`) · **Win:** Clear Wave 12 — then optionally push deeper in **Endless Mode**!
- **How It Plays:** Inspired by DCSS Ziggurats: 12 themed compact encounter waves (Dragons, Demons, Undead, Constructs, Planar Rift Wardens, Pantheon Champions, and more) with escalating loot and density. Clearing Wave 12 awards full Sprint Victory and unlocks **Endless Mode** so maxed-out builds can see how far past Wave 12 they can push.
- **Tip:** Keep AoE wands/staves, `Scroll of Warding`, and `P` Sustained Utility Buffs ready before triggering the next wave.

---

## Create Your Own Micro-Game in `lib/edit/sprints/`

CrawlBand's Sprint Engine (`src/sprint.c`) is **100% data-driven**. You can author brand-new Sprints, puzzle dojos, boss rushes, or compressed towers using plain ASCII text files — **zero C code required!**

### Step 1: Register Your Slug in `lib/edit/sprints/index.txt`
Add your lowercase slug (`[a-z0-9_-]{1,24}`) on its own line in `lib/edit/sprints/index.txt`:
```text
pits
linesprint
draft
pocket
predator
vaults
dojo
ziggurat
my_gauntlet
```

### Step 2: Create `lib/edit/sprints/<slug>.txt` (Pure ASCII)
Sprint files are parsed via `parse_edit_file("sprints/<slug>.txt", ...)` and support:
- `#` comment lines, `%:t_pref.txt` includes, and `?:[...]` conditionals
- `S:` Sprint directives (parsed by `src/sprint.c`)
- Standard `T:` / `L:` / `M:` map blocks (passed directly to `src/init1.c:parse_room_line()`)

#### Required Top-Level `S:` Header Directives

| Directive | Allowed Values / Description |
|---|---|
| `S:ID:<slug>` | Must match the filename (`<slug>.txt`) and `index.txt` entry. |
| `S:NAME:<Display Name>` | Title shown in the Birth Picker, dumps, and web HUD. |
| `S:CATEGORY:<Sprint\|Micro-Game>` | Display badge category. |
| `S:TAGLINE:<text>` | Short 1-line pitch shown on launcher cards. |
| `S:DURATION:<text>` | Estimated run length (e.g. `15-25 min`). |
| `S:DIFFICULTY:<Starter\|Standard\|Hard\|Exotic>` | Difficulty tier badge. |
| `S:MODE:<MAP\|WAVES\|TOWER\|STAGES>` | `MAP` = 1 handcrafted level; `WAVES` = 1 arena + `S:WAVE:` spawns; `TOWER` = procedural floors + `S:FLOOR:`; `STAGES` = multi-room file with `S:STAGE:` blocks. |
| `S:XP_MULT:<int>` | XP multiplier percentage (`100` = 1.0x, `500` = 5.0x, `800` = 8.0x). |
| `S:GOLD_MULT:<int>` | Gold drop multiplier percentage (e.g. `300` = 3.0x). |
| `S:START_LEVEL:<1..30>` | Starting character level. |
| `S:START_GOLD:<int>` | Starting gold at birth. |
| `S:BASE_DEPTH:<int>` | Default dungeon/monster/loot depth for single-map modes. |
| `S:SHOP_TIER:<0..5>` | Shop inventory power boost (`0` = stock, `5` = endgame). |
| `S:ALLOW_RECALL:<0\|1>` | `0` = self-contained; `1` = Word of Recall returns to Hub Town (`TOWER`). |
| `S:ALLOW_TELEPORT_LEVEL:<0\|1>` | `0` blocks Teleport Level to prevent cheesing arenas/corridors. |
| `S:RACE_FILTER:<ALL\|MONSTER_ONLY\|STANDARD_ONLY>` | Restricts birth race picker (`MONSTER_ONLY` for Monster Race sprints). |
| `S:DRAFT_MODE:<0\|1>` | `1` spawns 3 interactive Pick-1-of-3 Draft Pedestals between waves. |
| `S:MUTAGEN_SHRINE:<0\|1>` | `1` offers a 1-of-3 Mutagen Shrine bonus between stages. |
| `S:ALLOW_ENDLESS:<0\|1>` | `1` offers optional post-win Endless waves after clearing `CLEAR_WAVES`. |
| `S:VAULT_SEAL:<0\|1>` | `1` unseals `=` glass vault seals when a Set is completed or 2 `S:WING_GUARDIAN`s fall. |
| `S:WIN_CONDITION:<SPEC>` | `KILL_BOSS:<r_idx>`, `CLEAR_WAVES:<N>`, or `CLEAR_STAGES:<N>`. |

#### Optional Multi-Line `S:` Directives
- `S:DESC:<line>` — 1–3 descriptive lines displayed in the Desktop Birth Picker & `sprints.json`.
- `S:STARTER_ITEM:<tval>:<sval>:<qty>:<ego_or_0>` — Grants starting gear at birth (e.g. `S:STARTER_ITEM:34:5:1:276` for a `Shield of Bunkering`).
- `S:WAVE:<num>:<depth>:<title>:<r_idx1>[,<r_idx2>,...]` — *(For `MODE:WAVES`)* Spawns listed monster IDs on arena floor tiles; clearing all hostiles advances.
- `S:FLOOR:<num>:<depth>:<boss_r_idx_or_0>:<title>` — *(For `MODE:TOWER`)* Sets floor `num`'s depth and guaranteed boss `r_idx` (if `> 0`).
- `S:STAGE:<num>:<depth>:<title>` — *(For `MODE:STAGES`)* Marks the start of stage `num`'s `S:STAGE_ITEM:` + `T:`/`L:`/`M:` block.
- `S:STAGE_ITEM:<tval>:<sval>:<qty>:<ego_or_0>` — Grants per-stage kit items on entering that stage.
- `S:WING_GUARDIAN:<r_idx>` — *(For `VAULT_SEAL:1`)* Registers a wing guardian monster ID.

#### Map Block Rules (`T:` / `L:` / `M:`) — Zero Parse Errors!
1. Always include `%:t_pref.txt` if you reuse standard terrain letters, and start every map block with:
   ```text
   T:QUEST:NORMAL:NO_ROTATE
   ```
2. Every `M:` map MUST be a **strict rectangle** (`<= 66` rows tall × `<= 198` columns wide) and contain at least one **`@`** player start tile.
3. **`MON(...)` accepts ONLY 1 or 2 comma-separated arguments!** Combine multiple flags with `|` in the second argument:
   - Good: `L:a:MON(1395, NO_SLEEP | NO_GROUP)` or `L:b:MON(DRAGON, DEPTH+10 | NO_SLEEP)`
   - Bad: `L:a:MON(1395, NO_SLEEP, NO_GROUP)` *(parse error!)*
4. Valid terrain features from `f_info.txt` & `t_pref.txt`:
   `PERMANENT`, `PERMANENT_GLASS_WALL`, `GLASS_WALL`, `FLOOR`, `CLOSED_DOOR`, `LOCKED_DOOR_1`..`LOCKED_DOOR_7`, `CLOSED_GLASS_DOOR`, `UP_STAIR`, `DOWN_STAIR`, `DEEP_WATER`, `SHALLOW_WATER`, `DEEP_LAVA`, `SHALLOW_LAVA`, `GENERAL_STORE`, `ARMOURY`, `WEAPON_SMITHS`, `TEMPLE`, `ALCHEMY_SHOP`, `MAGIC_SHOP`, `BLACK_MARKET`, `HOME`, `BOOKSTORE`, `SHROOMERY`.
5. Numeric artifact & ego spawns work directly: `ART(398)`..`ART(410)` and `OBJ(wizardstaff):EGO(270)`.

---

### Minimal Working Example (`lib/edit/sprints/mini_arena.txt`)

```text
# Minimal custom CrawlBand Sprint example (pure ASCII)
%:t_pref.txt

S:ID:mini_arena
S:NAME:Rift Duel
S:CATEGORY:Micro-Game
S:TAGLINE:Two escalating waves against CrawlBand's tactical planar foes
S:DURATION:5-10 min
S:DIFFICULTY:Standard
S:MODE:WAVES
S:XP_MULT:600
S:GOLD_MULT:400
S:START_LEVEL:15
S:START_GOLD:5000
S:BASE_DEPTH:35
S:SHOP_TIER:3
S:ALLOW_RECALL:0
S:ALLOW_TELEPORT_LEVEL:0
S:RACE_FILTER:ALL
S:DRAFT_MODE:1
S:MUTAGEN_SHRINE:0
S:ALLOW_ENDLESS:0
S:VAULT_SEAL:0
S:WIN_CONDITION:CLEAR_WAVES:2
S:DESC:Face a Rift Lancer squad, draft an upgrade, and survive the Apex Rift Warden!
S:STARTER_ITEM:34:5:1:276
S:WAVE:1:35:Vanguard:1395,1395,1397
S:WAVE:2:60:The Warden:1404

T:QUEST:NORMAL:NO_ROTATE
L:#:PERMANENT
L:.:FLOOR
L:@:FLOOR
L:1:GENERAL_STORE
L:2:MAGIC_SHOP
M:###############
M:#1...........2#
M:#.............#
M:#......@......#
M:#.............#
M:#.............#
M:###############
```

### Step 3: Validate & Playtest Your Custom Sprint
Run CrawlBand's built-in **Check 8 Sprint Validator** before launching — it verifies `index.txt`, all `S:` headers, rectangular `M:` geometry, `@` spawn, every monster/artifact/item ID, and pure-ASCII hygiene:

```sh
python3 scripts/validate_data.py
./build/crawlband -msdl2 -S mini_arena
```

To also expose your custom Sprint in the `crawlband.org` web launcher (`site/data/sprints.json`), re-run:
```sh
python3 scripts/build_catalog.py
```
