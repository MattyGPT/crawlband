# FrogCrawl — Content, Mechanics & Multi-Floor Branch Specification

> **Document Owner:** Fork Research & Gameplay Design (`docs/design/frogcrawl_content_and_branches.md`)  
> **Target Engine Base:** Dungeon Crawl Stone Soup **`0.35.0` ("Winds of Chaos")** — pinned to `crawl/crawl@stone_soup-0.35` (GPL-2.0-or-later)  
> **Sibling Project:** **CrawlBand** (`crawlband.org`, FrogComposband/FroxComposband C99 base)  
> **Core Thesis:** *Authentic DCSS `0.35.0` tactical combat, skilling, gods, and persistent branches — expanded with FrogComposband's multi-floor dungeon world, personalities, and monster-races plus the sharpest mechanical highs of Kimchi Crawl and BCadrenCrawl.*

---

## 1. DCSS `0.35.0` Baseline & Fork Delta Table

DCSS **`0.35.0` ("Winds of Chaos")** shipped December 4, 2026 (`stone_soup-0.35`), building atop `0.34.0` ("Doomed Geometries", Feb 2026) and `0.32–0.33`. Pinning `stone_soup-0.35` hands FrogCrawl a stable, modern C++17 / Python 3 / WebTiles foundation with several major systems **already built into the engine**—dramatically shrinking our porting surface compared to older `0.2x` forks.

### 1.1 Native `0.35.0` Capabilities vs. Kimchi / BCadren / Frog Port Decisions

