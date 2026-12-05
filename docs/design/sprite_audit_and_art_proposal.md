# CrawlBand Visual Audit & Sprite Polish Proposal

> [!IMPORTANT]
> **Art-Direction Philosophy — Taste, Restraint & Aesthetic Unity**:
> 1. **Preserve what already works.** Most of our 2,199 bundled DCSS 0.35.0 CC0 tiles are crisp, atmospheric, and faithful. We should *never* churn sprites that already read cleanly.
> 2. **Remap first (Tier 1), draw second (Tier 2).** Nearly 90% of the visual bugs in CrawlBand today are **mapping, subdir-lookup, and rendering bugs** — not missing art. Fixing those with already-bundled audited CC0 tiles solves hundreds of mismatches overnight while keeping 100% stylistic cohesion.
> 3. **Be selective on bespoke art (Tier 2).** Only commission new 32×32 sprites where an iconic, player-facing, or unmistakable entity truly has **no faithful match** in DCSS 0.35.0 CC0 — and enforce strict visual unity with DCSS's 32×32 pixel-art aesthetic so every custom tile blends seamlessly beside existing CC0 tiles.

*Scope: Read-only audit across all **2,812 CrawlBand entities** (both **in-game SDL2** and **`crawlband.org` Catalog**). Zero repo files modified. Every Tier 1 tile path below is verified verbatim against `lib/xtra/dcss32/tiles_index.txt` (`2,199` audited CC0 tiles, `0` excluded-license tiles) and visually inspected at 2× nearest-neighbor scale.*

---

## 1. Executive Summary & Category Scorecard

| Entity Category | Total | Flagged / Fallback | Distinct Sprites Used | Bundled Pool | Core Finding |
| --- | ---: | ---: | ---: | ---: | --- |
| **Races** (47 Std + 27 Monster) | 74 | 19 (25.7%) | 48 | 35 `player/` + `mon/` | 4 Monster Races (`Beholder`, `Hydra`, `Death-Sword`, `Mimic`) → naked `player/race_human`; `Shadow-Fairy` & `Doppelganger` → invisible floor drop-shadow; in-game paperdoll blits human gear onto `mon/*` races |
| **Classes** | 52 | 52 (100%) | 0 | — | No `sprite` field in `site/data/builds.json` (Catalog renders bare text / `@`) |
| **Monsters** (`r_info.txt`) | 1,404 | 882 (62.8%) | 264 | 1,125 `mon/` | `humanoids_human` (`158×`), `animals_komodo_dragon` (`42×`), `humanoids_fire_giant` (`42×`, 33 gods + Morgoth), `deep_elf_annihilator` (`34×`, hobbits!), `giant_cockroach` (`29×`, giant spiders/octopuses/rats!), `animals_adder` (`22×`, griffons/owlbears/Anubis), `panlord_*` severed heads & wooden mannequins (`17×`) |
| **Artifacts & M4 Sets** (`a_info.txt`) | 405 (4 Sets / 13 pcs) | 405 (100%) | 54 | 886 `item/` | No `A:<art_id>` override in `tiles-dcss32.prf` or `sdl2-tiles.c`; **24 non-amulet artifacts** (incl. *Golem Gauntlets 'Piston Fist'*, *Gun 'Crimson'*, *Hand of Vecna*) → `item/amulet_amethyst` |
| **Weapons** (`k_info.txt`) | 112 | 70 (62.5%) | 27 | 174 `item/weapon_` | **18 weapons** (all Arrows, Bolts, Shot, Guns, Yumis, Harps, Flutes) → `item/amulet_amethyst` |
| **Armor** (`k_info.txt`) | 94 | 40 (42.6%) | 22 | 191 `item/armour_` | **8 pieces** (all Gauntlets, Caestus, Jingasa, Kabuto, Mirror) → `item/amulet_amethyst`; `Dragon Helm` & `Dragon Wings` → dragon chestplate; all 14+ DSMs share `acid_dragon_armour_art` |
| **Items & Devices** (`k_info.txt`) | 271 | 213 (78.6%) | 41 | 521 other `item/` | 68 Spellbooks → `book_bookmark`; 46 Potions → `potion_black`; 41 Scrolls → `scroll_i_acquirement` (treasure-chest icon!); 20 Mushrooms → `food_fruit` (apples/pears) |
| **Egos** (`e_info.txt`) | 169 | 169 (100%) | 0 | — | No `sprite` field in `site/data/egos.json` |
| **Terrain Features** (`f_info.txt`) | 188 | 93 (49.5%) | 65 | 101 `dngn/` | `F:16 TRAP_TRAPDOOR` → closed wall door; `F:195 MIRROR` → blue-tinted golden warrior statue; `F:2 INVIS` → visible spike trap; transparent doors/trees/shops lack floor underlay in SDL2 |
| **Dungeons** (`d_info.txt`) | 43 | 31 (72.1%) | 17 pairs | 24 floors × 27 walls | 3–4× branch theme collisions while `wall_spider`, `wall_snake`, `wall_crypt`, `wall_silver`, `wall_dark`, `floor_acid`, `floor_bog`, `floor_rune`, `floor_dirt` sit unused |

---

## 2. What Already Works Well (Preserve As-Is!)

Before touching anything, here is what visual inspection confirmed is **already strong and cohesive** and should be **preserved untouched**:

- **Core Playable Races (~35 races)**: `Human`, `Demigod`, `Hobbit`, `Gnome`, `Dwarf`, `Nibelung`, `High-Elf`, `Dark-Elf`, `Wood-Elf`, `Half-Troll`, `Ogre`, `Klackon`, `Kobold`, `Draconian`, `Mindflayer`, `Imp`, `Golem`, `Skeleton`, `Zombie`, `Vampire`, `Spectre`, `Sprite`, `Centaur`, `Half-Orc`, `Einheri`, `Jelly`, `Spider`, `Dragon`, `Lich`, `Angel`, `Hound`, `Demon`, `Troll`, `Elemental`, `Monster Golem`, `Monster Vampire`, `Monster Orc`, `Mummy` all read cleanly in DCSS's house style.
- **All 10 CrawlBand M4 Tactical Monsters (`1395..1404`)**: Visually verified on `monsters_fallbacks_uniques.png` — `Rift Lancer`, `Solar Arcanist`, `Null-Weave Orb`, `Void Disruptor`, `Acid-Spore Turret`, `Venom-Shred Basilisk`, `Harpoon Marauder`, `Ironclad Charger`, `Golem Forgemaster`, and `Apex Rift Warden` all look sharp, readable, and consistent with DCSS. **Keep all 10 as-is!**
- **Core Dungeon Walls, Floors, Stairs, Doors, Shops, Water, Lava, Status Icons**: Once SDL2 draws a branch floor underlay behind alpha-transparent features, the `atlas_dngn.png` and `atlas_misc.png` tiles already give CrawlBand a classic, crisp roguelike look.
- **Existing Semantic Monster Matches (~522 monsters)**: Dragons that matched their color, Orcs, Trolls, Liches, Vampires, Spiders (non-"Giant"), Wolves, Bats, Undead, and Angels already look great.

---

## 3. Root-Cause Pipeline & Engine Bugs (9 Fixes That Solve ~85% of Mismatches)

