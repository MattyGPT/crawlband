# How to Play CrawlBand — Your First 30 Minutes

Welcome to **CrawlBand**! Whether you are a longtime Angband/FrogComposband veteran, a Dungeon Crawl Stone Soup player, or brand new to traditional roguelikes, this guide will get you exploring, fighting smart, and surviving your first runs within minutes.

---

## 1. Install, Build & Launch

### Play Instantly in Your Browser or Install Offline (PWA)
Open **[https://crawlband.org/play](https://crawlband.org/play)** to run the full 5-pane HiDPI WebAssembly edition directly in Chrome, Firefox, or Safari:
- **Offline PWA Support:** Click **`Install App`** in the top HUD (or Safari *Share → Add to Home Screen* on iOS/iPadOS) to install CrawlBand for **100% offline play** — caching the WASM engine, all **2,228 CC0 32×32 tiles**, and all 8 Sprints locally.
- **Persistent Local Saves:** Progress saves directly to browser **IndexedDB** (`Ctrl+S` anytime), and the **Saves** HUD button lets you **Export / Import** portable backup files across devices.
- **Instant Tiles ↔ ASCII (`F10`) & Modes/Sprints Switcher:** Tap `F10` anytime to toggle tiles/ASCII, or switch between Standard CrawlBand and all **8 Sprints & Micro-Games** with isolated `sprint_<slug>` saves.
- **Steam Deck, Gamepads & Mobile Touch:** Plug in any controller (`SDL_GameController` / Web Gamepad) or play on a phone/tablet with the adaptive **Touch HUD** (8-way thumb compass, Melee/Caster/Ranged presets, pinch-to-zoom). See **[`docs/STEAM_DECK.md`](STEAM_DECK.md)** for native Steam Deck setup and the full controller chord chart!

> **Brand new to CrawlBand?** Try the 10-minute **Beam & Bowling** interactive tactics dojo right in your browser at **[crawlband.org/play?sprint=dojo](https://crawlband.org/play?sprint=dojo)** (or `./build/crawlband -msdl2 -S dojo`) — it hands you curated gear to master Wind-Up Beams, Bunker Shields, Blunt Knockback-Bowling, Ricochet Slings, Elemental Bridges, and Venom Shred! See **[Sprints & Micro-Games (`docs/SPRINTS.md`)](SPRINTS.md)** for all 8 short-form modes.

### Omarchy / Arch Linux
- **One-line install & update *(no `sudo`, adds `Super + Space` app launcher icon)*:**
  ```sh
  curl -fsSL https://crawlband.org/install.sh | sh
  ```
  Once installed, hit **`Super + Space`**, type **CrawlBand**, and launch directly into the 5-pane HiDPI SDL2 workstation (or run `crawlband` from any terminal). Re-run the same command anytime to update to `v1.3.2`+.
- **Native Arch package (`.pkg.tar.zst`):** Download `crawlband-bin-1.3.2-1-x86_64.pkg.tar.zst` from [GitHub Releases](https://github.com/MattyGPT/crawlband/releases/latest) and run `sudo pacman -U crawlband-bin-*.pkg.tar.zst`.
- **AUR (`crawlband-bin`, automatic `omarchy-update`):** `omarchy-pkg-aur-add crawlband-bin` *(once published; see `deploy/AUR.md`)*.

### Prebuilt Desktop Binaries (`v1.3.2` — Linux, Windows, macOS)
Grab the latest Linux tarball, Windows zip, or macOS bundle from [GitHub Releases](https://github.com/MattyGPT/crawlband/releases/latest), extract, and run `crawlband`.

### Building from Source (Linux / CMake)

```sh
# Arch / Omarchy
sudo pacman -S cmake gcc sdl2 sdl2_ttf libpng ncurses

# Debian / Ubuntu
sudo apt-get install cmake gcc pkg-config libsdl2-dev libsdl2-ttf-dev libpng-dev libncurses-dev

# Configure & compile
cmake -B build
cmake --build build -j
```

Launch from the repository root:

```sh
# Flagship HiDPI 5-pane SDL2 desktop client (default when a display is present)
./build/crawlband -msdl2

# Classic ncurses terminal client
./build/crawlband -mgcu
```

---

## 2. Mastering the 5-Pane HiDPI SDL2 Workstation

CrawlBand launches into a single crisp docked desktop window divided into **5 live panes**:

1. **Main Dungeon View** (top-left): The active map with 5-layer GPU rendering (branch floor/walls, items + stack badges, paperdoll hero & monsters with 2px HP bars, status icons, and red Wind-Up Beam telegraphs).
2. **Visible Monsters** (top-right): Live list of every monster in view, color-coded by threat.
3. **Visible Objects / Inventory** (middle-right): Nearby loot and pack overview.
4. **Equipment & Resistances** (bottom-right): Equipped slots at a glance.
5. **Message Log** (bottom-left): Scrollable turn-by-turn combat and status feed.

### Desktop & Mouse Controls (100% Optional — Full Keyboard Play Always Works)

| Input | Action |
|---|---|
| **`F10`** | Instant toggle between **32×32 CC0 Layered Tiles** and **Crisp 32-Color ASCII** |
| **`F11`** | Toggle borderless fullscreen |
| **`Alt+J`** / **`Juice: ON/OFF`** | 1-click master toggle for all visual juice (**Combat VFX**, **HD-2D Wall Depth**, **Idle Motion**, and **Low-HP Vignette**) |
| **`Alt+A`** / **`SFX: ON/OFF`** | 1-click toggle for opt-in **Procedural Retro SFX** |
| **`Alt+M`** | Toggle compact **Explored Level Minimap** in the right sidebar |
| **`Ctrl` + `+` / `-`** or **`Ctrl` + Mouse Wheel** | Live HiDPI font & grid zoom |
| **Settings HUD / `sdl2-layout.ini`** | Fine-tune individual **Combat VFX**, **HD-2D Wall Depth**, **Idle Motion**, **Audio Volume**, **Minimap**, and **Touch Controls** |
| **Drag pane borders** | Resize the 5 docked workstation panes dynamically |
| **Hover over any map cell** | Floating GPU tooltip: monster HP, speed delta, max burst damage vs. your current resists, active `VenomShred` stacks, Wind-Up danger alerts, or item/Artifact Set preview |
| **Left-click map tile** | Smart pathfind / travel toward clicked tile (or confirm target in targeting mode) |
| **Right-click map tile** | Inspect monster, item, or terrain under the cursor |

> **Photosensitivity / Comfort:** Turn on `no_screen_flash` in Options (`=`) to disable strobe flashes and render Wind-Up Beam telegraphs as steady crisp overlays.

---

## 3. Picking Your First Character

When creating a character, CrawlBand helps you navigate 74 races and 52 classes without analysis paralysis:

- **Beginner Mode (`b`)**: Filters character creation to curated, sturdy starter races and classes so you can jump straight in.
- **Difficulty Badges**: Every race and class displays a color-coded badge:
  - **`[Starter]`** (green): Forgiving, strong fundamentals, great for learning CrawlBand.
  - **`[Exotic]`** (violet): Unusual spell, body, or resource mechanics.
  - **`[Challenge]`** (red): Glass cannons or strict restrictions for veterans.
  - **`[Monster]`** (orange): Play as one of **27 Monster Races** (Dragon, Beholder, Golem, Hydra, Spider, Ring, Possessor, and more) with unique body slots and evolutions!
- **Live Synergy Notes**: As you pair Race + Class + Personality, CrawlBand warns you about anti-synergies (e.g., low spell stat causing high starting fail rates) and highlights strong pairings.
- **Parody Content Toggle (`classic_parody_content`)**: Enabled by default so classic FrogComposband flavor quests (like Apina Island & Microsoft) remain intact; toggle OFF at birth if you prefer a purely traditional high-fantasy tone.

### Recommended Starter Builds
1. **Dwarf Warrior** *(Easiest First Win)*: Huge HP, natural resistance to blindness, zero spell management, and massive payoff from heavy weapons and the **Golem Mech-Panoply** artifact set.
2. **High-Elf Mage** or **High-Elf Paladin**: High INT/WIS, See Invisible from level 1, clean introduction to spellbooks, **Branded Caster Wizardstaves**, and **Sustained Utility Buffs (`P`)**.
3. **Fun Second Runs**: Try **Monster Mode (`m`)** as a **Dragon** (evolving from Baby Dragon to Ancient Wyrm!) or a **Possessor** (inhabiting the corpses of slain foes to steal their bodies and spells).

---

## 4. Essential CrawlBand Commands Cheat Sheet

CrawlBand supports both **Original** (numpad/arrows, default) and **Roguelike** (`hjkl`, toggleable in `=` options) keysets. Here are the high-impact CrawlBand commands you will use every run:

| Feature | Original Key | Roguelike Key | What It Does |
|---|---|---|---|
| **Auto-Explore** | `Ctrl-O` (`^O`) | `Ctrl-O` (`^O`) | BFS-explores nearest unseen tiles, closed doors, and wanted loot; halts instantly on any hostile, trap, vault, or damage. Auto-rests first when hurt (`explore_auto_rest`). |
| **Global Stash Search** | `Ctrl-F` (`^F`) | `Ctrl-F` (`^F`) | Searches your inventory, Home, Museum, town shops, and seen dungeon floors in one live filterable dialog. |
| **World Fast-Travel Atlas** | `\|` or `X` | `\|` | Tabbed Atlas of all 7 towns & 43 dungeons showing depth ranges, `H:` theme/resist hints, `R:` capstone rewards, and conquered status. Safe zero-ambush fast-travel from town/surface (read-only route planner underground). |
| **Smart Rest** | `R` (then `&`) | `R` (then `&`) | Default `R&` rests until full HP, full SP, and all clearable ailments (poison, cuts, stun, blind, confuse, fear, slow, slot-suppression) expire. Wakes immediately on any threat. |
| **Unified Evoke Device** | `h` or `x` | `\h` | Single menu to evoke Wands, Staves, and Rods without memorizing three separate command keys. |
| **Dualswap Weapons/Shield** | `K` | `\K` | Instantly swaps your primary/secondary loadout (e.g. melee setup ↔ ranged/caster staff). |
| **Sustained Utility Buffs** | `P` | `\P` | Toggleable menu of auto-maintained buffs (Heroism, Resistance, Detection, etc.) — no more repetitive buff-recasting every 20 turns. |
| **One-Key Ignore** | `!` *(in item menu)* | `!` *(in item menu)* | Marks an unwanted item type as ignored on the spot so Auto-Explore skips it cleanly. |
| **0-Turn Pet Orders & Recall** | `p` | `p` | Issue pet orders or **Recall all pets** to safe adjacent tiles on the current floor — takes **0 turns**, and player attacks won't accidentally hit friendly pets (`pet_no_friendly_fire`). |
| **Ego Glossary** | `~` then `g` | `~` then `g` | Searchable in-game encyclopedia of all 169 ego types (including Branded Wizardstaves & Bunker/Clawed/Ricochet egos). |
| **Character Sheet & Sets** | `C` | `C` | Shows exact **Resistance `%` totals**, speed, stats, and all **Active Multi-Piece Artifact Set** bonuses. |
| **Help Browser** | `?` | `?` | Rich-text in-game documentation (`a` General, `c` Commands). |

---

## 5. Survival Fundamentals (How Not to Die)

1. **Read Equipment Comparison Deltas Before Swapping Gear**
   When inspecting or equipping an item (`I` / `w`), CrawlBand simulates the swap using the real stats engine (`equip_sim_diff`) and displays exact deltas for **AC, Speed, HP, Damage, Stealth, Active Artifact Set bonuses, and Resistances**. Watch for bright **`[LOSES COVERAGE]`** warnings — dropping your only source of Poison or Chaos resistance before diving deep is the #1 killer in Angband variants.

2. **Watch Resistance Percentages (`%`), Not Just Checkmarks**
   Unlike Vanilla Angband, FrogComposband/CrawlBand stacks resistances into actual damage-reduction percentages (shown directly on your `C` character sheet and HUD). Always inspect the World Atlas (`|`) **`H:` theme/resist hints** before entering a new dungeon branch (e.g., bring `rPois` for the Labyrinths/Sewers, `rElec` for Mount Olympus, `rNeth`/`Hold Life` for the Graveyard).

3. **Sidestep Red Telegraphed Wind-Up Beams**
   High-threat planar enemies like **Rift Lancers**, **Solar Arcanists**, and the **Apex Rift Warden** telegraph a 1-turn **Wind-Up Beam**: the game logs a bright-yellow alert and highlights the exact lethal corridor in **red/amber** (in both Tile and ASCII modes). **Step off the red line** on your turn and the beam misses completely!

4. **Understand CrawlBand's Modernized Consumables & Safety Nets**
   - **Zero Generic Hunger**: You do not need to haul rations to avoid starving (though tactical mushrooms, Waybread, and racial diets like Vampires/Ents/Androids still matter!).
   - **Zero Random Pack Destruction**: Fire/Acid/Cold/Lightning attacks will not randomly vaporize potions, scrolls, or spellbooks in your backpack.
   - **`Scroll of Warding`**: Replaces old defensive-glyph chores with a clean tactical protective ward.
   - **Lethal-Threat Warnings & Burst Readouts**: Hovering or targeting (`*`) an enemy displays its **max single-turn burst damage** calculated against your current resistances and flags dangerous abilities before you commit.

5. **Learn from Every Death Recap**
   When a character falls, CrawlBand displays a structured **Death Recap** showing the last 10 combat events, lethal damage breakdown, missing resistances, and unused emergency escapes (Teleport scrolls, Phase Door, Healing potions) sitting in your pack — turning every death into immediate mastery.

---

## 6. Your First 30-Minute Route

1. **Minute 0–5 (Outpost Town)**: Check the General Store and Temple for a Lantern/Torches, Phase Door scrolls, and Cure Serious Wounds potions. Open the **World Atlas (`|`)** to see nearby starting dungeons and their `H:` hints.
2. **Minute 5–15 (Starter Dungeon DL 1–6)**: Enter **Stronghold** or **Camelot / Orc Cave / Thieves' Hideout** (check the town quests in Outpost!). Tap **`^O`** to Auto-Explore, fight monsters in corridors 1-on-1, press **`R&`** to recover between fights, and use **`!`** to ignore junk loot.
3. **Minute 15–25 (Gear Upgrades & Stash)**: Use **`^F`** whenever you need a specific scroll/potion across town shops or your Home, and check **`I`** on every ego or glowing drop to see live stat deltas.
4. **Minute 25–30 (Branch Out)**: Use the **World Atlas (`|`)** from town to fast-travel safely to newly discovered towns and dungeons, chasing dungeon capstone rewards (`R:`) and pieces of CrawlBand's **4 Multi-Piece Artifact Sets**.

---

## 7. Where Are My Savefiles?

CrawlBand stores saves and user preferences (`sdl2-layout.ini`, autopick, keymaps) in predictable, per-platform locations:

| Platform / Install Method | Savefile Directory | Preferences & Layout (`user/`) |
|---|---|---|
| **Windows** *(portable `.zip`)* | `<CrawlBand folder>\lib\save\` | `<CrawlBand folder>\lib\user\` |
| **macOS** *(`CrawlBand.app`)* | `~/Library/Application Support/CrawlBand/save/` | `~/Library/Application Support/CrawlBand/user/` |
| **macOS** *(source build outside `.app`)* | `<repo>/lib/save/` | `<repo>/lib/user/` |
| **Linux** *(`install.sh` / portable / source)* | `~/.local/share/crawlband/lib/save/` *(or `<repo>/lib/save/`)* | `~/.local/share/crawlband/lib/user/` *(or `<repo>/lib/user/`)* |
| **Linux** *(Arch / Omarchy `.pkg.tar.zst` system install in `/usr/share/crawlband/lib`)* | `$XDG_DATA_HOME/crawlband/save/` *(default `~/.local/share/crawlband/save/`)* | `$XDG_DATA_HOME/crawlband/user/` *(default `~/.local/share/crawlband/user/`)* |
| **Browser** *(`crawlband.org/play`)* | Browser IndexedDB (`/persist/save/`) | Browser IndexedDB (`/persist/user/`) + `localStorage` *(export/import anytime via the **Saves** HUD button)* |

Good luck in the depths — and remember: **Phase Door early, check `[LOSES COVERAGE]`, and never stand on a red Wind-Up line!**
