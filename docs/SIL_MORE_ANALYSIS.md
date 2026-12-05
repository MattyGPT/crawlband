# Sil-Morë × CrawlBand: Licensing Audit & Clean-Room Mode Architecture (*Crown of Ash*)

**Status:** Engineering & Licensing Design Study · **Target Engine:** CrawlBand (`7.3.pipari.5`+)

This document evaluates **`k0rtesss/Sil-More`** (a fork of *Sil* / *Sil-Q*) for potential inspiration or integration with **CrawlBand**, establishing strict legal/licensing boundaries and proposing a clean-room, completely isolated standalone game mode (**Crown of Ash**) that unites Sil-Morë's signature tactical pillars with CrawlBand's modern SDL2, WebAssembly/PWA, and Sprint architecture.

---

## 1. License & Provenance Audit (`k0rtesss/Sil-More` vs. CrawlBand)

Before designing any code or asset workflow, every upstream component must be audited for license compatibility with CrawlBand's repository (`COPYING`).

### 1.1 Source Code License Incompatibility

| Dimension | `k0rtesss/Sil-More` | CrawlBand (`COPYING`) | Verdict |
|---|---|---|---|
| **Core License** | **GPL v2** (`LICENSE.md`) | Mixed **GPL v2 + ~70 legacy 1997 non-commercial Angband files** (inherited via FrogComposband / FroxComposband) | **INCOMPATIBLE** for direct code copying |
| **Game Text & Quests** | GPL v2 + Tolkien First Age setting/proper nouns | Original + FrogComposband data files | **DO NOT COPY** |