| System / Area | Native in DCSS `0.35.0` (`stone_soup-0.35`) | Impact on Kimchi / BCadren / Frog Curation | FrogCrawl Action |
|---|---|---|---|
| **Dual Wielding (`SLOT_WEAPON_OR_OFFHAND` / `MUT_WIELD_OFFHAND`)** | Native flexible equipment slots (`equipment-slot.h`: `SLOT_WEAPON`, `SLOT_OFFHAND`, `SLOT_WEAPON_OR_OFFHAND`, `SLOT_TWOHANDER_OFFHAND`) + `MUT_WIELD_OFFHAND: 1` dual-attack loop, paperdolls, and savefiles (built for **Coglin**). | Eliminates the #1 reason to fork BCadrenCrawl's `0.2x` engine. | **EXTEND (v0.1):** Generalize `SLOT_WEAPON_OR_OFFHAND` / `MUT_WIELD_OFFHAND` to all bipedal/multi-armed species with BCadren's skill-scaled delay penalty + once-per-turn retaliation cap. |
| **Branching XL Evolution** | **Gale Centaurs** (replacing Armataurs) evolve at **XL 5** based on highest trained skill into North/South/West/East Wind sub-types. | Hands us a clean, tested branching-evolution C++/YAML pattern. | **REUSE PATTERN (v0.1):** Drive Frog's **XL-Evolving Dragon** species (and v0.2 monster-races) via the same milestone-evolution hook. |
| **Shapeshifting & Metamorphs** | Dedicated **Shapeshifting** skill + **Talismans** (incl. Spore, Eel Hands, Gecko, Mist, Riddle) + new `0.35` **Mystic** & **Stalker** backgrounds. | Supersedes BCadren's older decoupled-shapeshifting rework. | **KEEP NATIVE:** Hook Frog *Chameleon / Dragonform* flavor directly into `0.35` Talismans (zero duplicate system). |
| **Alchemy & Forgecraft Schools** | Both **Alchemy** (replacing old Poison) and **Forgecraft** exist natively with `0.35` spells & unrands (*Forgewarden's Cuirass*, *Carina at Dusk*, *Fimbulwinter*, etc.). | Supersedes BCadren's Alchemy school replacement. | **KEEP NATIVE:** Focus custom spells on genuinely missing toys (Kimchi's *Evaporate* / *Eldritch Form*, Frog's *Mirror* spells). |
| **Inventory & Consumables** | Unlimited dedicated Consumables slots (`0.34`), 4-tab categorized inventory, Parchments, and **10%-fail spell training targets** (`0.35`). | Completely supersedes Kimchi's `0.24` **Starting Inventory Bag** and book-ID fixes. | **DROP KIMCHI BAG:** Inherit `0.35` inventory verbatim; add CrawlBand's **`equip_sim_diff`** preview on equip/inspect. |
| **Religion, Xom & Divine Recall** | **Xom** completely overhauled (boredom penalty deleted; active chaotic buffs + lifesaver ***Scroll of Frog***!). **Piety decay & gift piety costs removed** globally. Hard **forbidden-conduct guardrails** replace accidental penance. Adjacent **Divine Recall** fixed (`Beogh`, `Hep`, `Yred`). | Eliminates Kimchi's old ally-recall fix and old Xom tedium; sets the design contract for all new FrogCrawl gods. | **KEEP NATIVE + ADD:** Add Kimchi **Altar Smashing** & **Pakellas** (v0.1) and BCadren **Bahamut & Tiamat / Kiku Rituals / Twisted Yred** (v0.2), all following `0.35`'s zero-decay / zero-gift-tax / hard-guardrail model. |
| **Mutations, Doom & Portals** | **Doom** meter (`0.34`, worked off via XP instead of ugly permanent malmut RNG) + new `0.35` **The Gulch** timed Vaults portal featuring a **Purified Mutation Catalyst** (1 guaranteed slot-safe good mutation) + exploding *Mutagenic Fog*. | Ready-made primitives for **R'lyeh** (eldritch Doom) and Frog branch capstone rewards. | **REUSE PRIMITIVES:** Use Doom in *R'lyeh* & *Dark Cave*; place Purified Mutation Catalysts as Frog branch/portal rewards. |
| **Endgame & Scaling** | **Boundless Tesseracts** in Zot (`0.34`), high-XL-scaled **Potions of Experience** (`0.35`), and `0.35.0` CC0 sprite upgrades (`rltiles/`). | Keeps Zot:5 genuinely lethal even with broader branch loot. | **KEEP NATIVE:** Pair with condensed branch lengths and anti-inflation rotation rules (§2.4). |

### 1.2 Clean-Room Licensing Rule (Strict)
- **Allowed direct reuse (GPL-2.0-or-later):** Upstream DCSS `0.35.0`, plus clean adaptations of GPLv2+ code/design patterns from Kimchi Crawl (`kimjoy2002/crawl`) and BCadrenCrawl (`Bcadren/BcadrenCrawl`).
- **Allowed direct asset reuse (CC0 1.0):** Audited DCSS `0.35.0` `rltiles/` (`8,239` PNGs excluding `TILES_UNDER_UNKNOWN_LICENSE.md`) AND CrawlBand's `29` bespoke CC0 sprites (`lib/xtra/dcss32/custom/`).
- **Strictly Forbidden:** Copying any C source file from CrawlBand/FrogComposband carrying the 1997 non-commercial Angband/Moria notice (`COPYING`). All FrogComposband dungeons, monsters, personalities, and items in FrogCrawl are **newly authored in DCSS's C++17 / YAML / Lua `.des` formats**.

---

## 2. Complete 6-Tier Multi-Floor Frog Branch DAG

Grounded in all 43 real dungeons from CrawlBand's `lib/edit/d_info.txt`, FrogCrawl replaces the "single 1-floor Portal Vault" approach with **true multi-floor DCSS branches** hung across every stage of progression (**Dungeon → Orc → Lair → Vaults → Depths → Zot → Post-Zot**).

```mermaid
flowchart TD
    D["Dungeon (D:1–12)"] --> T1["Tier 1 Detours (D:5–8)\nIcky Cave (2F) | Tidal Cave (3F)"]
    D --> ORC["Orcish Mines (2F, D:8–10)"]
    D --> T2["Tier 2 Mid-Branches (D:9–12)\nCamelot (3F, v0.1) | Troll Cave (3F)"]
    D --> LAIR["Lair of Beasts (Lair:1–4, D:7–10)"]
    LAIR --> S_VAN["Vanilla S-Branches (2 of 4, 4F)\nSwamp / Snake / Spider / Shoals"]
    LAIR --> S_FROG["Frog S-Branches (1 of 3, 4F)\nWitch Wood (v0.1) | Snow Castle | Lonely Mountain"]
    LAIR --> SLIME["Slime Pits (5F)"]
    ORC --> ELF["Elven Halls (3F)"]
    D --> VAULTS["Vaults (Vaults:1–4, D:11–12)"]
    VAULTS --> T4A["Anti-Magic Cave (3F, Vaults:2–3)"]
    VAULTS --> CRYPT["Crypt (3F) -> Tomb (3F)"]
    D --> DEPTHS["Depths (Depths:1–4, D:12)"]
    DEPTHS --> T4B["Crystal Castle (3F, v0.1 — Crystal Rune)\nDark Cave (3F) | Dragon's Lair (4F — Wyrm Rune)"]
    DEPTHS --> HELL["Vestibule of Hell (4 Hells)"]
    DEPTHS --> PAN["Pandemonium (5 Runes) & Abyss"]
    DEPTHS --> PANTHEON["Pantheon Vestibule (2 of 4, 3–4F)\nOlympus | Asgard | Pyramidal Mound | Mount Meru"]
    DEPTHS --> ZOT["Realm of Zot (Zot:1–5, 3 Runes)"]
    ZOT --> T5Z["Zot-Adjacent Extended\nNumenor/Atlantis (3F, Zot:1) | R'lyeh (4F, Zot:2–3)"]
    ZOT --> CHAOS["Tier 6 Post-Zot: Throne of Chaos (2F)\nF1: Oberon -> F2: Serpent of Chaos"]
```

---

### 2.1 Detailed v0.1 Flagship 3-Branch Specification (Implementation-Ready)

v0.1 ships **three complete, radically distinct multi-floor Frog branches** spanning early-mid, Lair S-branch, and late-game 3rd-rune progression—proving every engine hook (`branch-data.h`, `branch.cc`, `mon-data.h`, `dat/des/branches/*.des`, `dgn-overview.cc`, custom runes, and CrawlBand Artifact Sets).

---

#### Branch A (v0.1): **Camelot** — *Chivalric Fortress* (`BRANCH_CAMELOT`)
*Grounded in `lib/edit/d_info.txt` `N:2:Camelot` (`Arthur Pendragon` `N:1111` -> Mirror Shield).*

- **`branch-data.h` Metadata:**
  - **Parent / Entrance:** `BRANCH_DUNGEON`, spawns on **`D:10–D:12`** (deterministic in `Curated Rotation` for v0.1; rotates 1-of-2 with *Troll Cave* in v0.2).
  - **Depth:** **3 floors** (`Cam:1`–`Cam:3`), `danger_level` equivalent to `Lair:5` → `Orc:2` → `Elf:1` (`XL 12–16`).
  - **Runes:** `0` (high-value tactical gear/set/reforge branch, parallel to Orc/Elf).
  - **Branch Color / Flag:** Brass/Royal Gold (`LIGHTRED`/`YELLOW`), `brflag::islanded` OFF, `BFLAG_NO_XLEV_TRAVEL` OFF.
- **Map & Terrain Rules (`dat/des/branches/camelot.des`):**
  - Clean castle-courtyard geometry: stone walls (`wall_vault` + heraldic banner overlays), wide 3-tile jousting halls, crenellated chokepoints, moats (shallow water), and **War Banners** (destructible immobile terrain-allies on `Cam:2–3` granting nearby knights `+4 AC` and *Might* until shattered).
  - **No invisible/cheesy stair traps:** Encounters reward disciplined melee positioning, line-of-sight breaks, and anti-armor tools (Axes, Acid, Conjurations, Shatter/Knockback).
- **Monster Roster (`mon-data.h`, calibrated to DCSS `10 aut` math):**

| Monster | HD | HP | AC / EV | Speed | Core Attacks & DCSS Spells/Abilities |
|---|---|---|---|---|---|
| **Squire of Camelot** (`Cam:1–2`) | 6 | 38–48 | 8 / 9 | 10 | Short/Long blade + Buckler; throws javelins; rallies toward nearby knights. |
| **Knight Errant** (`Cam:1–3`) | 10 | 68–82 | 14 / 8 | 10 | Polearm/Longsword + Kite Shield; **Joust Charge** (2-tile linear dash + knockback). |
| **Grail Cleric** (`Cam:2–3`) | 11 | 62–76 | 9 / 11 | 10 | *Minor Healing* (allies), *Dazzling Flash* (`rBlind`/blindness check), *Smiting* (light). |
| **Paladin of the Round** (`Cam:2–3`) | 14 | 105–125 | 18 / 9 | 10 | Heavy armor + blessed morningstar/halberd; **Holy Aura** (`Will++`, resists hexes); *Cleansing Flame* (low-power). |
| **Round Table Champion** (`Cam:3` vault) | 16 | 130–150 | 20 / 10 | 10 | Dual-wielding or 2H greatsword; *Might*, *Haste Self* (rare); drops branded knightly gear. |
| **BOSS: Arthur Pendragon** (`Cam:3` Throne Vault) | 18 | **210** | **22 / 12** | **10** | **Wields *Excalibur* (holy broadsword) + *Mirror Shield* (reflects beams/projectiles).** Melee: `2× 24` (`10 aut`). Spells (cooldown-gated): *Blinding Glare* (2-turn blind, Will-check), *Call the Round Table* (summons 1–2 Knight Errants once at 50% HP, 1-turn spawn delay), **Telegraphed Solar Slash** (1-turn Wind-Up 3-tile cone, `4d12` holy/fire — sidestep to dodge!). `rF+ rC+ rElec+ rPois Will+++`. |

- **Capstone Rewards (`Cam:3` Throne Room):**
  - Guaranteed drop: **Unrandart *Mirror Shield of Camelot*** (`+6` Kite Shield, `Reflect`, `rBlind`/clarity, `Will+`) OR **1 piece of the *Olympian Aegis* / *Golem Mech-Panoply* Set** (rotating).
  - Guaranteed **`Reforge Anvil`** behind the throne (allows 1 gold-funded randart reforge/upgrade).
  - 2–3 guaranteed branded martial weapons/armors + moderate gold.

---

#### Branch B (v0.1): **Witch Wood** — *Expanded Lair S-Branch* (`BRANCH_WITCH_WOOD`)
*Grounded in `lib/edit/d_info.txt` `N:7:Witch Wood` (`Gertrude` `N:1150` + `Shelob` `N:481` -> 3rd Realm Spellbook).*

- **`branch-data.h` Metadata:**
  - **Parent / Entrance:** `BRANCH_LAIR`, spawns on **`Lair:2–Lair:4`**.
  - **S-Branch Rule (v0.1):** Lair spawns **2 Vanilla S-branches** (from Swamp/Snake/Spider/Shoals) **+ Witch Wood** = **3 S-branches per run** (players pick which 2 runes to claim, or clear all 3 for extra loot at higher risk). In v0.2 (*Snow Castle*, *Lonely Mountain* added), Lair spawns **2 Vanilla + 1 of 3 Frog S-branches**.
  - **Depth:** **4 floors** (`Wood:1`–`Wood:4`), `danger_level` equivalent to `Spider`/`Swamp` (`XL 14–19`).
  - **Rune:** **`RUNE_BRAMBLE` ("Bramble Rune of Witch Wood")**, guarded in the `Wood:4` Coven Clearing.
- **Map & Terrain Rules (`dat/des/branches/witch_wood.des`):**
  - **Zero doors** (`NO_DOORS` heritage): organic winding clearings carved through dense **Briar Trees** (LOS-blocking, flammable—fire spells burn corridors open, creating smoke clouds!) and shallow swamp streams + glowing mushroom patches.
  - **Briar Brambles (Special Terrain):** Walking through thorny brambles deals `1d4` scratch damage unless flying, wearing heavy armor (`AC >= 15`), or in Tree/Spore form—rewarding `0.35` **Stalkers**, flyers, and casters who burn/blast paths.
- **Monster Roster (`mon-data.h`, DCSS `10 aut` math):**

| Monster | HD | HP | AC / EV | Speed | Core Attacks & DCSS Spells/Abilities |
|---|---|---|---|---|---|
| **Thorn Spriggan** (`Wood:1–3`) | 8 | 36–46 | 4 / 20 | 12 | Fast forest skirmisher; poisoned blowgun/darts + *Invisibility* / *Blink*. |
| **Bramble Spider** (`Wood:1–3`) | 10 | 55–68 | 7 / 14 | 11 | Venomous bite (`rPois` test) + *Throw Web* (rooting net); clings to trees. |
| **Bog Hag / Coven Witch** (`Wood:2–4`) | 12 | 64–78 | 6 / 13 | 10 | Hexes (`Slow`, `Confuse`, `Petrify`—`Will` check), *Mephitic Cloud*, *Summon Forest* (awakens adjacent briar trees!). |
| **Dire Brood-Weaver** (`Wood:2–4`) | 13 | 88–104 | 9 / 12 | 10 | Poison + *Venom-Shred* fang (stacks `rPois` vulnerability briefly—teaches immunity-shredding counterplay!). |
| **Eldritch Treant** (`Wood:3–4`) | 15 | 135–160 | 14 / 5 | 8 | Slow crushing trunk (`32` dmg, knockback), *Grasping Roots*, vulnerable to Fire (`rF-`). |
| **CO-GUARDIAN 1: Gertrude, Witch of Dulritch** (`Wood:4` Coven Hut) | 17 | **155** | **10 / 15** | **10** | Classic `N:1150` Frog boss translated cleanly: *Acid Ball* (`3d15`), *Brain-Rattle Hex* (`Confuse`/`Slow`, Will check), *Dispel Buff* (strips **1** buff, never all), *Blink Other*, and **Slot-Suppression Curse** (silences 1 jewelry slot for 8 turns, Will-saveable). `rPois rN+ Will+++`. |
| **CO-GUARDIAN 2: Shelob, Broodmother** (`Wood:4` Web Cavern — spawns 50% alongside Gertrude or as alt `Wood:4` end-vault!) | 18 | **195** | **12 / 14** | **11** | Classic `N:481` icon: venomous bite (`28` + strong poison + `Str` drain), *Web Snare*, *Shadow Step* (blinks behind player), summons 2 Bramble Spiders (1-turn spawn delay). Weak to Fire (`rF-`). |

- **Capstone Rewards (`Wood:4` Rune Vault):**
  - **`RUNE_BRAMBLE`** (counts toward 3-Rune Zot gate!).
  - **The Coven Library:** 4–6 guaranteed mid-to-high **Spellbooks / `0.35` Parchments** (especially Hexes, Alchemy, Summoning, Necromancy, Fire/Ice—honoring Frog's iconic 3rd-Realm book reward) + 1–2 **Branded Caster Staves**.

---

#### Branch C (v0.1): **Crystal Castle** — *Alternative 3rd-Rune Branch* (`BRANCH_CRYSTAL_CASTLE`)
*Grounded in `lib/edit/d_info.txt` `N:20:Crystal castle` (`Ethereal Dragon` `N:676` + `The Diamond Dragon` `N:1167` -> Diamond Edge).*

- **`branch-data.h` Metadata:**
  - **Parent / Entrance:** `BRANCH_DEPTHS`, spawns on **`Depths:1–Depths:2`**.
  - **Depth:** **3 floors** (`Crys:1`–`Crys:3`), `danger_level` equivalent to `Vaults:5` / `Slime:5` / `Depths:3` (`XL 20–25`).
  - **Rune:** **`RUNE_CRYSTAL` ("Crystal Rune")** — provides a thrilling **alternative 3rd Rune** to Vaults:5, Slime:5, or Abyss!
- **Map & Terrain Rules (`dat/des/branches/crystal_castle.des`):**
  - **Signature Gimmick — Translucent Crystal Walls (`DNGN_CLEAR_ROCK_WALL` / `DNGN_CLEAR_STONE_WALL`):** 75%+ of interior walls are **transparent glass/crystal**! Monsters see you across chambers (and you see them), making stealth, line-of-fire, reflection, **Bunker Shields**, and **Mirror-Master** prism placement decisive tactical tools.
  - **Shatterable Glass Partitions:** Heavy blunt attacks, *Shatter*, *Lee's Rapid Deconstruction*, or *Diamond Dragon* breath shatter thin crystal walls into flying shard bursts (`2d10` physical/AC-checked).
  - **Prismatic Curtains:** Opaque velvet curtains (`custom/velvet_curtain`) break LOS in key corridors—creating dramatic sightline pockets inside an otherwise transparent fortress.
- **Monster Roster (`mon-data.h`, DCSS `10 aut` math):**

| Monster | HD | HP | AC / EV | Speed | Core Attacks & DCSS Spells/Abilities |
|---|---|---|---|---|---|
| **Prism Golem** (`Crys:1–3`) | 15 | 135–160 | 20 / 6 | 9 | Construct (`rPois rN+++ rElec`); **Reflective Carapace** (reflects non-smite projectiles); *Crystal Spear* (mid-power). |
| **Glass Stalker** (`Crys:1–3`) | 14 | 80–95 | 8 / 18 | 12 | **Naturally Invisible** (`See Invis` check + `0.35` ghost tracking!); razor slash (`24` + bleed); *Blink*. |
| **Refraction Weaver** (`Crys:2–3`) | 16 | 95–115 | 10 / 14 | 10 | Places **Crystal Mirrors**; fires **Telegraphed 1-Turn Wind-Up Prism Beams** that bounce off crystal walls (sidestep the highlighted path!). |
| **Ethereal Dragon** (`Crys:2–3` mini-boss, `N:676`) | 19 | 175–205 | 15 / 14 | 10 | **Invisible + Pass-Wall** through crystal walls! *Dazzling Breath* (blind/confuse) + *Shadow-Light Bolt* (`3d18`). |
| **BOSS: The Diamond Dragon** (`Crys:3` Vault, `N:1167`) | 22 | **290** | **28 / 10** | **10** | Ancient reflective crystal wyrm (`Reflect`, `rF+ rC+ rElec+ rPois Will++++`). Attacks: `2× 34` claws + **Crystal Shard Aura** (capped 1×/turn retaliation). Abilities: **Crystal Breath** (3d24 physical/AC-reduced + shatters glass walls), **Telegraphed Prismatic Laser** (1-turn Wind-Up beam, `4d22` irresistible-split light/force — sidestep!), *Force Lance* (knockback into crystal walls). |

- **Capstone Rewards (`Crys:3` Crystal Sanctum):**
  - **`RUNE_CRYSTAL`** (valid 3rd Rune for Zot!).
  - Guaranteed unrandart **`Diamond Edge`** (high-damage vorpal/piercing blade ignoring 50% AC) OR **1–2 pieces of the *Archmage's Regalia* Set** + **Scroll of Acquirement** + `0.35` **Purified Mutation Catalyst**.

---

### 2.2 Full v0.2 & v0.3 Multi-Floor Branch Roadmap (From `d_info.txt`)

| Phase | Tier & Attachment | Branch (`d_info.txt`) | Floors | Gimmick & Guardian | Reward / Purpose |
|---|---|---|---|---|---|
| **v0.2** | Tier 1 (`D:5–8`, 1-of-2) | **Icky Cave** (`N:21`) | 2F | Acidic sludge/molds (`rCorr` test); **The Icky Queen** (`FINAL_GUARDIAN_909`) | Alchemy/evocables trove + corrosion-proof gear. |
| **v0.2** | Tier 1 (`D:6–8`, 1-of-2) | **Tidal Cave** (`N:33`) | 3F | Shifting water tides (Ice Bridge play); **Grendel** (`FINAL_GUARDIAN_431`) | Curing/XP potions + early jewelry vault. |
| **v0.2** | Tier 2 (`D:9–11`, 1-of-2 w/ Camelot) | **Troll Cave** (`N:36`) | 3F | Regenerating boulder-trolls & tight rubble; **Troll Boss** | Armourer shops + **Reforge Anvil**. |
| **v0.2** | Tier 3 (Lair S-Branch pool) | **Snow Castle** (`N:38`) | 4F | Doorless ice citadel, slippery floors, shard storms; **Utgard-Loke** | **Frost Rune** + *Paurnimmen* / Ice-Bridge loot. |
| **v0.2** | Tier 3 (Lair S-Branch pool) | **Lonely Mountain** (`N:23`) | 4F | Gold-piled drake caves where noise wakes wyrms; **Smaug** | **Hoard Rune** + Gozag gold hoard + *Arkenstone*. |
| **v0.2** | Tier 4 (`Vaults:2–3`) | **Anti-Magic Cave** (`N:16`) | 3F | Floor-wide silence/mana-dampening zones; **Golem Forgemaster** | **Golem Mech-Panoply Set** + Master Reforge Anvil. |
| **v0.2** | Tier 4 (`Depths:2–3`) | **Dark Cave** (`N:19`) | 3F | **Shrunk 3–4 tile LOS radius** + shadow undead; **Null, the Living Void** | **Shadowstalker Set** + Necro/Hexes unrands. |
| **v0.2** | Tier 4 (`Depths:3–4`) | **Dragon's Lair / Volcano** (`N:5`/`N:8`) | 4F | Lava lakes, obsidian/ice bridges, ancient wyrms; **Tiamat** | **Wyrm Rune** (alt 3rd Rune) + Multi-Hued Dragon Scales. |
| **v0.3** | Tier 5 (`Zot:1`) | **Numenor / Atlantis** (`N:11`/`N:41`) | 3F | Sunken temples, drowning whirlpools, storm titans; **Jormungand** | **Sunken Rune** + Artifact *Wrath*. |
| **v0.3** | Tier 5 (`Zot:2–3` / Pan) | **R'lyeh** (`N:13`) | 4F | Shifting non-Euclidean walls, **`0.34` Doom** stacking, Mutagenic Fog; **Great Cthulhu** | **Eldritch Rune** + Purified Mutation Catalyst + *Razorback*. |
| **v0.3** | Tier 5 (**Pantheon Vestibule** off `Depths:4`, 2-of-4) | **Mount Olympus** (`N:22`), **Asgard** (`N:39`), **Pyramidal Mound** (`N:34`), **Mount Meru** (`N:43`) | 3–4F each | Storm arena (**Zeus**), Frost Bifrost (**Odin**), Egyptian Tomb-gods (**Amun**), Lightning Devas (**Indra**) | **Pantheon Runes** (4) + **Olympian / Archmage Sets** + *Armour of Indra*. |
| **v0.3** | **Tier 6 (Post-Zot Ultimate)** | **Throne of Chaos** (`N:1` L99–100) | 2F | Unlocked **only** by carrying the **Orb of Zot** (or 5+ Runes) into Zot:5's Chaos Gate! F1: **Oberon, King of Amber** → F2: **The Serpent of Chaos** (`10 aut` multi-phase tactical arena, Wind-Up Chaos Beams, shifting terrain) | **"Chaos Ascended / Serpent Slayer"** prestige victory crown! |

### 2.3 Smaller Frog Set-Pieces → 1-Floor Timed Portal Vaults (Alongside `0.35`'s *The Gulch*)
- **Early (`D:3–9`):** *Warrens* (Fang), *Hideout / Man Cave* (Robin Hood / Untamo), *Labyrinth* (enriched Minotaur maze).
- **Mid-Late (`Vaults`/`Depths`):** *Chameleon Cave* (shapeshifter arena), *Eyrie* (Thorondor wind/flight arena), *The Mine* (mimics & creeping coins), *Battlefield* (cursed warzone), *Anti-Melee Cave* (ranged/caster puzzle), *Disaster Area* (Godzilla radioactive vault — gated behind `frog_parody` toggle).
- **Prestige Super-Extended (v0.3+):** *Frog Hell (Lucifer)* & *Heaven (Metatron)* as optional 15+ rune Ziggurat-tier trophy gauntlets.

### 2.4 Anti-Inflation Architecture, Birth World Presets & Victory Tiers
Adding real multi-floor branches without collapsing DCSS's tight difficulty curve requires **four interlocking guardrails**:

1. **Condensed Vanilla Spine (BCadren Principle):** Trim filler floors from core DCSS so total floor count stays razor-sharp even with Frog branches:
   - `Dungeon`: **12 floors** (down from 15; `Lair` on `D:7–9`, `Orc` on `D:8–10`, `Vaults` on `D:11–12`, `Depths` on `D:12`).
   - `Lair`: **4 floors** (down from 5); `Vaults`: **4 floors** (down from 5, Vaults:4 is the rune vault); `Depths`: **4 floors**.
2. **Mutually Exclusive Rotation Pools:** By default, each tier spawns a **subset** of its pool per run (Tier 1: 1-of-2; Tier 2: 1-of-2; Lair S-Branches: 2 Vanilla + 1 Frog; Pantheon Vestibule: 2-of-4). Total XP/loot available in a default run stays within **~105–115%** of vanilla DCSS while run-to-run variety skyrockets.
3. **3 Birth World Presets:**
   - **`Curated Rotation` (Default — Tournament/Ladder Standard):** Condensed spine + randomized rotation pools (2 Vanilla + 1 Frog S-branch, rotating early/mid/pantheon branches). Zero XP bloat, maximum replayability.
   - **`Frog-Forward`:** Guarantees *every* Frog S-branch and mid-tier branch spawns (replacing 1 vanilla S-branch so total branch count stays balanced) for players wanting maximum Frog flavor in a tight run.
   - **`Grand Atlas` (Unbounded Explorer Mode):** Spawns **all** Frog and Vanilla branches simultaneously in one run! Tagged `[Grand Atlas]` on morgues/leaderboards, with optional `+15%` Zot/Extended monster HD scaling so clearing extra branches doesn't trivialize Zot:5.
4. **3 Distinct Victory Tiers (Tracked Separately in Morgues & Ladders):**
   - **Standard Victory (3+ Runes):** Any 3 Runes (including *Bramble*, *Crystal*, *Frost*, *Hoard*, *Wyrm*) → Orb of Zot → Escape.
   - **Extended Victory (15+ Runes):** Conquer Vanilla + Frog Extended (*R'lyeh, Numenor, Pantheons*) → Escape.
   - **Chaos Ascended ("Serpent Slayer"):** Carry the Orb (or 5+ Runes) through `Zot:5`'s Chaos Gate → defeat **Oberon** and **The Serpent of Chaos** in the 2-floor **Throne of Chaos** → Escape.

---

## 3. v0.1 Roster & Systems — Concrete Implementation Numbers

### 3.1 Third Birth Axis: 10 Balanced Frog Personalities (`newgame-def.h`)
In FrogCrawl, character creation is **`Species × Background × Personality`** (default `Ordinary` = zero modifiers for purist runs). Every Personality has a **crisp upside AND a genuine DCSS trade-off**—no strict upgrades, no joke traps in v0.1 (except opt-in `[Challenge]` *Fragile*).

| # | Personality | Tag | Stats (S/I/D) | HP / MP Mod | Skill Aptitude Modifiers | Special Passive / Rule |
|---|---|---|---|---|---|---|
| 1 | **Ordinary** *(Default)* | `[Standard]` | `0 / 0 / 0` | `0 / 0` | None | Pure baseline DCSS experience. |
| 2 | **Mighty** | `[Martial]` | `+3 / -2 / -1` | `+10% / -10%` | `+1` Fighting, Armour, M&F/Axes; `-2` Spellcasting, Hexes | `+2` SH/ER relief (`-1` effective armor encumbrance). |
| 3 | **Shrewd** | `[Caster]` | `-2 / +3 / 0` | `-10% / +15%` | `+2` Evocations, Spellcasting; `-1` Fighting, Armour | `+1` Evocable power step; `-10%` wand/rod recharge delay. |
| 4 | **Hasty** | `[Tempo]` | `-1 / -1 / +2` | `-10% / 0` | `+1` Dodging, Short Blades, Ranged; `-1` Armour | **Move delay `0.9` aut** (10% faster steps); **Zot Clock ticks 20% faster** + `-1` Will pip early. |
| 5 | **Patient** | `[Defense]` | `+1 / +1 / -2` | `+15% / +10%` | `+1` Shields, Invocations, Stealth; `-1` Dodging | **Move delay `1.1` aut** (10% slower steps); `+2` AC, `+1` Will pip, +20% regen while resting. |
| 6 | **Sneaky** | `[Stealth]` | `-1 / 0 / +2` | `-10% / 0` | `+3` Stealth, `+1` Short Blades, Hexes; `-2` Armour, Shields | Noise emitted reduced by `20%`; `+15%` stab damage bonus. |
| 7 | **Pious** | `[Divine]` | `-1 / 0 / -1` | `0 / +10%` | `+3` Invocations; `-1` Weapons, Conjurations | **+25% piety gain**; starts knowing location of Temple on `D:4–7`; **cannot Altar Smash**. |
| 8 | **Chaotic** | `[Wild]` | `+1 / +1 / +1` | `0 / 0` | `+1` Spellcasting, Evocations; `-1` Shields | **Wild Magic 1** (+spell power, -spell success) + **5% chance** spells/hits trigger minor Xom-style chaos twist (bonus status/elemental shift); immune to Xom abandonment wrath if switching *to* Xom. |
| 9 | **Lucky** | `[Gambler]` | `-2 / -2 / -2` | `-5% / -5%` | `+1` All skills (`+1` flat) | Better loot/brand roll weight (`+15%` randart/acquirement quality) & `+5%` dodge/crit edge; poor base stats force creative gear adaptation. |
| 10 | **Fragile** | `[Challenge]` | `0 / +2 / +2` | **`-25%`** `/ +15%` | `+2` All Magic, Dodging, Stealth | High-risk glass-cannon challenge badge (`[Fragile]` icon on morgue/ladder); `+10%` XP gain. |

---

### 3.2 Five New v0.1 Species (YAML-Ready Specs for `dat/species/*.yaml`)

All 5 species are chosen specifically to occupy **empty mechanical niches in DCSS `0.35.0`** while staying clean for `SLOT_WEAPON_OR_OFFHAND` (`MUT_WIELD_OFFHAND`), `0.35` Talismans, and savefiles. *(Deferring Possessor, Sentient Ring, and Oozomorph to v0.2+ avoids mid-run dynamic slot-topology hazards in v0.1.)*

> **DCSS `0.35.0` `util/species-gen.py` Canonical YAML Skill Keys:** `xp`, `hp`, `mp_mod`, `wl`, `short_blades`, `long_blades`, `axes`, `maces_and_flails`, `polearms`, `staves`, `unarmed_combat`, `ranged weapons` *(space, not underscore)*, `throwing`, `armour`, `dodging`, `stealth`, `shields`, `spellcasting`, `conjurations`, `hexes`, `summoning`, `forgecraft`, `necromancy`, `translocations`, `shapeshifting`, `fire_magic`, `ice_magic`, `air_magic`, `earth_magic`, `alchemy`, `invocations`, `evocations`.

#### 1. **Hydra** (`SP_HYDRA`, *Kimchi Crawl Icon*)
- **Identity:** Multi-headed serpentine powerhouse that grows extra heads and amulet slots as it levels, trading away standard humanoid armor/weapons.
- **Base Stats:** `Str 11, Int 5, Dex 7` | **Level-up:** Str/Dex every 3 XL | **HP Mod:** `+2` | **MP Mod:** `-1` | **XP Apt:** `-1` | **Size:** `SIZE_LARGE`
- **Equipment Slots:** **No weapons, shields, boots, gloves, helms, or body armor.** Wears **Barding** (`SLOT_BARDING`), **Cloak**, **2 Rings**, and **Scales Amulet Slots:** starts with **1 Amulet** (4 heads), gains **+1 Amulet slot at XL 9** (6 heads) and **XL 18** (8 heads, max **3 Amulets**!).
- **Key Aptitudes (`0.35.0` keys):** `unarmed_combat: +2`, `fighting: +2`, `dodging: -2`, `armour: -1`, `stealth: -3`, `spellcasting: -2`, `alchemy: +1`, `shapeshifting: -2`.
- **XL Milestones:**
  - **XL 1:** 4 Heads (`4×` auxiliary bite attacks scaled by Unarmed Combat; biting triggers `0.35` UC delay, capped retaliation protection). Amphibious (`Swims`), `rPois`.
  - **XL 4 / 8 / 12 / 16 / 20 / 24:** Grows `+1` Head (up to 10 heads; at XL 27 title becomes *Lernaean Hydra* with passive regen `+1.0/turn`).
  - **Weakness:** Sharp-blade enemy crits (non-flaming/non-acidic? Or fire damage) temporarily **cauterize/sever** 1 head for 25 turns (`rF` mitigates cauterization; regrowth restores HP).

#### 2. **Goblin** (`SP_GOBLIN`, *BCadrenCrawl Icon*)
- **Identity:** The **Anti-Demigod**—flat, low stats that *never* grow on level-up, offset by blistering skill aptitudes and supreme divine devotion.
- **Base Stats:** `Str 7, Int 7, Dex 7` | **Level-up:** **NONE (`0` stat gain per XL!)** | **HP Mod:** `-2` | **MP Mod:** `0` | **XP Apt:** `+2` (fast leveling!) | **Size:** `SIZE_SMALL`
- **Equipment Slots:** Full humanoid slots (small-size weapon/armor restrictions like Kobold).
- **Key Aptitudes (`0.35.0` keys):** **`invocations: +5`**, `evocations: +3`, `stealth: +3`, `dodging: +3`, `short_blades: +3`, `ranged weapons: +2`, `fighting: +1`, `spellcasting: +2`, all magic schools `+1`, `armour: 0`.
- **XL Milestones:**
  - **XL 1:** **Devout Opportunist** (+20% piety gain; starts with `+1` free god-ability power scaling).
  - **XL 7:** **Scavenger's Eye** (automatically identifies potions/scrolls on pickup; +15% gold found).
  - **Cannot Altar Smash**? *No—can still Altar Smash to compensate for zero stat growth!* (Awesome emergent synergy between BCadren Goblin + Kimchi Altar Smashing!)

#### 3. **Fairy** (`SP_FAIRY`, *BCadrenCrawl Glass-Cannon Icon*)
- **Identity:** Tiny, frail winged sprite with a **damage-cap shield**—turns every fight into a hyper-tactical hit-count puzzle.
- **Base Stats:** `Str 3, Int 12, Dex 12` | **Level-up:** Int/Dex every 3 XL | **HP Mod:** **Special (`5` base HP, `+1` HP per 3 XL → max ~14 HP at XL 27!)** | **MP Mod:** `+2` | **XP Apt:** `0` | **Size:** `SIZE_TINY`
- **Equipment Slots:** **Rings (2), Amulet (1), Cloak/Scarf, Tiny/One-Handed Weapons & Staves ONLY** (no body armor, shields, helms, gloves, boots).
- **Key Aptitudes (`0.35.0` keys):** `dodging: +4`, `stealth: +4`, `spellcasting: +3`, `air_magic: +3`, `hexes: +3`, `conjurations: +2`, `translocations: +3`, `fighting: -3`, `armour: -4`.
- **Core Mechanics (Adapted cleanly to `0.35`):**
  - **Gossamer Ward (Damage Cap):** Any single incoming hit dealing `<= 25` raw damage deals **1 HP**; hits `26–55` deal **2 HP**; massive bursts `> 55` deal **3 HP** (preventing cheap 1-shots from normal attacks while preserving genuine danger from multi-hitters, torment, clouds, and Zot orbs!).
  - **Fey Flight:** Permanent flight; **Flat `1–2` MP discount** on Level 1–4 spells (minimum 1 MP).
  - **Weakness:** Poison/clouds/multi-hitters (Hydras, bees, torment, miasma) chew through tiny HP pools fast—demands sharp tactical evasion.

#### 4. **Beholder** (`SP_BEHOLDER`, *FrogComposband Crown Jewel*)
- **Identity:** Floating multi-eyed arcane orb wielding **eyestalk ring-magic** and innate tactical gazes, wearing zero traditional armor.
- **Base Stats:** `Str 6, Int 13, Dex 8` | **Level-up:** Int every 2 XL | **HP Mod:** `-1` | **MP Mod:** `+3` | **XP Apt:** `-1` | **Size:** `SIZE_MEDIUM`
- **Equipment Slots:** **No weapons, shields, body armor, helms, gloves, boots, or cloaks.** Instead wears **6 Rings** (eyestalks!) + **1 Amulet** (central eye focus).
- **Key Aptitudes:** Spellcasting `+3`, Conjurations `+3`, Hexes `+3`, Alchemy `+2`, Evocations `+2`, Dodging `+1`, Fighting `-2`, Armour `-4`, Stealth `0`.
- **XL Milestones (Innate Eyestalk Gazes — `a` Abilities costing MP, scaling with Spellcasting/XL):**
  - **XL 1:** Permanent **Flight**, **`See Invisible`**, **Central Gaze** (short-range beam: `Slow` / `Confuse`, Will check).
  - **XL 5:** **Telekinetic Eye** (pulls or pushes target 2 tiles — combos with water/lava/traps!).
  - **XL 10:** **Anti-Magic Gaze** (applies 5-turn *Antimagic* + suppresses 1 enemy enchantment in a beam).
  - **XL 16:** **Disintegration Ray** (high-damage beam that **destroys rock/crystal walls** — destroys Crystal Castle sightlines!).

#### 5. **Dragon (XL-Evolving Hatchling)** (`SP_FROG_DRAGON`, *FrogComposband + `0.35` Gale Centaur Pattern*)
- **Identity:** Play as a **true quadrupedal Dragon** (not a humanoid Draconian) that physically evolves across 4 life stages and chooses a **Draconic Aspect at XL 5** using DCSS `0.35`'s Gale Centaur branching code!
- **Base Stats:** `Str 10, Int 8, Dex 6` | **Level-up:** Str/Int every 3 XL | **HP Mod:** `+1` (scaling to `+3` at XL 18!) | **MP Mod:** `+1` | **XP Apt:** `-2` | **Size:** Starts `SIZE_SMALL` → `MEDIUM` (XL 7) → `LARGE` (XL 15) → `GIANT` (XL 22)
- **Equipment Slots:** **No weapons, shields, body armor, gloves, boots, or helms.** Wears **2 Rings + 1 Amulet + Dragon Barding** (at XL 7+); natural **Dragon Scales AC** scales automatically (`+1 AC` per 2 XL, up to `+15` base AC + aspect bonus).
- **Key Aptitudes:** Unarmed `+2`, Fighting `+2`, Spellcasting `+1`, Evocations `0`, Dodging `-2`, Stealth `-3`, Armour `-1`, plus `+3` in chosen Aspect school!
- **XL Milestones (`0.35` Gale Centaur Branching Evolution Pattern):**
  - **XL 1 (Hatchling):** Claw/Bite UC attacks, minor elemental puff breath (`a` ability, 4-turn cooldown).
  - **XL 5 (Aspect Evolution — Player Choice or Highest Skill, 4 Frog Dragon Lines):**
    - **Red / Fire Wyrm:** `rF++`, Fire Magic `+3`, *Fireball Breath* (leaves flame clouds).
    - **White / Frost Wyrm:** `rC++`, Ice Magic `+3`, *Glacial Breath* (freezes water/lava into Ice Bridges!).
    - **Gold / Storm Wyrm:** `rElec`, Air Magic `+3`, *Arc-Lightning Breath* + `+2` extra scale AC.
    - **Shadow / Chaos Wyrm:** `rN+`, Necro/Hexes `+3`, *Miasma/Chaos Breath* (inflicts `0.34` Doom/debuffs).
  - **XL 12 (Mature Dragon):** Gains **Permanent Flight** + Wing Buffet (adjacent knockback `a` ability).
  - **XL 20 (Ancient Wyrm):** Breath upgrades to **Great Wyrm Breath** (piercing 3×3 cone), gains `+1` innate `Will` pip and `rCorr`/`rPois` partial scales.

---

### 3.3 Two New v0.1 Backgrounds (`dat/jobs/*.yaml`)

1. **Noble** (`JOB_NOBLE`, *BCadrenCrawl Icon*):
   - **Starting Location:** Spawns on Turn 1 inside a **private 1-floor *Noble's Bazaar*** (connected via one-way stairs to `D:1`) stocked with **3 curated starter shops** (Armoury, Arcane/Evocables, General/Jewelry) and **`320` starting gold** + basic dagger/robe!
   - **Skills:** `+1` Fighting, `+1` Dodging, `+1` Spellcasting (flexible blank slate).
   - **Design Appeal:** Let players hand-craft their exact Run-1 loadout (dual-wielding kit, branded staff, sling+shield, or talisman) with zero early RNG drought.
2. **Mirror-Master** (`JOB_MIRROR_MASTER`, *FrogComposband Crown Jewel*):
   - **Starting Kit:** Robe, Dagger, `2` Scrolls of Blinking, **Starter Spellbook of Reflection**:
     - *Create Mirror* (L1 Translocations/Forgecraft — places a fragile reflective **Magic Mirror** on an adjacent floor tile, max 3 active; mirrors block movement softly or refract beams).
     - *Seeker Ray* (L2 Conjurations — fires a laser that **ricochets off your Magic Mirrors** to hit enemies around corners or double-tap targets for `+35%` damage!).
     - *Mirror Swap* (L3 Translocations — instantly swap places with any visible Magic Mirror, shattering it in a dazzling flash that blinds adjacent enemies!).
     - *Shatter Mirror* (L4 Conjurations/Alchemy — detonates all visible mirrors into `3×3` glass-shard bursts!).
   - **Skills:** `+3` Conjurations, `+3` Translocations, `+2` Spellcasting, `+1` Dodging.
   - **Synergy:** Insanely fun in **Crystal Castle** (bouncing rays off natural glass walls!) and pure DCSS tactical positioning heaven.

---

### 3.4 v0.1 Core Mechanics Specifications

1. **Generalized `SLOT_WEAPON_OR_OFFHAND` (`MUT_WIELD_OFFHAND`) Dual-Wielding + Retaliation Cap (BCadren + `0.35` Coglin Plumbing):**
   - Any standard bipedal species (plus 2H Ogre in v0.2) can wield **two 1H weapons** (or `1H + Sai`, or `1H + Shield`, or `2 Shields` for pure defensive juggernaut!) via `equipment-slot.h`'s **`SLOT_WEAPON` + `SLOT_OFFHAND` (`SLOT_WEAPON_OR_OFFHAND`)** gated by `MUT_WIELD_OFFHAND: 1`.
   - **Attack Timing:** Both weapons swing sequentially; total attack delay = `max(main_delay, off_delay) + offhand_penalty`, where `offhand_penalty = max(0.2, 0.7 - 0.025 * avg_weapon_skill)` auts. Punishing at 0 skill (`+0.7` auts), smooth and deadly at high skill (`14–20`).
   - **Once-Per-Turn Retaliation Cap:** Passive monster retaliation effects (acid splash, fire/elec/shard auras, spines) trigger **at most once per player action**, preventing multi-strike dual-wielders and Hydras from suiciding on acid blobs or Diamond Dragon auras.
   - **2H Parity:** Two-handed weapons roll **+1 bonus randart property slot** (and retain higher base damage/cleave), keeping 2H builds competitive against dual-wield + shield hybrids.
2. **Kimchi Altar Smashing (High-Risk Atheism):**
   - Praying (`p`) on any god's altar while **godless** offers **`(S)mash the altar`** (with confirmation prompt).
   - **Effect:** Destroys the altar, creates loud noise (`20`), spawns 1–2 angry low/mid divine defenders scaled to depth (or brief minor wrath), and increments `you.altars_smashed` (capped at **12** for bonus scaling).
   - **Reward:** Every **2 unique altars smashed** grants `+1` permanent stat bonus (`+1` to Str/Int/Dex cycling, up to `+6` total) + `+1` innate `Will` pip at 6 altars + `Scroll of Acquirement` at 10 altars! Worshipping any god later immediately forfeits all smashed-altar bonuses.
3. **Pakellas, God of Gadgets (`GOD_PAKELLAS`, Reworked for `0.35` Zero-Decay Piety):**
   - **Theme:** Restored Kimchi/legacy Evocations god updated to DCSS `0.35`'s **zero piety decay / zero gift-cost** rules.
   - **Conducts:** Gains piety from killing foes with evocables or exploring while carrying charged devices; **hard-forbids** casting high-level destructive magic? *No—keeps simple:* **disables natural MP regeneration** (classic Pakellas identity!), compensated by `MP-on-kill` and **Supercharged Evocables**.
   - **Piety Powers (`*` to `******`):**
     - `*` **Quick Charge:** Passively recharges XP-evocables 40% faster + `+25%` Wand/Evocable power.
     - `**` **Device Surge (Active, costs MP):** Next wand/evocable fires at `+50%` power + double beam width/pierce.
     - `***` **Tinker's Gifts (Automatic, 0 piety cost):** Periodically gifts rare wands, boxes of beasts, condenser vanes, and **FrogCrawl Prototype Rods** (rechargeable elemental/utility rods!).
     - `****` **Overclock:** Empowers a chosen evocable permanently (+1 tier) once per 2 stars.
     - `*****` **Supercharge Rod / Prototype:** Grants an exclusive **Arcane Prototype Device** (choose *Lightning Cannon*, *Gravity Well*, or *Aegis Field*).
4. **6 Branded Caster Staves (BCadren + CrawlBand Shared Vocabulary):**
   - Magical staves can spawn with 1 of 6 functional brands: **`Warped`** (spells become smite-targeted within range 5, +1 MP cost), **`Scoped`** (+2 spell range), **`Flayed`** (melee/spell hits apply 1 stack of *Immunity Shredding*), **`Shielded`** (grants `+6` SH scaled by Evocations/Spellcasting), **`Energetic`** (`-1` MP on L3+ spells), **`Chaos-Weaving`** (15% chance spells gain a chaotic bonus rider).
5. **Ranged Sweet-Spot, Ricochet Slings & Piercing Crossbows (BCadren):**
   - Ranged launchers deal **`+15%` bonus damage at range `3–5`** (sweet spot at distance `4`) and `-15%` at point-blank (`1`), rewarding tactical spacing and weapon swaps.
   - **Slings:** 35% chance on hit to **ricochet** to another hostile within 3 tiles for 70% damage.
   - **Crossbows:** Naturally **pierce** through 1 target (Triple Crossbow fires 3 weaker bolts in a fan).
   - **Mangonels** (Large+ species / Ogres / Trolls): Hurl boulders causing `3×3` blinding dust clouds + knockback.
6. **Bunker Shields, Trade-Off Curses & Immunity Shredding (Shared CrawlBand DNA):**
   - **Bunker Shield Ego (`SPARM_BUNKERING`):** Active `a` ability (15-turn cooldown) raises a temporary 8-turn **Stone Barricade** on an adjacent floor tile (never boxes the player in).
   - **Sai (Weapon/Shield Hybrid):** Short Blade that grants `+5` to `+9` SH scaled by Short Blades skill when wielded in offhand or mainhand.
   - **Trade-Off Curses:** Cursed items are *unequippable* only until cleansed via `Scroll of Bless/Uncurse`, OR carry **high-risk/high-reward negative artifact mods** (e.g., `+6` slaying with `*Corrode`, or `+2` Archmagi with `-Scroll`) that players intentionally choose to wear!
   - **Immunity Shredding:** Dedicated poison/elemental builds (*Flayed* staves, *Venom-Shred* brand, *Viper's Fang* unrand) apply `shred` stacks (max 3), lowering enemy `rPois`/`rF`/`rC` immunity by 1 pip so specialists never hit unbreakable endgame walls.
   - **Dynamic Terrain Bridges:** Cold spells of L4+ (`Freezing Cloud`, `Ozocubu's Refrigeration`, `Glacial Breath`) freeze shallow/deep water into 12-turn **Walkable Ice Bridges**; Cold/Water spells cool lava into temporary **Obsidian Floor**.
7. **4 Multi-Piece Artifact Sets (Shared CrawlBand Signature DNA — Adapted to DCSS Math):**
   - **Golem Mech-Panoply (3 pcs: Helm, Plate, Gauntlets — *Anti-Magic Cave / Vaults / Camelot*):**
     - `2pc`: `+4 AC`, `rCorr`, `rF+`; `3pc`: `+8 AC`, `+20 Max HP`, **Clarity/Stun immunity**, `Bunker` active cooldown halved.
   - **Archmage's Regalia (3 pcs: Branded Staff, Robe, Hat — *Witch Wood / Crystal Castle / Elf*):**
     - `2pc`: `+3 Int`, `+10% Max MP`, `Wiz`; `3pc`: **Archmagi** (+15% spellpower), `+1` MP regen, `Will+`.
   - **Olympian Aegis (3 pcs: Spear/Trident, Mirror/Kite Shield, Cloak — *Camelot / Shoals / Olympus*):**
     - `2pc`: `+4 Slay`, `rElec`, `Reflect`; `3pc`: `+4 EV`, `rC+`, **Lightning Retaliation** (1×/turn).
   - **Shadowstalker's Kit (3 pcs: Dagger, Leather Armour, Boots — *Witch Wood / Dark Cave / Depths*):**
     - `2pc`: `Stlth++`, `See Invis`; `3pc`: `+5 EV`, `+20%` stab bonus, **Shadow Step** (short-range blink on backstab kill, 8-turn cooldown).
8. **Reforge Anvils (FrogComposband Gold/Randart Sink):**
   - Fixed dungeon features spawning in **Camelot:3**, **Orc:2**, **Depths:3**, and **Vaults:4**.
   - Spend **Gold (`500`–`1500g`)** (or sacrifice 2 unwanted randarts) to **Reforge** an existing artifact/branded item: keeps the base item type, upgrades enchantment (`+1` to `+2`), and lets you **Pick 1 of 3** new ego/property rolls—zero scumming, huge mid/late-game excitement!

---

### 3.5 Four v0.1 Sprints (`dat/des/sprint/*.des`) & Four Birth Toggles

#### 4 v0.1 Sprints (15–30 Minute Showcase Runs)
1. **The Pits** (`sprint_pits` — *DCSS + CrawlBand Classic*): Sealed tactical arenas testing FrogCrawl's generalized dual-wielding, Bunker Shields, and Branded Staves.
2. **Line Sprint / The Iron Corridor** (`sprint_line` — *Relentless 1-Tile Gauntlet*): Pure linear gauntlet where Ranged Sweet-Spot, Ricochet Slings, and Mirror-Master rays shine.
3. **Camelot Siege** (`sprint_camelot` — *FrogCrawl Signature Sprint*): Compact 1-floor fortress assault featuring War Banners, Jousting Knights, a mid-run Reforge Anvil, and a boss showdown with **Arthur Pendragon**.
4. **Serpent's Spire** (`sprint_serpent` — *Compressed 10-Floor FrogCrawl Mini-Run*): Accelerated XP/loot vertical climb touching *Camelot → Witch Wood → Crystal Castle → Zot → Mini-Serpent of Chaos* in 25 minutes!

#### 4 Core Birth / RC Toggles (Clean, Non-Fragmenting)
1. **World Layout Preset:** `Curated Rotation` *(Default)* | `Frog-Forward` | `Grand Atlas` *(all branches)*.
2. **Attacks of Opportunity (AoO):** `On` *(DCSS `0.35` Default)* | `Off` *(Classic `0.28` / Kimchi feel)*.
3. **Zot Clock:** `Standard` *(Default)* | `Relaxed (2×)` | `Off` *(for leisurely Grand Atlas exploration)*.
4. **Frog Flavor / Pacing:** `Curated Fantasy` *(Default)* vs. `Classic Parody` *(enables Disaster Area / Godzilla & classic Frog Easter-egg uniques)* + optional `Coffee-Break Pacing` *(1.5× XP & condensed 2-floor sub-branches for 60-minute full runs)*.
