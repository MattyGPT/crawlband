# CrawlBand (FrogComposband × Modern DCSS): Modernization Blueprint & Execution Plan

> [!NOTE]
> **Variant Name:** **CrawlBand** (`crawlband` branch @ `d6de564d` already created cleanly in [`crawlband`](../../), keeping `master` untouched at upstream `3d28f6b1`)  
> **Recommended Base:** Fast-forward onto `Gliktch/froxcomposband` (`d6de564d`, `v7.3.2`, 2026-10-24) — a 100% linear fast-forward descendant of `sulkasormi/frogcomposband` (`3d28f6b1`) with **323 commits and 0 merge conflicts**.  
> **Host Toolchain Verified:** Linux with GCC 16.2, Clang 23.1, `cmake 4.5.1`, `sdl2 2.32.74`, `SDL2_ttf 2.24.0`, `libpng 1.6.59`, `freetype2 26.7.20`, `ncursesw 6.6`, plus system monospace TTFs (`JetBrainsMono`, `LiberationMono`).

---

## 1. Leveraging DCSS (`crawl/crawl`) in the "Kitchen Sink" Spirit

### A. Verified License Boundary (Critical)
Because 74 legacy FrogComposband C files carry the **1997 Ben Harrison non-commercial Angband license** (which is **GPL-incompatible**), we draw a crisp line between what is drop-in reusable vs. clean-room inspired:

| Category | License in `crawl/crawl` | How We Leverage It |
|---|---|---|
| **`crawl-ref/source/rltiles/` (8,239 active PNGs)** | **CC0 1.0 Public Domain** *(after excluding 112 pre-2010 tiles listed in `crawl/tiles/TILES_UNDER_UNKNOWN_LICENSE.md`)* | **Direct drop-in visual overhaul!** Gives FrogComposband a cohesive, modern 32×32 PNG-with-alpha visual identity with 100% legal cleanliness. |
| **`mon-data.h`, `spl-data.h`, `.des` vaults, C++ code** | **GPLv2+** | **Do NOT copy-paste verbatim.** |
| **DCSS Design Patterns & Archetypes** | Ideas / mechanics (not copyrightable) | **Clean-room FCPB-native ports:** build DCSS-inspired tactical monster archetypes, telegraphed attacks, active-piety patrons, themed dungeon branches, and 5-layer tile rendering natively in FrogComposband's C/edit files. |