1. **Wrong Subdir Prefixes in `map_player_race()` (`scripts/ingest_dcss_tiles.py:1071-1101`)**:
   - `pick_mon()` silently returns `"player/race_human"` on substring miss. `RACE_MON_BEHOLDER` searched `mon/aberrations_floating_eye` (bundled key: `mon/eyes_great_orb_of_eyes`), `RACE_MON_HYDRA` searched `mon/animals_hydra` (`mon/dragons_hydra1`), `RACE_MON_SWORD` searched `mon/nonliving_dancing_weapon` (`mon/nonliving_spectral_lbl`), and `RACE_MON_MIMIC` searched `mon/nonliving_mimic` (`mon/amorphous_shapeshifter`). All 4 fell back to naked `player/race_human`. `RACE_MON_CENTIPEDE` missed `mon/animals_assassin_centipede` and fell back to `mon/animals_goliath_beetle`.
2. **Flattened Subdir Keys → `item/amulet_amethyst` Leakage (`scripts/ingest_dcss_tiles.py:438-445, 777-840`)**:
   - `curate_item_atlas()` keeps only `parts[1]` (`weapon`, `armour`, etc.), flattening `ranged/`, `ammo/`, `headgear/`, `shields/`. Because `map_object()` still queried `"item/weapon_ranged_"`, `"item/ammo_"`, `"item/armour_shields_"`, `"item/armour_headgear_"`, and `"item/armour_gloves"` (actual: `item/armour_glove1`), `pick_key()` returned `item_keys_list[0]` = **`item/amulet_amethyst`** for **18 Weapons, 8 Armor pieces, and 24 non-amulet Artifacts**!
3. **`player/race_shadow` Is a Floor Drop-Shadow (`scripts/ingest_dcss_tiles.py:498-499, 1058, 1061`)**:
   - Visually verified on `atlas_player.png` (row 1, col 9): `player/base/shadow.png` is a ground drop-shadow underlay, NOT a humanoid. `Shadow-Fairy` (`P:34`) and `Doppelganger` (`P:37`) render as near-invisible black floor smudges.
4. **In-Game SDL2 Paperdoll & Layering Bugs (`src/sdl2-tiles.c:467, 813, 880-909` & `src/ui-tile-query.c:51-153`)**:
   - **Non-Humanoid Monster Race Paperdoll Bug**: `sdl2_tiles_draw_cell()` draws humanoid boots, cloaks, armor, helms, weapons, and shields on top of `mon/*` Monster Race sprites (`pref.atlas_id == 1`). **Fix**: Only composite paperdoll layers when `pref.atlas_id == 3` (humanoid `atlas_player.png` bases).
   - **Cloak Z-Order**: `player/cloak_basic` and `player/cloak_magic` are back-cloaks; blitting them *after* `pref` paints a solid cloak over an unarmored character's chest/head. **Fix**: Blit `pd_cloak` *before* `pref`.
   - **Missing Floor Underlay Behind Transparent Terrain**: `sdl2-tiles.c:813` only calls `draw_floor_underlay()` for `cell->has_trap`, water, and lava — leaving transparent DCSS trees, doors, shops, mirrors, and glyphs drawn over black void. **Fix**: Draw floor underlay for any non-wall transparent feature (`!have_flag(f_ptr->flags, FF_WALL)`).
   - **Broken Fallback Item Key**: `sdl2-tiles.c:467` looks up non-existent `"item/gold"` instead of `"item/gold_01"` (`ts.fallback_item.valid == 0`).
   - **Badge Scaling Quirks**: `misc/friendly` (`atlas_misc.png` col 7) is a full-tile 32×32 green halo (should draw full-tile, not shrunk to a corner slot), whereas `misc/stack_plus` (col 14) is already a tiny corner triangle (shrinking it to 4/9× makes it microscopic).
5. **Monster Tokenizer & Composable-Layer Leaks (`scripts/ingest_dcss_tiles.py:60-66, 404-410, 935-1012`)**:
   - `"giant"` is missing from `STOP_WORDS` → `mon/animals_giant_cockroach` steals **29 monsters** (*Giant spider*, *Giant octopus*, *Giant squid*, *Giant piranha*, *Giant rat*, *Giant wombat*).
   - `curate_mon_atlas()` packed DCSS composable Pandemonium Lord body-part pieces (`panlord_demon_head_*`, `panlord_demon_wings_*`) and wooden mannequins (`nonliving_mannequin_*`), turning **17 monsters** into severed heads, floating wings, or mannequins (*Great Cthulhu* = floating head, *Horse* = floating head, *Sparrow* = detached wings, *Hathor* = floating cow skull, *Cat* = winged-cat mannequin!).
   - Wrong `char_map` fallbacks: `'H'` → `animals_adder` (`22×`), `'e'` → `abomination_large` (`30×`), `'h'` → `deep_elf_annihilator` (`34×`), `'d'` → `komodo_dragon` (`42×`), mimics → `air_elemental` (`25×`), `'P'` → `fire_giant` (`42×` incl. 33 Pantheon Gods & Morgoth!).
6. **No Per-Artifact Override Table (`A:<art_id>:<tile_key>:<tint>`)**:
   - Adding an `A:` record to `tiles-dcss32.prf`, `obj_name1` to `tile_cell_t` (`src/ui-tile-query.c`), `art_map[512]` to `src/sdl2-tiles.c`, and `tile_maps["A"]` to `scripts/build_catalog.py` immediately lets fixed artifacts (especially all **4 M4 Artifact Sets** and famous relics) use DCSS's huge library of already-bundled `urand_*` / `spwpn_*` CC0 art!
7. **Missing Catalog Icons for Classes (`52`) & Egos (`169`) (`scripts/build_catalog.py`)**:
   - Emitting curated verified CC0 `sprite` fields for Classes in `builds.json` and Egos in `egos.json` brings visual parity across all 8 Catalog tabs.
8. **Feature Rule Order & Proxy Bugs (`scripts/ingest_dcss_tiles.py:584-627`)**:
   - `"DOOR"` is checked before `"TRAP"`, turning `F:16 TRAP_TRAPDOOR` into `dngn/door_closed` (a wall door!). `F:2 INVIS` shows a visible spike trap. `F:195 MIRROR` uses a tinted golden warrior statue (`golden_statue_1.png`).
9. **Scroll, Potion, Book & Mushroom Collisions (`scripts/ingest_dcss_tiles.py:851-881`)**:
   - `item/scroll_` picks `scroll_i_acquirement` (a treasure-chest icon!) for **41 scrolls**; `item/potion_` picks `potion_black` for **46 potions**; `item/book_` picks `book_bookmark` for **68 spellbooks**; `TV_FOOD sval < 25` hardcodes `food_fruit` (apples/pears) for all **20 mushrooms**.

---

## 4. Visual Evidence Gallery

![All 74 CrawlBand Races — Beholder (46), Hydra (48), Death-Sword (53), and Mimic (59) on naked race_human; Shadow-Fairy (34) and Doppelganger (37) on an invisible ground drop-shadow; Ring (58) as a fireball; Pumpkin (71) as a mushroom; Centipede (61) as a beetle.](./races_all.png)