- **Why direct copying is blocked:** CrawlBand still contains roughly 70 legacy 1997 Angband source files governed by the original Ben Harrison non-commercial license clause, which is incompatible with pure GPL v2 (`GPLv2` forbids adding "not for commercial distribution" restrictions). Copying GPL v2 C source code, structs, formulas, or quest text from `Sil-More` into `crawlband` would violate GPL v2's copyleft conditions.
- **Tolkien First Age IP:** `Sil` / `Sil-More` draws heavily on *The Silmarillion* (Angband's Iron Crown, Silmarils, Morgoth, Valar, Sindarin/Quenya lore). Any clean-room mode inside CrawlBand must use **100% original setting names, lore, abilities, and prose**.

### 1.2 Art & Audio Asset Provenance Audit

Inspecting `Sil-More`'s asset attribution files (`lib/xtra/graf/copying.txt` and `lib/xtra/sound/copying.txt`) confirms that its graphics and audio bundles **must not be redistributed or copied** into CrawlBand:

- **Commercial itch.io Tile & UI Packs (Strictly Off-Limits):** `Sil-More` bundles purchased/commercial-license itch.io packs (including works by **Wolffius**, **Pine Druid**, **Backterria**, **Ninjikin**, and **LeoHPaz**). Those licenses do not grant open-source redistribution rights to third-party forks or public Git repositories.
- **Exclusive / Commissioned Music (Strictly Off-Limits):** `Sil-More`'s soundtrack includes exclusively commissioned / non-CC0 tracks (e.g., **sinefabula**, **West Wind**). None of these files may enter CrawlBand.

### 1.3 What IS 100% Permissible

1. **Clean-Room Original Mechanics Inside CrawlBand:** Game rules, genres, tactical concepts, and mathematical design patterns (low-number combat, skill trees, noise propagation, morale states, smithing forges, connected metaruns) are uncopyrightable ideas. Implementing them **from scratch** in clean-room C using CrawlBand's own data structures, original prose, and **CC0 1.0** art/audio is 100% legally sound.
2. **Upstream CC0 Assets Taken Directly from Source:**
   - CrawlBand's existing **2,228 audited CC0 1.0 tiles** (`2,199` DCSS `0.35.0` + `29` bespoke sprites) and **original CC0 procedural PCM / Web Audio synthesizer** (`src/sdl2-audio.c`, `site/js/audio.js`).
   - Upstream **Kenney.nl RPG Audio (CC0 1.0)** fetched directly from `kenney.nl` (never redistributed via `Sil-More`'s mixed folder) if sampled SFX are ever desired alongside procedural synthesis.
3. **Separate Standalone GPL v2 Sibling Binary (Alternative Path):** If a contributor ever wanted to ship an actual `Sil-More` port with SDL2/WASM ergonomics, it would have to live in a **separate GPL v2 repository and separate binary**, never linked into CrawlBand's mixed-license C binary.

---

## 2. Clean-Room Mode Concept: *Crown of Ash* ("Sil-Morë × CrawlBand")

Rather than altering CrawlBand's flagship 43-dungeon FrogComposband campaign, **Crown of Ash** is designed as a **completely isolated standalone mode** (similar in isolation to CrawlBand's Sprint engine `src/sprint.{h,c}`, launched via birth menu, `crawlband -M chronicle`, or `crawlband.org/play?mode=chronicle`).

### 2.1 Total Campaign Isolation

- **Zero Impact on Standard Campaign:** Standard campaign saves, balance tables, `r_info.txt`, and 43 dungeons remain 100% untouched.
- **Dedicated Save & Metarun Storage:**
  - Active run savefile: `save/chronicle_<player>.sav` (isolated slot, never overwrites Standard or `sprint_<slug>` saves).
  - Persistent chronicle state: `save/chronicle_metarun.dat` (versioned, checksummed compact binary/text ledger storing world-state persistence across deaths and victories, with a 1-click "Fresh Chronicle" reset option).

### 2.2 Seven Core Pillars (Clean-Room Fusion)

1. **Connected Metaruns (`chronicle_metarun.dat`)**
   - Multiple expeditions share a single evolving fortress descent:
     - **Persistent Shortcuts:** Unsealing iron sluice-gates or beacon lifts on Floors 3, 6, and 9 unlocks faster descent routes for subsequent delvers.
     - **Discovered Forges:** Reigniting an ancient Hearth Forge preserves its hearth-ember state (and any unlocked masterwork blueprints) across runs.
     - **Lore Seals & Echoes:** Reading inscribed monoliths permanently unlocks tactical lore entries and reveals hidden vault mechanisms for future runs.
     - **Fallen Hero Heirloom Recovery:** When a delver falls, one signature forged or equipped piece becomes a **Bound Heirloom** guarded by the slayer (or a spectral echo on that floor), recoverable by the next expedition.

2. **Low-Number Tactical Combat**
   - Compact, readable numbers (HP in the `20–120` range; attack/evasion rolls in single/double digits) so every `+1` bonus, corridor chokepoint, and positioning choice matters:
     - **Excess-Accuracy Crits:** Every margin of `accuracy - evasion` past threshold steps adds bonus damage dice (making accuracy buffs and flanking devastating without opaque percentage bloat).
     - **Flanking & Surrounded Penalties:** Adjacent enemies apply cumulative evasion penalties; positioning in doorways and corridors protects flanks.
     - **Polearm Reach, Charging & Retreating:** Spears/halberds strike at 2-tile range or intercept charging foes; moving directly toward an enemy triggers a momentum **Charge** bonus, while stepping back into clear terrain enables tactical **Exchange / Disengage** footwork.

3. **Classless XP-as-Currency 8-Skill Tree + Tactical Abilities**
   - No rigid class lock or exponential character-level curve. Earned XP is spent directly at any safe turn to raise 8 core skills (with escalating triangular costs) and unlock crisp, build-defining passive/active **Abilities**:
     1. **Melee** (cleave, momentum charge, riposte, polearm control)
     2. **Archery** (snap shot, crippling shot, volley, point-blank poise)
     3. **Evasion** (flank guard, dodging roll, sprinting disengage, light-armor grace)
     4. **Stealth** (shadow-step, ambush strike, muffled stride, vanish around corners)
     5. **Perception** (keen hearing, trap intuition, secret-door sense, weak-spot sight)
     6. **Will** (iron resolve, fear ward, song resilience, focus regeneration)
     7. **Smithing** (weaponcraft, armorcraft, jewelcraft, heirloom temper, enchantment runes)
     8. **Song** (sustained resonance, woven dual-chord, crescendo burst, silence break)

4. **Stealth, Noise Propagation, Light Radius & Monster Morale**
   - Every action emits a discrete **noise radius** (metal armor clank, door creak, combat clash, echoing shout) propagated via a lightweight flood-fill distance map over passable tiles.
   - **3-State Monster Awareness & Morale:**
     - **Unwary** (sleeping / patrolling; vulnerable to Stealth ambush multipliers)
     - **Alert** (investigating last heard noise or flickering torchlight edge)
     - **Hostile / Shaken / Routing** (morale breaks when leaders fall, allies rout, or dread songs land)
   - **Direct CrawlBand Visual Synergy:** Plugs straight into CrawlBand's existing **HD-2D warm torchlight glow**, **120ms LOS cross-fades** (`src/sdl2-tiles.c`), **compact monster status badges**, and **floating VFX popups** (`ALERT!`, `ROUTING`, `AMBUSH!`) — giving immediate visual clarity with zero extra UI clutter.

5. **Channeled Sustained Songs**
   - Extends CrawlBand's existing **M2B Sustained Buffs** architecture (`src/crawlband_ux.c`) into active modal themes (e.g., *Hymn of Lanterns*, *Dirge of Stillness*, *Chant of Iron*, *Ballad of Swiftness*) that drain Focus/Voice per turn while projecting aura effects across LOS.
   - **Audio Synergy:** Hooks directly into CrawlBand's original **CC0 procedural audio synth** (`src/sdl2-audio.c`, `site/js/audio.js`) to play subtle, opt-in harmonic chords when starting, weaving, or breaking a song.

6. **In-Dungeon Smithing Forges**
   - Rare multi-use **Hearth Forges** allow players with **Smithing** skill to craft bespoke weapons, shields, mail, and rings on the spot (trading XP/Voice + forge uses for custom weight, protection, accuracy, and runic traits).
   - **UX Synergy:** Reuses CrawlBand's existing **`equip_sim_diff()`** live gear comparison panel so players immediately see exact evasion, noise, encumbrance, and dice-margin deltas before committing a forge use.

7. **Throne Room Crown-Heist & Escape-to-Surface Win Condition**
   - Floor 10 houses the **Ashen Throne**, guarded by the Sovereign and royal court.
   - Victory requires **prying one or more Ash-Shards from the Crown** (escalating alarm, pursuit, and collapsing corridors with each shard taken!) and **escaping back up to the surface gate** alive — creating a tense two-act descent-and-escape arc that finishes in 30–60 minutes.

---

## 3. Three-Phase Isolated Implementation Plan

To protect CrawlBand's stability and release cadence, *Crown of Ash* is structured into three incremental, independently testable milestones:

### Phase 1 — Playable Vertical Slice (10 Floors, Single Run)
- **Scope:** New isolated module pair `src/chronicle.{h,c}` + pure-ASCII data directory `lib/edit/chronicle/` (separate monsters, items, abilities, and forge recipes; Check 9 added to `scripts/validate_data.py`).
- **Systems:**
  - Low-number combat resolver (accuracy-evasion dice margin, flanking, reach, charge).
  - Classless 8-skill XP spending screen + 24 foundational abilities (3 per skill).
  - Noise flood-fill + 3-state awareness (`Unwary` / `Alert` / `Hostile`) + basic morale routing.
  - 10-floor fortress generator ending at the Ashen Throne Room with Crown-Heist & Surface Escape victory condition.
- **Deliverable:** Playable end-to-end via `crawlband -M chronicle` with full Clang ASan/UBSan + SDL2/GCU/WASM smoke tests.

### Phase 2 — Connected Metarun Layer (`chronicle_metarun.dat`)
- **Scope:** Persistent chronicle ledger with atomic write/rename + version header + checksum.
- **Systems:**
  - Unlockable floor shortcuts (Floors 3 / 6 / 9), persistent Hearth Forge ignition & blueprint unlocks, and Lore Seal progression.
  - **Fallen Hero Heirloom** spawning on death & recovery mechanics on subsequent runs.
  - Full **In-Dungeon Smithing Forge UI** wired to `equip_sim_diff()` and **Channeled Sustained Songs** wired to procedural audio chords.
  - Chronicle History & Memorial screen (showing past delvers, heirlooms forged, shortcuts opened, and escape times).

### Phase 3 — CrawlBand Crossover Flavor & Full Multi-Platform Polish
- **Scope:** Bring CrawlBand's unique identity into *Crown of Ash* without diluting its tight math:
  - Curated **Exotic Ancestries** (e.g., *Stonekin*, *Shadow-Fey*, *Drakeborn*, *Clockwork Sentinel*) balanced for the low-number skill budget.
  - Full **Browser WASM & Offline PWA** integration (`crawlband.org/play?mode=chronicle`), dedicated **Touch HUD preset** (Stealth / Song / Forge quick-actions), and **Steam Deck / Gamepad** button hints in the Context-Aware Action Hint Strip.
  - Dedicated Compendium tab on `crawlband.org/catalog` driven automatically by `scripts/build_catalog.py`.

---

## 4. Guardrails & Non-Negotiables

- **Zero GPL v2 contamination:** Never copy code, structs, or prose from `k0rtesss/Sil-More`, *Sil*, or *Sil-Q*.
- **Zero commercial/non-CC0 art or audio:** Only CrawlBand's audited CC0 1.0 tileset (`lib/xtra/dcss32/`), original CC0 bespoke sprites, original CC0 procedural audio, or directly sourced CC0 1.0 upstream packs (e.g., Kenney.nl).
- **Zero regressions to Standard Campaign & Sprints:** All *Crown of Ash* state lives behind `chronicle_active()` guards and dedicated `chronicle_*` save files, preserving 100% backward save compatibility (`v7.3.2`–`v7.3.5`).