### B. Exact Verified CC0 32×32 Tile Inventory (`crawl/crawl` HEAD)
Filtering `crawl-ref/source/rltiles/` against `crawl/tiles/TILES_UNDER_UNKNOWN_LICENSE.md` yields **8,239 CC0-safe 32×32 PNG sprites** (more than enough to replace FrogComposband's vintage 8×8/16×16 tiles and close the 325-monster / 36-object gap permanently):

| Folder | CC0-Safe PNGs | What It Unlocks for FrogComposband |
|---|---|---|
| `dngn/` | **2,307** | Distinct floor/wall/door/altar/trap/shopfront palettes to visually theme all **7 towns & 43 dungeons**! |
| `mon/` | **1,662** | Covers all **1,394 FCPB monsters** (260 undead, 245 constructs, 310 tentacles, 138 uniques, 121 animals, 116 humanoids, 57 panlords, 47 demons, plus dragons/slimes/spiders) + optional SDL2 hue tinting for elemental variants. |
| `player/` | **1,233** | Modular **paperdoll equipment layers** (race body + armor, cloak, helm, shield, weapon, gloves/boots, plus shapeshift forms). |
| `item/` | **1,121** | Over 2× FCPB's **537 base objects** (297 weapons, 251 armor, 72 rings, 62 amulets, 59 potions, 38 books, 37 scrolls, 35 wands, unrandarts). |
| `gui/` | **1,038** | Crisp spell, skill, ability, mutation, and command icons. |
| `effect/` | **533** | Directional bolts, beams, clouds, explosions, melee/spell VFX. |
| `misc/` | **345** | At-a-glance **tactical overlays** (`sleeping`, `unaware`, `fleeing`, `confused`, `blind`, `hasted`, `slowed`, `friendly/pet`, `summoned`, `poison`, cursors, water/lava edge masks). |

### C. Modern DCSS (0.26–0.35.0, through Dec 2026) → FrogComposband: Port vs. Adapt vs. Reject

- **PORT DIRECTLY (Pure Wins):**
  1. **Zero generic hunger/food clocks (0.26)** — delete calorie busywork while keeping Vampire Blood / Jelly item-eating fun.
  2. **Zero random elemental pack destruction** — resistances stay lethal for HP/status survival without deleting carried spellbooks/potions.
  3. **Ergonomic traversal & search (`o` Auto-Explore, `G` Fast-Travel, category-first `^F` Global Stash Search [0.35])** — zero tedious walking or hunting through Home/Museum/shops.
  4. **Radical `xv`-style tactical clarity (0.29–0.35)** — hover/inspect shows exact max melee/breath/spell/aura/acid-splash/poison damage vs. your current resists, resistance `%` right on HUD/sheet (0.34 `show_resist_percent`), spell-fail stat/level targets & in-game ego lookup (`?/` [0.35]), AoE/status targeting previews with affect `%` (0.34), vulnerability-aware monster highlighting & all-uniques `--More--` (0.34), red HUD tint on debuffed stats/AC, and direction-fled indicators (0.34).
  5. **DCSS-hybrid single-step ID (0.27+)** — gear & devices auto-ID on pickup/wield; consumables keep fun flavor discovery via ID-by-use or single-step Identify; zero `*Identify*` tier and zero score penalties; dropping a consumable offers/sets ignore (0.34).
  6. **Toggleable/sustained utility & form buffs (0.31 Talisman lesson) + smart status-clearing auto-rest (0.34)** — stop re-casting routine 30-turn buffs and rest cleanly through negative statuses.
  7. **Layered 32×32 visuals (pulling fresh 0.35.0 CC0 randart paperdolls, mutation icons, spectral monsters & electric VFX!) + smarter pet AI/recall & neutral-attack guardrails (0.32/0.35) + no-flash/no-screenshake accessibility (0.35)**.
  8. **0.35.0 Invisible-Monster Tracking & QoL Gems:** Unambiguous ghost marker on last-bumped invisible enemy tile + nearby unseen-hostile tracking in Monster List (keeps `See Invisible` vital without blind-swing frustration), full-stack Fetch/Telekinesis (pull entire tile stacks at once), and optional Unicode glyphs in `SDL2_ttf` ASCII mode.
- **ADAPT CAREFULLY (Fit FCPB's Maximalist Sandbox):**
  - *4-Tab Separate Inventory / Evocables (0.34):* Pairs naturally with our Wands/Staves/Rods unification—consider dedicated non-competing tabs/pouches (Gear vs. Consumables vs. Evocable Devices vs. Spell Folio) with consistent default letters per item type.
  - *Spellbooks vs. Parchments (0.27/0.34):* Keep FCPB's iconic multi-spell realm books as exciting treasure (optionally absorbing read books into a non-destructible Spell Folio rather than replacing them with single-spell parchments).
  - *Ammunition (0.29):* Preserve Archer/Sniper ego/brand/slay ammo crafting while considering infinite baseline ammo.
  - *Curses (0.27), Doom/Banes (0.34), Xom Chaos Blessings & Penance Guardrails (0.35):* Keep iconic heavy/Ty curses, permanent mutations, and Chaos Patrons, while adding UI confirmation guardrails against accidental virtue/patron penance, removing zero-counterplay trap paralysis (0.35), evolving Chaos Patrons toward exploration-paced playful Chaos Blessings (0.35 Xom lesson), and adding *Purified Mutation* rewards (single guaranteed good mutation, 0.35 Gulch lesson) for rewardless dungeons.
  - *No Zot Clock / No Blanket AoO:* Never add forced speed clocks to a 43-dungeon open sandbox; address combat cheese with FCPB-native fixes (1-turn summon-spawn cooldown, taming `DISPEL_MAGIC`).
  - *Clean-Room Kitchen-Sink Content Expansion (Post-M3):* Author original FCPB-native DCSS-inspired tactical monsters (pullers, knockback chargers, banner-bearers, **telegraphed 1-turn wind-up beams** you can sidestep!) and expand `disciple.c`/Virtues into an opt-in active-piety Patron system.
- **REJECT (Protect FrogComposband's Soul):**
  - Never prune the 74 races, 52 classes (unlike 0.35 removing Armataurs), 113 body templates, 7 towns / 43 dungeons, deep multi-resistance gear puzzles, or classic parody/meme content.

### D. Additive Gems Lifted From BcadrenCrawl (`Bcadren/crawl`) & KimchiCrawl (`kimjoy2002/crawl`)
*Filtered strictly against our **DCSS 0.35.0 anti-tedium baseline** (zero retro regressions like food/chunk/ammo/book-ID clutter). Licensing verified: both forks are GPLv2+ with unmanifested community PNGs, so **all tiles remain 100% pure upstream DCSS 0.35.0 audited CC0 `rltiles/`**, and these gems are authored cleanly as CrawlBand-native mechanics/UX/content:*

- **M1–M2 Core Ergonomics & Balance Upgrades:**
  - **Zero-turn pet/ally orders + no friendly fire through key pets** *(Bcadren)* + **menu-driven ally resurrection/recall** *(Kimchi)*.
  - **Trade-off Curses (not sticky-junk taxes)** — cursed gear adds interesting trade-offs rather than locking slots until Remove Curse, paired with unified **Scroll of Bless/Brand** & unified **Scroll of Enchantment** *(Bcadren)*.
  - **Visual artifact tier coloring** — distinct colors for Fixed Lore Artifacts vs. Randarts vs. Egos in `obj_prompt`/floor lists *(Kimchi)*.
  - **Enemy summon leashing** (abjured when separated far from summoner) + **once-per-turn retaliation cap** (protects fast multi-blow/dual-wield builds from aura/acid-splash meltdowns) *(Bcadren)*.
  - **2H Weapon bonus randart/ego property slots** (solves Angband's classic 2H vs. 1H+Shield flag-slot deficit in the 18-resist endgame!) + **`Dualswap (")`** *(Bcadren)*.
  - **Auto-routing Utility Pouch / Consumables Bag** *(Kimchi, harmonizing with DCSS 0.34's 4-tab inventory)*.
- **M2–M3 Synergy With Device Unification & SDL2 Visuals:**
  - **Branded Caster Wizardstaves** (*Warped* smite-beams, *Flayed* resist-strip, *Shielded*, *Energetic*) *(Bcadren)* — pairs naturally with unifying pack Wands/Staves/Rods into `TV_DEVICE` (`v` Evoke).
  - **Translucent water showing floors beneath + rich status overlays** (`distracted`, `dazed`, `mute`, poison-stack intensity, door-sealing rune) *(Bcadren + Kimchi)*.
- **M4+ CrawlBand Kitchen-Sink Content Pack Showstoppers (Clean-Room Native):**
  - **Multi-Piece Artifact Sets (`Golem Armour` model)** — 5–8 iconic 2-to-4-piece sets across the 43 dungeons unlocking active set bonuses/transformations *(Kimchi)*.
  - **Elemental Immunity Shredding (`Viper's Fang` / Venom-Vulnerability)** — lets dedicated poison/elemental builds strip 1 tier of immunity per hit instead of hitting dead-end endgame walls *(Kimchi)*.
  - **Deployable Cover (`Bunker` Shield Ego) + Dynamic Terrain (`Ice/Obsidian Bridges`, `Will of Earth`)** *(Bcadren + Kimchi)*.
  - **Temporary Slot-Suppression Threat (`Interdimensional Grape` aura)** — tense tactical gear-pressure encounters without permanent item destruction *(Kimchi)*.
  - **Wild Archetypes & Gear:** Engraved Auto-Cast / Heat-Gauge Construct *(Kimchi)*, Upgradable Signature Prototype Device (late-game gold sink!) *(Kimchi)*, Spellblade Volatility-Vented-by-Melee & `Elemental Weapon` *(Kimchi)*, Clawed Gauntlets (UC brands) + Ricochet Slings / Mangonels + Blunt Knockback-Bowling *(Bcadren + Kimchi)*, Wall-Melding Stealth *(Kimchi)*, Rideable Summoned Mounts + Facet Abominations + Noble Bazaar Start *(Bcadren)*, and Refraction/Ricochet Projectile Patron (`Imus Thea` model) *(Kimchi)*.

---

## 2. FroxComposband (`d6de564d`) Base Integration & Deduplication

Auditing `Gliktch/froxcomposband` revealed it is a **clean linear descendant of `sulkasormi/frogcomposband`** (323 commits ahead, 0 conflicts). Fast-forwarding our working branch onto `d6de564d` saves **2–3 months** of duplicate bugfix and CI engineering:

| Area | Inherit Directly from Frox (`d6de564d`) | Fix or Upgrade on Top of Frox |
|---|---|---|
| **Stability & Bugs** | 94 bugfixes + 6 exploit fixes, LF line-ending normalization, `ncursesw6-config`, warning hardening, GitHub Actions CI + Linux/Win/macOS builds. | **Still unfixed in Frox (fix Day 1 in M0):** non-atomic `savefile.c:73` (`fd_kill` before write) + ignored `EOF` (`:128`), unsafe `SIGSEGV` panic-save (`files.c:3968-4139`), `-O0` (`src/Makefile`), `system()` sound shells (`main-gcu.c:973`/`main-x11.c:2638`), unescaped HTML dumps (`py_info.c:2713`), `r_poss.c:869`, `monfear.txt:40-41`, missing `COPYING`. |
| **World Map & Travel** | Look-only world map + ambush gating (`5d3dd65f`) + `(j)`ourney travel. | Layer `DUNGEON_DISCOVERED` (`0x0004`, v7 save-safe) + 1-key Safe Fast-Travel (`G`) to any visited town or discovered dungeon + `d_info.txt` `H:`/`R:` metadata. |
| **Search & Lists** | Unified `i/e/I` + Floor tab, live `PW_MONSTER_LIST`/`PW_OBJECT_LIST` refreshes, `F3`/`^F` in-doc search. | Keep `^F` inside docs; add Global Stash Search (Pack/Equip/Floor/Home/Museum/Visited Shops) on map `^F`. |
| **Autopick & Pets** | Revamped Mogaminator defaults, `(y)`eet unwanted floor items, full pet overhaul, auto-retry activations. | Add one-key ignore/autopick rule appending directly from `obj_prompt` & `]`. |
| **Scoring & Protection** | `easy_damage` percentage split, Inventory Protection buffs. | Remove remaining `easy_damage`/`easy_id` score penalties (`files.c:2941,3050`, `py_info.c:2682`); supersede Inv. Prot. by disabling `inven_damage()` and repurposing to **Warding**. |

---

## 3. Code-Level Gameplay, Content & UX Specs (Reconciled)

### A. Removing Generic Hunger Clocks (Preserving Fun Racial Identity)
- **Single choke point:** Add `classic_hunger` birth option (default `FALSE`) and `py_uses_hunger()` returning `classic_hunger || py_is_vampire()`. When `FALSE`, skip digestion/fainting/starvation in `dungeon.c:3318-3385`, pin `p_ptr->food = PY_FOOD_FULL - 1`, and hide the hunger bar.
- **Racial identity preserved:**
  - **Vampires:** Keep `p_ptr->food` as a red **Blood Thirst** bar (bonus regen/power when fed, soft non-lethal floor at `PY_FOOD_WEAK` — no faint-paralysis deaths).
  - **Jellies / Snotlings / Artifact Mushrooms:** Keep item-eating XP/evolution (`r_jelly.c`) and mushroom bonuses intact.
  - **Ents / Androids / `RACE_EATS_DEVICES`:** Convert forced fuel upkeep into optional tactical HP/SP recovery powers.
- **Content & flag repurposing (zero broken saves/artifacts):**
  - **Keep & elevate:** All 8 beneficial mushrooms, hazard mushrooms, `Elvish Waybread` (cure poison + `4d8` heal + brief regen), and `Ambrosia` (strong heal + full restore).
  - **Retire from spawns/shops (keep inert `k_info.txt` IDs):** `Ration of Food`, `Slime Mold`, `Hard Biscuit`, `Venison`, `Ale`, `Wine`, `Scroll of Satisfy Hunger`.
  - **Town Inns (`BACT_FOOD`):** Become *"Rest & Refresh (restore HP/SP/status + hear a rumor)"*.
  - **`OF_SLOW_DIGEST` (36 artifacts, 2 egos, Weaponsmith/Ring/Sword/Armor essences):** Repurpose globally as **Metabolic Efficiency (`+25%` passive HP/SP regen + reduced sustained-buff upkeep)**; `OFC_FAST_DIGEST` becomes `-25%` regen; gate `MUT_WAYBREAD_INTO` to `classic_hunger`.

### B. Removing Random Elemental Inventory Destruction
- **Single funnel:** Add `classic_item_destruction` (default `FALSE`); early-return `0` in `inven_damage()` (`spells3.c`), silencing all 30 carried-item destruction calls across `gf.c`, `cmd1.c`, and `karrot.c` (replace Karrot's 4 backlash calls with non-destructive patron wrath).
- **What stays meaningful:** `OF_IGNORE_*` still protects uncollected floor loot (`project_o`) and armor acid corrosion (`minus_ac`); monster theft stays interactive (guard thieves against stealing + `TELE_SELF` on the exact same tick); `RBE_UN_POWER` only drains regenerating device SP; disenchantment stays a recoverable resist incentive.
- **Repurposed items:**
  - `Scroll of Inventory Protection` / `tim_inven_prot` → **`Scroll of Warding`** (`-10%` elemental damage + temporary immunity to armor corrosion, disenchantment, and drain-charges).
  - `Ego [266] of Protection` (Quiver, Icky Cave reward) → **Conservation Quiver** (halved ammo breakage + floor-AOE protection + bonus quiver capacity).
  - `Ego [250] of Resistance` (Device) → Drain-charge immunity + reduced fail rate.

### C. DCSS-Hybrid Single-Step ID (Zero Score Penalties)
- Delete all score penalties on `easy_id` (`files.c:2941`) and `easy_damage` (`files.c:3050`, `py_info.c:2682`, also fixing the `<6.5M` winner inflation bug).
- **Default (`easy_id = TRUE`, `auto_id_gear = TRUE`):** `obj_identify()` always performs full single-step ID (zero `*Identify*` tier); **gear & devices auto-identify on pickup/wield**; **consumables retain fun DCSS flavor discovery** (auto-ID permanently on first use or via 1-step Identify). Optional `auto_id_all` toggle auto-IDs consumables too.
- **Buff ID-focused classes instead of nerfing them:** Archaeologist (`arky.c`) and Tourist (`tourist.c`) get **Remote Level-Wide Appraise / Vault & Loot Survey**; Sorcery/Craft/Arcane `*Identify*` slots become **Detect Curses/Enchantment / Probe Monster / Reveal Vaults**.

### D. Safe 7-Town / 43-Dungeon Fast-Travel & Parody Toggle
- **Safe Fast-Travel (`G`):** Reuse existing `town_visited()` and add `DUNGEON_DISCOVERED = 0x0004` to existing v7-saved `dungeon_flags[max_d_idx]` (auto-backfilled for `max_dlv[i] > 0`). Usable on surface/town with no awake hostiles in LOS; reuses `wild.c:1553-1600` + `no_encounters_hack = TRUE` to drop the player safely at any visited town gate or discovered dungeon entrance with pets intact. Undiscovered wilderness remains explorable and dangerous; `BACT_TELE_TOWN` becomes a **Cartographer** selling dungeon-location hints.
- **Parody/Meme Toggle (`classic_parody_content`, Default `ON`):** Expose `$PARODY` in `init1.c`; when toggled OFF, `q_microsoft.txt` (`K:86`), `q_apina.txt` (`K:83`), and `Hideout` (`SUBSTITUTE_40` Man cave) fall back natively to their existing straight-fantasy substitutes, 11 tagged Tier-1 meme uniques (`F:PARODY`) set `max_num = 0`, and `timefun.txt`/`silly.txt` fall back to `timenorm.txt`. Zero quest/monster ID shifts, zero save breakage.

### E. Simplifying Wands, Staves & Rods Without Losing Flavor (`devices.c`)
Auditing `src/devices.c` reveals why the 3-way split feels redundant today: PosChengband already moved all three onto the exact same SP-regenerating pool (`xtra3`/`xtra4`/`xtra5`), leaving **Wands (`TV_WAND`, 39 effects) and Staves (`TV_STAFF`, 47 effects) mechanically identical** (same max SP, same 1%/100t regen, same drain/refill). Rods (`TV_ROD`, 35 effects) differ only by half SP + 10× recharge speed—and introduce all **8 exact duplicates** plus **~20 functional near-duplicates** across the 121 table entries.
- **Staged Simplification Plan (Best of Both Worlds):**
  - **M1 Quick Win (Option A, v7-compatible):** Add a single unified **`v` (Evoke)** command listing all carried devices in one `obj_prompt` menu (keeping `a`/`u`/`z` as optional shortcuts) and prune the 8 exact Rod duplicates.
  - **M2/M3 Full Overhaul (Option C — Recommended):** Unify into one **`TV_DEVICE`** type with a single pruned **~75–80 effect table** where each effect declares its own `(category: OFFENSIVE | UTILITY, max_sp_mult, regen_rate, weight, flavor_noun)`. Offensive targeted items still generate with **Wand** flavor & tiles (*Wand of Rockets*), heavy rituals as **Staves** (*Staff of Destruction*), and rapid-recharge tools as **Rods** (*Rod of Recall*)—preserving 100% of Angband flavor while eliminating redundant duplicates, unifying Magic-Eater + Autopick, and sharpening Devicemaster into clean specialties (`Offensive Devices`, `Utility Devices`, `Potions`, `Scrolls`). *(Alternative Option B: collapse 3 → 2 types: Wands for high-capacity burst, Rods for rapid-recharge utility.)*

### F. High-Impact DCSS Ergonomics & Endgame Fairness
- **`o` Auto-Explore:** Multi-source frontier BFS (`TRAVEL_MODE_EXPLORE`) reusing `cmd2.c`'s `travel_flow()` Dijkstra engine, stopping on hostiles, unseen items, stairs, vaults, traps, or low HP (with optional auto-rest before moving).
- **Simulated Equipment Comparison Delta (`obj_info.c`):** Guard `calc_bonuses()` with `_simulating_bonuses = TRUE`, snapshot & temporarily swap any inspected identified wearable into its target slot (`Tab` to cycle dual slots), and print exact DPS, blows, AC, speed, stat, spell-fail, and resistance diffs (red warning when losing a covered resist or Free Action/See Invisible).
- **Taming Endgame Unfairness:**
  - `DISPEL_MAGIC`: Saving throw + strips at most 1–2 combat buffs and halves remaining durations (floored at 3 turns) + 15-turn dispel cooldown.
  - **1-turn summon-spawn cooldown:** Monster-summoned spawns get `MFLAG_NICE` + full energy delay (1 full reaction turn), and summoned Cyberdemons/Uniques cannot chain-summon further Cyberdemons/Uniques.
  - **Sustained utility buffs:** `u32b sustained_buffs` reserves flat max SP (`1.5×` cast cost) for routine buffs (Oppose Elements, Heroism, Shield, ESP, See Invisible, Levitation) instead of 30-turn recast spam.
  - **Danger & Death Clarity:** Repeat-hit `hitpoint_warn` + `>35%` burst warning, lethal-monster `force_more` on sighting threats whose max burst `>= 75%` current HP, ToME4/DCSS-style **Post-Death Damage Recap**, and `no_selling = TRUE` default (using existing `object2.c` 6.05×→1.55× gold curve).
- **Collision-Free Keysets (CI-Verified):**
  - *Modern (DCSS) Default:* `o` Auto-Explore, `G` Fast-Travel, `^F` Stash Search, `K` Gain Spells (Modern only), `+`/bump explicit Open, leaving `^O` (Object List), `^I` (Toggle panes), `^E` (Macros) untouched and avoiding `^K` (Original suicide!).
  - *Classic / Roguelike Presets:* Keep legacy `o`/`G`/`^F` and all Roguelike movement/alter keys (`j`, `K`, `^B`, `^L`, `P`) collision-free, verified automatically in CI.

---

## 4. Modern Desktop SDL2 Client & 5-Layer Tile Architecture

### Clean Split-Viewport Architecture (Zero Engine Rewrite)
Rather than patching broken SDL 1.2 `main-sdl.c` (4,049 LOC) or mangling `z-term`'s 2-byte `(byte a, char c)` cells to carry 5 sprite layers, we build a lean, fresh **`src/main-sdl2.c` (~1.5k–2k LOC)** built with `CMakeLists.txt` (`SDL2` + `SDL2_ttf` + `libpng`/`stb_image`, `ALLOW_XTRA_COLOURS=1`, keeping `main-gcu.c` building for CLI/headless testing):

1. **Text Panes, Menus, `z-doc` & Crisp ASCII Mode:** Render through `z-term` (widened to `u16b` grid dims) onto an `SDL_Renderer` + `SDL2_ttf` HiDPI GPU glyph atlas (`SDL_WINDOW_ALLOW_HIGHDPI`, live `Ctrl+/-` zoom, `F11` fullscreen, 32-color palette).
2. **Default 5-Pane Docked 16:9 Workstation (Zero Env Vars / CLI Flags):**
   - **Main Viewport** (centered map; ASCII or 32×32 CC0 tiles — never overlapped by the message log!)
   - **Right Top:** Wide Compact HUD (HP/SP bars, decimal stats, speed multiplier, priority-pinned red/orange debuffs, 3-row 18-resistance icon grid)
   - **Right Mid:** Live Monster List (awake/LOS first, threat coloring, HP bars)
   - **Right Bottom:** Context Tabs (`Objects` / `Equip` / `Recall` / `Spells`)
   - **Bottom Left:** Scrolling color-coded Message Log (5,000-line history, wheel-scrollable)
   - Draggable splitters saved to `sdl2-layout.ini`.
3. **5-Layer DCSS CC0 32×32 Tile Bridge (`src/ui-tile-query.h/.c`, ~250 LOC):**
   - When Tile Mode is active and `map_viewport_active()` (`character_dungeon && screen_depth == 0`), `main-sdl2.c` queries a single pure read-only `map_tile_query(cave_y, cave_x, &tile_cell_t)` to composite:
     1. Branch-themed `dngn/` terrain + dimmed fog-of-war + water/lava edge masks
     2. Features (traps/altars/webs) + floor items (`+` stack badge)
     3. Monster `mon/` sprite (with elemental tint) or humanoid `player/` 6-layer paperdoll
     4. Corner `misc/icons/` status badges (sleeping, pet, summoned, hasted, confused, poisoned, etc.) + threat-tier border ring + 2px wounded monster HP bar
     5. Transient `effect/` projectile VFX + hover path/AoE preview + pixel minimap
   - **3-Layer 100% Coverage Guarantee:** Symbolic `tiles-dcss32.prf` + deterministic `(d_char + flag + tint)` archetype fallback + CI validator asserting **0% unmapped monsters/objects**.
4. **Optional Keyboard + Mouse Hybrid:** Lightweight `term_event_t` queue (`EVT_KEY`, `EVT_MOUSE_CLICK`, `EVT_MOUSE_WHEEL`, `EVT_RESIZE`) alongside backwards-compatible `Term_inkey()`, plus GPU-composited floating hover tooltips via read-only `ui_hover_inspect()` (monster speed/HP/max-breath vs. your resists, item tags, terrain effects) that auto-dismiss on any keypress.

---

## 5. Master Execution Plan (Milestones M0–M6)

```mermaid
flowchart LR
    M0["M0: Frox Base, Safety & CMake\n(DONE)"] --> M1["M1: HiDPI SDL2 + Core DCSS\n(DONE)"]
    M1 --> M2["M2: Ergonomics, Gear Diff & Devices\n(DONE)"]
    M2 --> M3["M3: DCSS 0.35 CC0 Tiles + Mouse\n(DONE)"]
    M3 --> M4["M4: Packaging & Kitchen-Sink Pack"]
    M4 --> M5["M5: Docs, Launch Kit & crawlband.org"]
    M5 --> M6["M6: Web-Playable CrawlBand (WASM/Vultr)"]
```

| Milestone | Key Deliverables | #1 Risk & Mitigation | Playable Outcome |
|---|---|---|---|
| **M0** *(DONE)*<br>**Base, Safety & Build Spine** | Fast-forward branch `crawlband` onto Frox `d6de564d`; apply **CrawlBand** branding & `COPYING`; land atomic save writes (`savefile.c`), safe `sigaction` (`files.c`), remove `-O0` & `system()` sound shells, HTML-escape dumps, remove `easy_damage`/`easy_id` score penalties, fix confirmed bugs (`dungeon.c`, `personality.c`, `r_poss.c`, `monfear.txt`); add `CMakeLists.txt` (`ALLOW_XTRA_COLOURS=1`, `main-gcu.c` + compiling `main-sdl2.c` skeleton) + `scripts/validate_data.py` CI validator. | Frox save/branding drift.<br>*Mitigation:* GCC/Clang/ASan/UBSan builds + validator + v7 save load test. | Clean CMake build on GCC/Clang; playable GCU + SDL2 stub binary with atomic saves & passing data validator. |
| **M1** *(DONE)*<br>**HiDPI SDL2 Text Workstation + Core DCSS & Fork Foundations** | Playable HiDPI `main-sdl2.c` (`SDL2_ttf` GPU glyph atlas, 32 colors, 5-pane docked layout, `u16b` grids, dynamic resize, `Ctrl+/-` zoom, `sdl2-layout.ini`). In parallel: remove generic hunger (preserve Vampire/Jelly, `OF_SLOW_DIGEST`→Metabolic Efficiency), disable `inven_damage()` (+ `Scroll of Warding`), DCSS-hybrid single-step ID, Safe Fast-Travel (`DUNGEON_DISCOVERED` + Frox map), `no_selling=TRUE`, `classic_parody_content=TRUE`, **Option A unified Evoke** (+ drop 8 Rod dupes), **zero-turn pet orders & no friendly fire through key pets** *(Bcadren)*, **visual artifact tier coloring** *(Kimchi)*, and **resistance `%` on HUD/sheet** *(0.34)*. | Keybinding collisions across Modern/Original/Roguelike.<br>*Mitigation:* Automated CI keymap-collision check. | Native HiDPI 5-pane SDL2 desktop game playable end-to-end with zero hunger/pack-destruction/ID friction, unified Evoke, and safe fast-travel. |
| **M2** *(DONE)*<br>**DCSS 0.35 Ergonomics, Combat Clarity & Device/Gear Polish** | `^O` Auto-Explore (`TRAVEL_MODE_EXPLORE`), category-first `^F` Global Stash Search *(0.35)*, 1-key ignore/autopick (`!`), **Simulated Equipment Comparison Delta** (`obj_info.c`), **invisible-monster `?` ghost tracking** *(0.35)*, targeting & recall burst/aura math *(0.34/0.35)*, repeat-hit `hitpoint_warn` + lethal-unique/vulnerability `force_more` + Death Recap, smart status-clearing auto-rest *(0.34)*, `DISPEL_MAGIC` partial strip, 1-turn summon-spawn cooldown + **enemy summon leashing & once-per-turn retaliation cap** *(Bcadren)*, level-gated sustained utility buffs (`P`), **Trade-off Curses + unified Enchant/Bless scrolls + `Dualswap` (`K`) + 2H bonus property slots** *(Bcadren)*, **reliable adjacent pet recall** *(Kimchi)*, **Ego Glossary (`~g`)**, `no_screen_flash` *(0.35)*, device dedup + unified Magic-Eater + sharpened Devicemaster, and **6 Branded Caster Wizardstaves** *(Bcadren)*. | `equip_sim_diff()` state leaks or keymap collisions.<br>*Mitigation:* `_simulating_bonuses` deep snapshot/restore + CI `dungeon.c`/`util.c`/`pref-key.prf` validator. | Complete DCSS 0.35-grade explore, search, gear-diff, unified-device, and fair tactical combat loop in SDL2 & GCU. |
| **M3** *(DONE)*<br>**DCSS 0.35.0 CC0 32×32 Layered Tiles + Mouse Hybrid** | Reproducible `scripts/ingest_dcss_tiles.py` pulling **2,199 unique audited CC0 PNGs** from `crawl/crawl@0.35.0` (1.27 MiB across 5 RGBA atlases, strictly excluding all 112 `TILES_UNDER_UNKNOWN_LICENSE.md` files); `lib/pref/tiles-dcss32.prf` with **100% coverage** (`R:1394`, `K:536`, `F:188`, `P:74`, `B:43`) enforced by CI Check 7; `map_tile_query()` 5-layer SDL2 GPU renderer (`libpng`, branch palettes, **translucent water**, modular paperdoll, 24 status/FX badges, threat rings, 2px HP bars, clean `Term->map_overlay` menu gating) + `F10` instant ASCII↔Tiles toggle + GPU hover tooltips + click-to-travel & right-click inspect. | Modal UI overlapping tile viewport.<br>*Mitigation:* Deterministic `Term->map_overlay` tracking + `inkey_flag` hover gating verified under ASan/UBSan. | Modern 32×32 CC0 tile desktop play with 100% coverage, hover threat tooltips, click-to-travel, and instant `F10` ASCII↔Tiles toggle. |
| **M4**<br>**Packaging, Polish & CrawlBand Kitchen-Sink Content Pack** | Cross-platform CMake+SDL2 GitHub Actions CI & Releases (Linux AppImage/`.deb`, Win64 zip + bundled SDL2/TTF/OFL font, macOS `arm64`+`x86_64` `.dmg`), birth-screen synergy badges, `d_info.txt` `H:`/`R:` metadata, and **clean-room CrawlBand-native Kitchen-Sink Content Pack**: **Multi-Piece Artifact Sets** *(Kimchi)*, **Elemental Immunity Shredding** *(Kimchi)*, **Deployable `Bunker` Shields & Ice/Obsidian/Earth terrain bridges** *(Bcadren+Kimchi)*, **Temporary Slot-Suppression monsters & telegraphed 1-turn wind-up beams**, **Engraved Auto-Cast Construct / Upgradable Prototype Device / Spellblade rhythm / Clawed Gauntlets / Ricochet Slings / Rideable Mounts / Noble Bazaar Start / Refraction Patron & Xom-inspired Chaos Blessings** *(Bcadren + Kimchi + 0.35)*. | Cross-platform font/asset paths & scope creep.<br>*Mitigation:* Ship packaging first, then land content pack in modular PRs validated by `scripts/validate_data.py`. | One-click Linux/Windows/macOS CrawlBand releases plus a signature kitchen-sink content expansion. |
| **M5**<br>**Flagship Documentation Suite, Announcement Kit & `crawlband.org`** | Intentional docs suite (`docs/`): (1) *What Is CrawlBand & Provenance* (Angband→FCPB→Frox + DCSS 0.35/Bcadren/Kimchi + license clarity), (2) *Modern Tutorial & First 30 Minutes Guide*, (3) *Organized Change List & Source Attribution*, (4) *Community Launch Kit* (`r/roguelikes` / forums post + curated high-res ASCII & 32×32 Tile screenshots). Build & deploy the super-comprehensive **`crawlband.org`** site: modern dungeon-crawler design with references & easter eggs, interactive ASCII↔Tiles hero, searchable docs, GitHub Release downloads, AND an **auto-generated Compendium / Catalog** (dedicated filterable, searchable pages with curated commentary, **spoiler warnings/toggles**, and live 32×32 CC0 sprites for all **Weapons, Armor, Items/Devices, Fixed Artifacts & Artifact Sets, Egos, Monsters/Uniques, Races, Classes, and 43 Dungeons**, built directly from `lib/edit/` so it never drifts!), deployed via Cloudflare + your Vultr VPC (`StLukeLifeTeen` Docker + `cloudflared` or Cloudflare Pages). | Docs/catalog drifting from live game data or overwhelming new players with spoilers.<br>*Mitigation:* Auto-generate catalog JSON/pages directly from `lib/edit/` + `tiles-dcss32.prf` with clean Spoiler Shields enabled by default. | Live **`https://crawlband.org`** comprehensive site + Compendium/Catalog, polished player docs, and ready-to-post Reddit/community launch kit. |
| **M6**<br>**Web-Playable CrawlBand at `crawlband.org`** | Compile CrawlBand's clean C99 + `main-sdl2.c` + 1.27 MiB CC0 PNG atlases to **Emscripten/WebAssembly** (`SDL2` + `SDL2_ttf` + `libpng` + IndexedDB atomic saves) for instant zero-install play right at `https://crawlband.org/play`, with optional Vultr-hosted character-dump viewer / ladder vault! | Blocking `inkey()` loop inside browser event loop.<br>*Mitigation:* Emscripten Asyncify (`-sASYNCIFY`) cleanly yields `Term_xtra_sdl2` event wait to the browser RAF loop without rewriting the C engine! | Play full HiDPI 32×32 CC0 CrawlBand directly in any browser at `crawlband.org`. |