![M4 Artifact Sets & High-Collision Artifacts — Golem Gauntlets 'Piston Fist' (#400), Gun 'Crimson' (#16), Railgun (#273), Black Arrow of Bard (#153), Harps, Flute, Mirror, Hand of Vecna, and Gauntlets of Thanos ALL showing item/amulet_amethyst; Golem Helm showing a leather cap; Wizardstaff showing a brown club.](./artifacts_and_sets.png)

![M4 Tactical Monsters & Fallback Uniques — all 10 M4 tactical monsters read cleanly (preserve!), while Morgoth, Zeus, Odin, Hera, Athena, Aphrodite, Hades, Kali, and Brahma ALL display bald shirtless red humanoids_fire_giant; The Unicorn of Order displays a Yak; Anubis/Seth/Ammit display green adders; a Plain Gold Ring displays an air elemental.](./monsters_fallbacks_uniques.png)

---

## 5. Tier 1 — Immediate Remaps (Verified Bundled DCSS 0.35.0 CC0 Tiles)

Every tile key below is **already bundled in `lib/xtra/dcss32/tiles_index.txt`**, 100% CC0-audited, and **visually verified** on our 2× candidate sheet (`scratch/sheets/tier1_candidates_verify.png`). Both `src/sdl2-tiles.c` and `site/js/catalog.js` resolve keys across all 5 atlases natively.

### 5A. Races & Monster Races (`scripts/ingest_dcss_tiles.py:map_player_race` → `P:` & `builds.json`)

| Race ID & Name | Group | Current Broken / Weak Tile | Verified Tier 1 CC0 Remap | Notes |
| --- | --- | --- | --- | --- |
| `P:46` **Beholder** | Monster | `player/race_human` | `mon/eyes_great_orb_of_eyes` | Immediate faithful fix (optional Tier 2 P0 iconic upgrade) |
| `P:48` **Hydra** | Monster | `player/race_human` | `mon/dragons_hydra1` | Crisp multi-headed hydra — **fully solved in Tier 1!** |
| `P:53` **Death-Sword** | Monster | `player/race_human` | `mon/nonliving_spectral_lbl` (or `mon/nonliving_rending_blade`) | Crisp glowing animated floating blade — **fully solved in Tier 1!** |
| `P:59` **Mimic** | Monster | `player/race_human` | `mon/amorphous_shapeshifter` | Good immediate bridge until Tier 2 P0 toothed chest mimic |
| `P:34` **Shadow-Fairy** | Standard | `player/race_shadow` (invisible smudge!) | `mon/nonliving_shadow_spriggan` | Dark-violet shadowy fairy — **fully solved in Tier 1!** |
| `P:37` **Doppelganger** | Standard | `player/race_shadow` (invisible smudge!) | `mon/amorphous_glowing_shapeshifter` | Luminous shifting silhouette — **fully solved in Tier 1!** |
| `P:61` **Centipede** | Monster | `mon/animals_goliath_beetle` | `mon/animals_assassin_centipede` | Long multi-legged centipede — **fully solved in Tier 1!** |
| `P:71` **Pumpkin** | Monster | `mon/fungi_plants_wandering_mushroom` | `mon/player_jack_o_lantern` | Literal carved jack-o'-lantern already bundled — **fully solved in Tier 1!** |
| `P:58` **Ring** | Monster | `mon/nonliving_orb_of_fire` | `item/ring_gold` | Immediate fix; Tier 2 P0 adds floating sentient-aura variant |
| `P:66` **Filthy Rag** | Monster | `mon/nonliving_iron_golem` | `item/armour_urand_ratskin_cloak` | Immediate fix (do *not* use `mon/nonliving_armour_echo` — visually floating pants!); Tier 2 P0 adds animated rag |
| `P:42` **Xorn** | Monster | `mon/aberrations_abomination_large` | `mon/nonliving_nargun` | Rocky earth creature bridge until Tier 2 P0 tri-radial Xorn |
| `P:45` **Giant** | Monster | `mon/humanoids_fire_giant` | `mon/humanoids_stone_giant` | Classic towering giant — **fully solved in Tier 1!** |
| `P:30` **Ent** | Standard | `player/race_vine` | `mon/fungi_plants_treant` | Walking ancient leafy tree — **fully solved in Tier 1!** |
| `P:31` **Archon** | Standard | `player/race_tengu` (bird-man!) | `mon/holy_seraph` (or `mon/holy_daeva`) | Winged armored celestial — **fully solved in Tier 1!** |
| `P:14` **Cyclops** | Standard | `player/race_ogre` | `mon/humanoids_cyclops` | Distinct one-eyed cyclops — **fully solved in Tier 1!** |
| `P:13` **Half-Titan** | Standard | `player/race_demigod` | `mon/humanoids_titan` | Lightning-wielding titan — **fully solved in Tier 1!** |
| `P:12` **Half-Giant** | Standard | `player/race_ogre` | `mon/humanoids_stone_giant` | Distinct giant silhouette — **fully solved in Tier 1!** |
| `P:32` **Balrog** | Standard | `player/race_demonspawn` | `mon/demons_balrug` | Winged fire demon — **fully solved in Tier 1!** |
| `P:69` **Beorning** | Standard | `player/race_minotaur` | `mon/animals_black_bear` | Northern bear form — **fully solved in Tier 1!** |
| `P:8` **Amberite** | Standard | `player/race_demigod` | `mon/humanoids_demigod` | Regally cloaked noble demigod — **fully solved in Tier 1!** |
| `P:6` **Snotling** | Standard | `player/race_orc` | `mon/humanoids_goblin` | Smaller wiry greenskin — **fully solved in Tier 1!** |
| `P:15` **Yeek** | Standard | `player/race_gnoll` | `mon/humanoids_boggart` | Small pathetic hunched creature — **fully solved in Tier 1!** |

*(In-game SDL2: gate humanoid paperdoll blits on `pref.atlas_id == 3` in `src/sdl2-tiles.c:896` so `mon/*` races render cleanly with zero floating human armor clipping.)*

---

### 5B. Classes (`52`) & Egos (`169`) in `crawlband.org` Catalog (`scripts/build_catalog.py`)

Emit a curated `sprite` field for all 52 Classes in `site/data/builds.json` and 169 Egos in `site/data/egos.json` using native DCSS equipment/magic/icon tiles:
- **Martial & Stealth**: `Warrior`=`item/weapon_long_sword1`, `Berserker`=`item/weapon_battle_axe1`, `Paladin`=`item/weapon_blessed_blade`, `Cavalry`=`item/weapon_urand_force_lance`, `Duelist`=`item/weapon_rapier1`, `Samurai`=`item/weapon_urand_katana`, `Weaponmaster`=`item/weapon_greatsword1`, `Weaponsmith`=`item/weapon_hammer1`, `Mauler`=`item/weapon_giant_spiked_club`, `Blood-Knight`=`item/weapon_urand_bloodbane`, `Chaos-Warrior`=`item/weapon_spwpn_sword_of_cerebov`, `Rune-Knight`=`item/rune_elven`, `Archer`=`item/weapon_longbow1`, `Ranger`=`item/armour_hat_archer`, `Sniper`=`item/weapon_arbalest1`, `Rogue`=`item/weapon_dagger`, `Ninja`=`item/armour_urand_hood_assassin`, `Scout`=`item/armour_urand_assassin`, `Archaeologist`=`item/armour_hat_explorer`.
- **Arcane, Divine & Psionic**: `Mage`=`item/armour_wizard_hat`, `High-Mage`=`item/staff_i_staff_wizardry`, `Sorcerer`=`item/book_purple`, `Necromancer`=`item/book_book_of_the_dead`, `Priest`=`item/book_white`, `Monk`=`item/armour_urand_fencer`, `Force-Trainer`=`item/orb_of_zot1`, `Mystic`=`item/staff_i_staff_energy`, `Mindcrafter`=`item/armour_orb`, `Psion`=`mon/aberrations_glowing_orange_brain`, `Mirror-Master`=`item/misc_phantom_mirror`, `Time-Lord`=`item/misc_quad`, `Warlock`=`item/weapon_spwpn_sceptre_of_asmodeus`, `Red-Mage`=`item/book_red`, `Blue-Mage`=`item/book_dark_blue`, `Gray-Mage`=`item/book_light_gray`, `Yellow-Mage`=`item/book_yellow`, `Blood-Mage`=`item/potion_i_blood`, `Rage-Mage`=`item/potion_i_berserk_rage`, `Warrior-Mage`=`item/weapon_urand_spellbinder`, `Magic-Eater`=`item/wand_i_quicksilver`, `Devicemaster`=`item/wand_i_lightning`, `Alchemist`=`item/potion_emerald`.
- **Exotic & Utility**: `Bard`=`item/misc_horn`, `Beastmaster`=`item/misc_box_of_beasts`, `Disciple`=`item/amulet_i_faith`, `Wild-Talent`=`item/weapon_i_chaos`, `Skillmaster`=`item/book_manual1`, `Tourist`=`item/misc_voucher`, `Lawyer`=`item/scroll_scroll`, `Politician`=`item/armour_urand_crown_of_vainglory`, `Ninja-Lawyer`=`item/weapon_urand_throatcutter`, `Monster`=`mon/dragons_fire_dragon`.
- **Egos (`egos.json`)**: Map slot + elemental/special theme to bundled DCSS brand/ego icons (`item/weapon_i_flaming`, `item/weapon_i_freezing`, `item/weapon_i_electrocution`, `item/weapon_i_venom`, `item/weapon_i_holy_wrath`, `item/weapon_i_vampirism`, `item/weapon_i_speed`, `item/weapon_i_chaos`, `item/weapon_i_antimagic`, `item/armour_i_resistance`, `item/armour_i_stealth`, `item/armour_i_archmagi`, `item/armour_i_flying`, `item/armour_i_protection`, etc.).

---

### 5C. M4 Artifact Sets (`398..410`) & Classic Fixed Artifacts (New `A:<art_id>` Table)

**Pipeline Addition**: Support `A:<a_idx>:<tile_key>:<tint_hex>` in `lib/pref/tiles-dcss32.prf`, `src/ui-tile-query.c`, `src/sdl2-tiles.c`, and `scripts/build_catalog.py`. With this one mechanism, **all 13 M4 Artifact Set pieces** look rich, cohesive, and 100% native to DCSS without needing custom redraws!

| Artifact ID & Name | Set | Current Sprite | Verified Tier 1 CC0 Remap | Visual Match |
| --- | --- | --- | --- | --- |
| `#398` **Golem Helm 'Aegis Core'** | Golem Mech-Panoply | `armour_elven_leather_helm` | `item/armour_helmet_art1` | Heavy riveted visor helm |
| `#399` **Golem Plate 'Iron Bastion'** | Golem Mech-Panoply | `armour_crystal_plate` | `item/armour_urand_forgewarden` | Interlocking iron/bronze colossus plate |
| `#400` **Golem Gauntlets 'Piston Fist'** | Golem Mech-Panoply | `item/amulet_amethyst` | `item/armour_urand_war` | Heavy articulated steel gauntlets |
| `#401` **Golem Greaves 'Treadplate'** | Golem Mech-Panoply | `armour_urand_seven_league_boots` | `item/armour_boots1` (`#B8C0C8`) | Heavy iron-plated boots |
| `#402` **Wizardstaff 'Astral Conduit'** | Archmage's Regalia | `item/weapon_mace1` | `item/staff_i_staff_wizardry` | Slender arcane wizardstaff |
| `#403` **Robe 'Starweave Mantle'** | Archmage's Regalia | `item/armour_robe_art1` (green) | `item/armour_urand_night` | Midnight-black silk dotted with starlight! |
| `#404` **Circlet 'Mind's Eye'** | Archmage's Regalia | `armour_urand_crown_of_vainglory` | *Keep* `item/armour_urand_crown_of_vainglory` | Gold diadem with glowing central jewel |
| `#405` **Spear 'Skybreaker'** | Olympian Aegis | `weapon_urand_crystal_spear` | `item/weapon_urand_force_lance` | Gleaming lightning-forged lance/spear |
| `#406` **Shield 'Stormwall'** | Olympian Aegis | `armour_kite_shield_dd` | `item/armour_urand_storm_queen` | Thunderhead-rimmed storm tower shield! |
| `#407` **Cloak 'Galewing'** | Olympian Aegis | `armour_urand_ratskin_cloak` | `item/armour_urand_clouds` | Billowing azure/white wind mantle! |
| `#408` **Dagger 'Nightfang'** | Shadowstalker's Kit | `item/weapon_dagger` | `item/weapon_urand_throatcutter` | Dark venomous assassin stiletto |
| `#409` **Soft Leather 'Umbral Shroud'** | Shadowstalker's Kit | `item/armour_cloak1_leather` | `item/armour_urand_thief` | Matte-black shadow stealth garb |
| `#410` **Boots 'Silent Step'** | Shadowstalker's Kit | `armour_urand_seven_league_boots` | `item/armour_urand_assassin` | Sleek dark matte-black stealth boots |

**Signature Classic Artifacts (`A:` overrides — all visually verified CC0)**:
- `#16` **Gun 'Crimson'** / `#273` **Gun 'Railgun'** → `item/weapon_hand_cannon` (`#E84A4A` / `#7CE0FF`)
- `#151` **Mirror 'Yata-no-Kagami'** → `item/misc_phantom_mirror`
- `#153` **Black Arrow of Bard**, `#270` **Cupid's Arrow**, `#391` **Brahmastra**, `#224` **Bolt of Wilhelm Tell**, `#292` **Iron Shot of David** → `item/weapon_dart_d` / `item/weapon_dart_a` / `item/weapon_sling_bullet1`
- `#54–59`, `#185`, `#320`, `#379` **Gauntlets (`Paurhach`, `Corwin`, `Thanos`, `Fingolfin`, `Jarngreipr`)** → `item/armour_urand_power_gloves` / `item/armour_urand_fencer` / `item/armour_urand_war`
- `#182` **Yumi of irresponsibility** → `item/weapon_longbow1`
- `#190` **Stormbringer** → `item/weapon_spwpn_sword_of_zonguldrok` (replaces holy `weapon_blessed_blade`!)
- `#136` **Mjollnir** → `item/weapon_hammer1` (`#7CE0FF`) (replaces `weapon_war_axe1`!)
- `#111` **Grond** / `#117` **Hammer of Aule** → `item/weapon_urand_dark_maul` / `item/weapon_hammer1` (`#FFE052`)
- `#82` **Ringil** → `item/weapon_urand_frostbite`; `#83` **Anduril** → `item/weapon_urand_flaming_death`; `#88` **Sting** → `item/weapon_quickblade1`; `#73` **Glamdring** → `item/weapon_spwpn_singing_sword`; `#71` **Calris** → `item/weapon_spwpn_sword_of_cerebov`; `#92` **Vorpal Blade** → `item/weapon_urand_rift`
- `#10–13` **Rings of Power (`Narya`, `Nenya`, `Vilya`, `The One Ring`)** → `item/ring_fire`, `item/ring_ice`, `item/ring_gold_blue`, `item/ring_gold`
- `#329` **Arkenstone of Thrain** → `item/orb_of_zot1` (or `item/gem_depths_found_whole`); `#15` **Palantir** → `item/armour_orb_randart1`
- `#397` **Unlight Cloak of Ungoliant** → `item/armour_urand_thief`
- `#268` **Hand of Vecna** → `item/armour_urand_crab_claws` (bridge until Tier 2 P1)
- `#396` **Space Suit of Vayu** → `item/armour_urand_maxwell` (bridge until Tier 2 P1)
- `#245, #246, #262` **Harps**, `#385` **Flute of Krishna** → `item/misc_tambourine`, `item/misc_horn` (bridge until Tier 2 P1)

---

### 5D. Weapons, Armor, Items & Devices (`scripts/ingest_dcss_tiles.py:map_object` → `K:`)

Fixing flattened subdir keys immediately kills **all 26 base-item `amulet_amethyst` leaks** and fixes item variety:
- **Guns `(19,50..51)`** → `item/weapon_hand_cannon`; **Yumi `(19,63)`** → `item/weapon_longbow1`; **Harps/Flutes `(19,70..71)`** → `item/misc_tambourine` / `item/misc_horn` (Tier 2 P1 adds real Harp & Flute).
- **Arrows `(17,*)` & Bolts `(18,*)`** → `item/weapon_dart_a` / `item/weapon_dart_d` / `item/weapon_dart_c` / `item/weapon_dart_t`; **Pebbles/Shot `(16,*)`** → `item/weapon_stone` / `item/weapon_sling_bullet1`.
- **Gauntlets/Caestus `(31,3..8)`** → `item/armour_glove1`, `item/armour_urand_war`, `item/armour_urand_fencer`; **Jingasa/Kabuto `(32,4),(32,9)`** → `item/armour_hat1`, `item/armour_helmet_art1` (Tier 2 P1 adds authentic Eastern headgear); **Mirror Shield `(34,50)`** → `item/misc_phantom_mirror`.
- **Dragon Helm `(32,8)`** → `item/armour_urand_dragonmask` (fixes dragon chestplate leak!); **Pair of Dragon Wings `(35,7)`** → `item/armour_cloak2` (`#4CC460`; Tier 2 P2 adds folded dragon-wing cape).
- **Dragon Scale Mails `(38,*)`** → Use DCSS's 10 dedicated color DSMs: `item/armour_fire_dragon_armour`, `item/armour_ice_dragon_armour`, `item/armour_storm_dragon_armour`, `item/armour_acid_dragon_armour`, `item/armour_swamp_dragon_armour`, `item/armour_golden_dragon_armour`, `item/armour_pearl_dragon_armour`, `item/armour_shadow_dragon_armour`, `item/armour_quicksilver_dragon_armour`, `item/armour_steam_dragon_armour`.
- **Boots, Cloaks, Shields, Weapons**: Separate `Boots` onto `item/armour_boots1` / `item/armour_boots_ego1` / `item/armour_boots_art1`; `Cloaks` onto `item/armour_cloak1_leather` / `item/armour_cloak2` / `item/armour_scarf1`; `Shields` onto `item/armour_buckler1` / `item/armour_kite_shield1` / `item/armour_tower_shield1`; weapons onto `item/weapon_rapier1`, `item/weapon_scimitar1`, `item/weapon_falchion1`, `item/weapon_morningstar1`, `item/weapon_flail1`, `item/weapon_dire_flail1`, `item/weapon_hand_axe1`, `item/weapon_scythe1`, `item/weapon_spear1`, `item/weapon_glaive1`, `item/weapon_trident1`.
- **Scrolls `(70,*)`** (41 items): Default to `item/scroll_scroll` + colored `item/scroll_scroll_blue`/`red`/`green`/`purple`/`yellow`/`cyan`/`brown` + semantic `scroll_i_*` matches (removes `scroll_i_acquirement` treasure-chest bug!).
- **Potions `(75,*)`** (46 items): Map semantically to `item/potion_i_heal_wounds`, `item/potion_i_curing`, `item/potion_i_haste`, `item/potion_i_berserk_rage`, `item/potion_i_invisibility`, `item/potion_i_resistance`, `item/potion_i_experience`, `item/potion_i_magic`, `item/potion_i_might`, `item/potion_i_mutation`, `item/potion_i_poison`, `item/potion_i_blood`, plus colored `item/potion_ruby`, `emerald`, `brilliant_blue`, `golden`, `cyan`, `magenta`, `silver`, `white`.
- **Spellbooks `(90..115,*)`** (68 items): Color-code per magic realm (`Life`=`item/book_white`, `Sorcery`=`item/book_dark_blue`, `Nature`=`item/book_dark_green`, `Chaos`=`item/book_red`, `Death`=`item/book_book_of_the_dead`, `Trump`=`item/book_purple`, `Arcane`=`item/book_cyan`, `Craft`=`item/book_bronze`, `Daemon`=`item/book_magenta`, `Crusade`=`item/book_gold`, `Necromancy`=`item/book_dark_gray`, `Music`=`item/book_pink`, `Hex`=`item/book_turquoise`, `Rage`=`item/book_leather`, `Burglary`=`item/book_silver`).
- **Mushrooms `(80,0..24)`** (20 items): Immediate cross-atlas remap to `mon/fungi_plants_burstshroom` / `mon/fungi_plants_deathcap` / `mon/fungi_plants_sleepcap` (until Tier 2 P1 adds crisp item-scale mushrooms).

---

### 5E. Monsters & Uniques (`scripts/ingest_dcss_tiles.py:map_monster` → `R:`)

**Systemic Rule Fixes** (~250+ monsters fixed in one pass):
1. Add `"giant"` to `STOP_WORDS` and exclude `panlord_demon_head_*`, `panlord_demon_body_*`, `panlord_demon_wings_*`, `nonliving_mannequin_*`, and `statues_overlay_*` from `curate_mon_atlas()`.
2. Fix `char_map`:
   - `'e'` → `mon/eyes_great_orb_of_eyes` / `mon/eyes_shining_eye` / `mon/eyes_eye_of_devastation` / `mon/eyes_golden_eye` / `mon/eyes_glass_eye`
   - `'H'` → `mon/dragons_hydra1` (Hydras), `mon/animals_hippogriff` (Griffons), `mon/animals_manticore` (Chimeras/hybrids), `mon/animals_black_bear` (Owlbear), `mon/demihumanoids_naga_mage` (Gorgon), `mon/demihumanoids_minotaur` (Maulotaur), `mon/animals_elephant_dire` (Behemoth), `mon/dragons_lindwurm` (Jabberwock), `mon/animals_caustic_shrike` (Cockatrice), `mon/humanoids_gnoll_shaman` (Anubis), `mon/animals_crocodile` (Ammit), `mon/demons_executioner` (Seth)
   - `'d'` → `["mon/dragons_"]` ONLY (fallback `mon/dragons_wyvern`) — stops baby dragons from matching `animals_komodo_dragon`!
   - `'D'` → Match dragon color words explicitly (`blue`→`dragons_storm_dragon`, `white`→`dragons_ice_dragon`, `red`→`dragons_fire_dragon`, `gold`→`dragons_golden_dragon`, `black`/`shadow`→`dragons_shadow_dragon`, `green`/`acid`→`dragons_acid_dragon`, `bronze`/`silver`/`crystal`→`dragons_quicksilver_dragon`, `bone`/`dracolich`→`mon/undead_bone_dragon`, `law`/`balance`/`pearl`→`mon/holy_pearl_dragon`).
   - `'h'` → Default hobbits to `mon/humanoids_halfling`, dwarves to `mon/humanoids_dwarf`, elves to `mon/humanoids_elf` (eliminates `34×` `deep_elf_annihilator`!).
   - `'l'` → Include `"mon/aquatic_"` (`Giant octopus`→`mon/aquatic_octopode`, `Giant squid`→`mon/aquatic_kraken_head`, `Giant piranha`→`mon/aquatic_rock_fish`).
   - Mimics & animated objects: `$`→`item/gold_01`, `|`→`mon/nonliving_spectral_lbl`/`mon/nonliving_rending_blade`, `/`→`mon/nonliving_spectral_axe`/`mon/nonliving_spectral_spear`, `\`→`mon/nonliving_spectral_mace`, `?`→`mon/nonliving_crystal_tome`/`mon/nonliving_divine_tome`, `[`→`mon/vault_antique_champion`, `(`→`item/armour_urand_ratskin_cloak`, `=`→`item/ring_gold`, `~`→`mon/nonliving_water_elemental`, `{`→`mon/nonliving_monarch_bomb`, `%`→`mon/nonliving_boulder1`.

**High-Profile Unique Overrides (`EXPLICIT_MONSTER_TILES`)**:
- `#861` **Morgoth** → `mon/unique_dispater` (Tier 1 bridge; Tier 2 P0 bespoke)
- `#862` **The Serpent of Chaos** → `mon/player_jormungandr` (massive world-serpent — strong Tier 1 fix!)
- `#864` **a Plain Gold Ring** → `item/ring_gold` (Tier 1 bridge; shares Tier 2 P0 sentient ring)
- `#858` **Sauron, the Sorcerer** → `mon/unique_asmodeus` (or `mon/humanoids_death_knight`)
- `#860` **Oberon, King of Amber** → `mon/humanoids_demigod` (or `mon/unique_frederick`)
- `#857` **Great Cthulhu** & `#836` **Star-spawn** → `mon/abyss_tentacled_starspawn` (full winged tentacled horror — **fully solved in Tier 1!**)
- `#853` **Cerberus** → `mon/animals_hell_hound` (Tier 1 bridge; Tier 2 P1 3-headed upgrade)
- `#845` **Yog-Sothoth** → `mon/abyss_wretched_star`; `#841` **Shuma-Gorath** → `mon/eyes_shining_eye`; `#826` **Cyaegha** → `mon/eyes_great_orb_of_eyes`; `#761` **Ahtu** → `mon/aberrations_tentacled_monstrosity` (`#FFE052`)
- `#771` **Saruman** → `mon/vault_master_elementalist`; `#818` **Mouth of Sauron** → `mon/humanoids_occultist`; `#54` **Wolf, Farmer Maggot's dog** → `mon/animals_wolf`; `#8` **Farmer Maggot** → `mon/humanoids_halfling`; `#63` **Smeagol** → `mon/humanoids_boggart`; `#468` **Thorondor** → `mon/animals_hippogriff`
- **Pantheon Deities** (replacing bald red `humanoids_fire_giant`): **Zeus / Thor / Indra** → `mon/humanoids_titan`; **Hades / Yama** → `mon/unique_ereshkigal` / `mon/humanoids_death_knight`; **Odin / Freyr** → `mon/humanoids_demigod`; **Loki** → `mon/unique_mara`; **Athena / Freyja / Valkyries** → `mon/holy_seraph`; **Aphrodite / Hera / Frigg / Demeter** → `mon/unique_kirke` / `mon/unique_enchantress`; **Kali / Parvati / Lakshmi / Saraswati** → `mon/unique_enchantress` / `mon/unique_ilsuiw`; **Brahma** → `mon/holy_ophan`.

---

### 5F. Terrain Features (`f_info.txt`) & 43 Dungeons (`d_info.txt`)

- **Terrain (`scripts/ingest_dcss_tiles.py:map_feature`)**:
  - Check `"TRAP"` **before** `"DOOR"` so `F:16 TRAP_TRAPDOOR` → `dngn/trap_pit` (not `dngn/door_closed`!).
  - `F:2 INVIS` → `dngn/floor_stone` (not visible `dngn/trap_generic`).
  - `F:195 MIRROR` → `item/misc_phantom_mirror` (immediate fix over the golden warrior statue; Tier 2 P0 adds `custom/mirror_crystal`).
- **43 Dungeons (`scripts/ingest_dcss_tiles.py:map_dungeon_branch`)**:
  Spread out 3–4× branch collisions using **already-bundled unused `dngn/` tiles**: `D8 Volcano` (`floor_cobalt+wall_magma`) vs `D9 Hell` (`floor_cobalt+wall_hell` `#FF9880`) vs `D37 Disaster area` (`floor_acid+wall_dark`); `D10 Heaven` (`floor_marble+wall_silver`) vs `D22 Mount Olympus` (`floor_marble+wall_marble`) vs `D39 Asgard` (`floor_pedestal+wall_vault`) vs `D43 Mount Meru` (`floor_rune+wall_marble`); `D13 R'lyeh` (`floor_bog+wall_snake`) vs `D18 Chameleon cave` (`floor_acid+wall_slime`) vs `D21 Icky cave` (`floor_swamp+wall_slime`); `D35 Plains of Oz` (`floor_flower+wall_vines`) vs `D7 Witch Wood` (`floor_grass+wall_vines`) vs `D26 Random Forest` (`floor_dirt+wall_lair`); `D17 Anti-melee cave` (`floor_rune+wall_abyss`) vs `D19 Dark cave` (`floor_bmaus+wall_dark`) vs `D42 Mystery cave` (`floor_pedestal+wall_spider`); `D30 Warrens` (`floor_dirt+wall_gulch`) vs `D31 Hideout` (`floor_cobble+wall_dark`); `D15 Mine` (`floor_dirt+wall_stone`) vs `D4 Labyrinth` (`floor_depthstone+wall_sandstone`).

---

## 6. Tier 2 — Selective Bespoke 32×32 Pixel Art Queue (28 Sprites Only)

Because Tier 1 cleanly solves ~650+ entities using native DCSS CC0 tiles, our Tier 2 bespoke queue stays **deliberately lean, disciplined, and tasteful**: **28 sprites total** — *strictly* entities where no DCSS 0.35.0 CC0 sprite exists at all.

### DCSS 0.35.0 Aesthetic Unity Specification (`atlas_custom.png` / Atlas 5)

Every bespoke sprite **must** pass side-by-side visual inspection against adjacent DCSS 0.35.0 tiles:
- **Canvas & Framing**: Exact `32×32` RGBA PNG, hard alpha (`0` or `255`, zero soft anti-aliased halo), `26×28` safe silhouette grounded at `y=29–30` for standing actors (centered at `y=15–16` for floating/item icons).
- **Outline & Shading**: 1px dark silhouette outline (`#0c0f16` or hue-shifted deep umber/indigo — never muddy gray), crisp **45° top-left directional light**, 3–4 stepped value ramps per material with 1–2px specular highlights on steel, gold, and eyes.
- **Palette Discipline**: Match DCSS's earthy, slightly weathered dark-fantasy saturation — **no** hyper-neon anime gradients, **no** oversized chibi heads, **no** flat vector fills. Every sprite should look as if a veteran RLTiles/DCSS artist drew it for the same tileset.
- **Integration**: Pack into `lib/xtra/dcss32/atlas_custom.png` (`atlas_id = 5`, `TILE_ATLAS_COUNT = 6` in `src/sdl2-tiles.c`, appended to `ATLAS_PATHS` in `scripts/build_catalog.py`), keyed `custom/<slug>` in `tiles_index.txt`, released CC0 alongside `LICENSE-CC0.txt`.

---

### Priority `P0` — 10 Iconic, High-Visibility Entities With Zero DCSS Match

| # | Entity | Description Excerpt | Why Existing CC0 Fails | 32×32 DCSS-Matched Pixel Art Brief |
| --- | --- | --- | --- | --- |
| 1 | **Beholder** (`P:46` Race + `'e'` Beholders) | *"Floating orbs of flesh with a single central eye surrounded by numerous smaller eyestalks."* | `great_orb_of_eyes` is a cluster of small eyes, missing the iconic giant central eye + radiating stalks | Spherical mottled plum-violet orb (`#5e3468`→`#a46ab2`), **one large glowing amber central eye** with dark vertical slit + toothed maw below, **6–8 sinuous radial eyestalks** tipped with pinpoint cyan/gold/red eyes. |
| 2 | **Sentient Ring** (`P:58` Race + `#864 a Plain Gold Ring`) | *"Rings are sentient creatures animated by magical means."* | `nonliving_orb_of_fire` is a fireball; `item/ring_gold` looks like passive floor loot | Tilted levitating 24k gold band (`#b8821e`→`#fae68a`) centered at `y=14` with **subtle sparkling rune-motes** and faint ground shadow so it reads immediately as a living actor (and doubles cleanly for L110 *a Plain Gold Ring*!). |
| 3 | **Quylthulg** (`P:55` Race + `'Q'` family) | *"Disgusting, quivering mounds of pulsating flesh, scarcely able to move about."* | `tentacled_monstrosity` is a green tentacled squid-monster | Grounded, **limbless** bumpy fleshy-rose mound (`#8f3858`→`#df8aa6`) with wet top-left specular dots and 2–3 tiny floating violet summoning runes above its crown. |
| 4 | **Xorn** (`P:42` Race + `'X'` Xorn/Xaren) | *"Massive creatures of earth... bizarre creature with large mandibles."* | `abomination_large` is meaty; `nargun` is a generic 2-armed stone golem | Squat **tri-radial** granite-brown barrel body (`#615346`→`#9c8d7a`), **three wide-set rocky arms**, three glowing amber eyes around its brow, and a jagged top-mounted stone maw. |
| 5 | **Chest Mimic** (`P:59` Race + `'&'` Chest Mimic) | *"Imitates those about them..."* | No toothed treasure chest exists in DCSS 0.35.0 CC0 | Weathered oak-and-iron chest (`#6e4120` + `#7c8591` bands) **cracked slightly ajar**, revealing sharp ivory teeth, a dark-red tongue (`#b82e3c`), and two narrow yellow eyes peeking under the lid. |
| 6 | **Filthy Rag** (`P:66` Race + `'('` Filthy Rag) | *"A pile of dirty, old, timeworn clothing, brought to life by magic."* | `iron_golem` is heavy plate; `armour_echo` is floating gray trousers | Hovering rumpled, patched **grimy burlap tunic** (`#574e42`→`#948673`) with frayed dangling sleeves, stitched elbow patch, tiny dull-green fume wisps, and two faint glowing eyes beneath the collar. |
| 7 | **Tonberry** (`P:1` Standard Race) | *"Lizard-like creatures... preference for cleavers and large knives."* | `player/race_frog` is a naked green frog | Compact olive-green hooded lizard-folk (`#4a7d3e`) in a **weathered brown cloak**, holding a **warm glowing brass lantern** in one hand and a **steel kitchen cleaver** in the other — grounded DCSS proportions (not chibi!). |
| 8 | **The Unicorn of Order** (`#859` L99 Boss) | *"The Unicorn of Order, who once stole an eye from the great Serpent of chaos."* | `animals_yak` is a shaggy yak; DCSS has zero unicorns (`holy_apis` is a bull) | Noble rearing ivory-white steed (`#c8d6e5`→`#f7fbff`), **slender spiraling gold horn**, flowing silver-blue mane, subtle golden hoof sparks; crisp 1px dark slate outline. |
| 9 | **Morgoth, Lord of Darkness** (`#861` L100 Boss) | *"His figure is like a black mountain crowned with Lightning."* | `humanoids_fire_giant` is a bald red giant | Towering charred-black spiked plate colossus (`#1b1f29`→`#495266`), **jagged Iron Crown studded with 3 bright white Silmaril pixels**, gripping colossal dark-iron hammer Grond with faint ember glow. |
| 10 | **Arcane Floor Mirror** (`F:195 MIRROR`) | Mirror-Master's reflective spell focus on dungeon floor. | `dngn/mirror` is literally a golden warrior statue! | Upright beveled silver-framed arcane mirror (`#7a8899`→`#d8e8f5`) standing on dungeon stone with cool ice-cyan glass face (`#6cc4e8`) and crisp diagonal specular highlight. |

---

### Priority `P1` — 10 Missing Core Silhouettes (Replacing Severed Heads, Mannequins & Amethyst Leaks)

| # | Entity | Current Failure | 32×32 DCSS-Matched Pixel Art Brief |
| --- | --- | --- | --- |
| 11 | **Android** (`P:36` Standard Race) | `player/race_coglin` (steampunk goblin) | Humanoid paperdoll-aligned brushed-steel chassis (`#7c8896`→`#cfd9e6`), subtle riveted seams, dark visor strip with **single muted cyan optic gleam** (`#52d4e8`). |
| 12 | **Kutar** (`P:35` Standard Race) | `player/race_gnoll` (hyena) | Compact cream-tan bipedal creature (`#cbb493`→`#f2e4cc`) with rounded ears, small paws, and Kutar's signature deadpan dot-eyes; weathered earthy shading to match DCSS bases. |
| 13 | **Cerberus, Guardian of Hades** (`#853` L94) | `aberrations_orb_guardian` | Broad soot-black hellhound (`#2b2326`) with **three distinct snapping fanged heads** fanned left/center/right and subdued fiery orange collar-mane. |
| 14 | **Horse** (`#955–957` `'q'` + `Sleipnir`) | `panlord_demon_head_horse` (severed floating head!) | Full-body side-profile bay horse (`#7d4b28`→`#b57444`), dark mane and tail, crisp 4-legged stance (tints cleanly to gray for Sleipnir). |
| 15 | **Dungeon Cat** (`#2, #62, #1227`) | `nonliving_mannequin_winged_cat` (wooden mannequin!) | Compact alert prowling silver-gray tabby (`#6d7480`→`#b5bcc7`), curled tail, neutral tone that tints cleanly for Wild Cat and black Basement Cat. |
| 16 | **Sparrow / Songbird** (`#3` + small `'B'`) | `panlord_demon_wings_sparrow` (detached wings!) | Plump perched warm-brown sparrow (`#7d5836` + cream chest `#dfd2be`) with tiny dark beak and crisp feather accents. |
| 17 | **Item-Scale Mushroom** (`TV_FOOD sval < 25`, 20 items) | `item/food_fruit` (3 apples/pears!) | Clean inventory-sized **neutral off-white spotted mushroom** (`#cfc8bc`→`#f4f0e8`) centered at `18×20` inside the 32×32 tile so `ATTR_TINT` produces crisp red, blue, green, violet, and yellow tactical mushrooms. |
| 18–19 | **Harp** (`19,70`) & **Flute** (`19,71`) (2 sprites) | `item/amulet_amethyst` | **Harp**: curved burnished-gold frame harp (`#b5852a`→`#f0d070`) with vertical silver strings; **Flute**: diagonal silver-wood transverse flute with fine key-stops. |
| 20 | **Kabuto** (`32,9` + `Jingasa` variant) | `item/amulet_amethyst` | Dark-lacquered iron samurai helmet (`#3a2c32`→`#7a4a4a`) with fanned neck-guard (*shikoro*) and crisp golden crescent crest (*kuwagata*). |

---

### Priority `P2` — 8 Optional High-Charm Polish Sprites (Strictly DCSS-Matched Palette)

| # | Entity | Current Failure | 32×32 DCSS-Matched Pixel Art Brief |
| --- | --- | --- | --- |
| 21 | **Space Suit of Vayu** (`#396`) | `armour_cloak1_leather` | Bulky off-white/slate pressurized armor suit (`#9aa4b0`→`#e0e6ed`) with brass shoulder rings and rounded tinted amber-cyan faceplate. |
| 22 | **Hand of Vecna** (`#268`) | `item/amulet_amethyst` | Withered ash-gray mummified left hand (`#7a7570`→`#b8b0a4`) fingers curled, faint necrotic violet pixel glint at wrist. |
| 23 | **Nunchaku** (`TV_HAFTED`) | `item/weapon_mace1` | Twin dark hardwood rods (`#6b4423`) joined by a crisp 3-link steel chain in angled V silhouette. |
| 24 | **Dragon Wings Cloak** (`35,7`) | `armour_acid_dragon_armour` (chestplate!) | Pair of folded scalloped leathery dragon wings (`#527a44`→`#8ec470`) draped like a back-cloak with bone wing-spurs. |
| 25 | **Oremorj the Cyberdemon** (`#842`) | `demons_balrug` | Horned russet-brown muscular demon (`#8f3e2e`) with bolted steel cannon-arm and mechanical leg braces. |
| 26 | **Godzilla** (`#832`) | `animals_komodo_dragon` | Upright charcoal-slate reptilian kaiju (`#353f4a`) with jagged dorsal plates edged in subtle cool cyan glow. |
| 27 | **Velvet Curtains** (`F:220–221`, 1 closed / 1 open or closed priority) | Tinted wooden doors | Draped deep-burgundy hanging archway curtain (`#6e2438`→`#ad4460`) with subtle gold fringe, matching DCSS's stone archway geometry. |
| 28 | **Hinged Trapdoor** (`F:16`) | `dngn/door_closed` (wall door!) | Recessed dark-oak floor hatch set flush in stone (`#5c3d22`) with iron hinges and brass pull-ring. |

---

## 7. Next-Release Execution Roadmap

| Phase | Scope | Impact | Target Files |
| --- | --- | --- | --- |
| **Phase 1: Engine Fixes + Verified Tier 1 CC0 Remaps** | Fix all 9 pipeline/SDL2 bugs (paperdoll gate, cloak z-order, alpha terrain floor underlay, `item/gold_01`, `A:<art_id>` table, `STOP_WORDS`, `panlord`/`mannequin` exclusion, flattened item keys, `TRAP_TRAPDOOR`, Class & Ego Catalog sprites, Dungeon branch spread) | Fixes **~650+ broken/colliding sprites** with **100% DCSS aesthetic cohesion** and **0 new PNGs required** | `scripts/ingest_dcss_tiles.py`, `scripts/build_catalog.py`, `src/ui-tile-query.h`, `src/ui-tile-query.c`, `src/sdl2-tiles.c`, regenerated `lib/pref/tiles-dcss32.prf` & `site/data/*.json` |
| **Phase 2: `atlas_custom.png` (Atlas 5) + P0 Bespoke Set (10 sprites)** | Add Atlas 5 support (`TILE_ATLAS_COUNT 6`) and draw the 10 truly irreplaceable P0 sprites (`Beholder`, `Sentient Ring`, `Quylthulg`, `Xorn`, `Chest Mimic`, `Filthy Rag`, `Tonberry`, `Unicorn of Order`, `Morgoth`, `Arcane Mirror`) | Covers every flagship race, boss, and mirror with zero DCSS match while preserving 100% house-style unity | `lib/xtra/dcss32/atlas_custom.png`, `lib/xtra/dcss32/tiles_index.txt`, `src/sdl2-tiles.c`, `scripts/build_catalog.py`, `site/assets/tiles/atlas_custom.png` |
| **Phase 3: P1 + P2 Polish (18 sprites)** | Fill remaining missing silhouettes (`Android`, `Kutar`, `Cerberus`, `Horse`, `Cat`, `Sparrow`, `Mushroom`, `Harp`, `Flute`, `Kabuto` + 8 P2 polish tiles) | Zero awkward proxies left anywhere in-game or in the Catalog | Append to `atlas_custom.png` + `tiles-dcss32.prf` |

---

*Raw audit dataset (`sprite_audit_data.json`), verified tile inventory (`available_cc0_tiles.txt`), and all 8 visual contact sheets (7 category audit sheets + 1 Tier 1 candidate visual check) are stored in `local build scratch directory (`scratch/`)`.*
