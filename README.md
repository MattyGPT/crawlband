# CrawlBand

**CrawlBand (`v1.4.0` / Engine `7.3.pipari.5`)** is a modern, desktop-and-browser roguelike uniting **FrogComposband's maximalist sandbox** — **74 races (47 standard + 27 monster races), 52 classes, 113 body templates, 7 towns, 43 themed dungeons, 1,404 monsters, and 405 fixed artifacts** — with **8 15–35 minute Sprints & Micro-Games**, **Dungeon Crawl Stone Soup (`0.35.0`)-inspired anti-tedium ergonomics**, crash-safe engineering, a **WebAssembly Offline PWA**, and a native **HiDPI 5-pane SDL2 desktop client + 2,228 audited CC0 32×32 tiles (`2,199` DCSS `0.35.0` + `29` bespoke sprites)**.

> *Keep the glorious kitchen-sink buildcraft and sprawling world. Cut the un-fun tedium.*

**[Play in Browser: crawlband.org/play](https://crawlband.org/play)** · **[8 Sprints & Micro-Games](docs/SPRINTS.md)** · **[Live Compendium](https://crawlband.org/catalog)** · **[First 30 Minutes Tutorial](docs/TUTORIAL.md)** · **[Full Change List](docs/CHANGELOG.md)** · **[Releases (`v1.4.0`)](https://github.com/MattyGPT/crawlband/releases)**

![CrawlBand 5-Pane HiDPI SDL2 Workstation in 32x32 CC0 Layered Tile Mode](docs/screenshots/crawlband-tiles.png)

---

## Documentation

| Guide | What You'll Find |
|---|---|
| **[What Is CrawlBand & Provenance](docs/WHAT_IS_CRAWLBAND.md)** | Vision, Angband → FrogComposband → FroxComposband lineage, external credits & licensing boundaries |
| **[Sprints & Micro-Games Guide + Modding](docs/SPRINTS.md)** | All 8 15–35 minute modes (`pits`, `linesprint`, `draft`, `pocket`, `predator`, `vaults`, `dojo`, `ziggurat`) + how to author your own in `lib/edit/sprints/` |
| **[Steam Deck, Gamepads & Offline PWA](docs/STEAM_DECK.md)** | Native Steam Deck setup, controller chord chart, CC0 Steam library art, and phone/tablet Offline PWA + Touch HUD guide |
| **[How to Play (First 30 Minutes)](docs/TUTORIAL.md)** | SDL2 workstation controls (`F10` Tiles ↔ ASCII, mouse hybrid), starter builds, keybinding cheat sheet & survival fundamentals |
| **[Organized Change List](docs/CHANGELOG.md)** | Complete breakdown of everything added or modernized from FroxComposband `v7.3.2`, organized by source & category |
| **[Community Launch Kit](docs/LAUNCH_ANNOUNCEMENT.md)** | Full long-form overview, screenshots & FAQ (plus **[Short Launch Post](docs/LAUNCH_SHORT.md)** & **[Social Drafts](docs/SOCIAL_POSTS.md)**) |
| **[Live Web Compendium](https://crawlband.org/catalog)** | Searchable, Spoiler-Shielded catalog of all 1,404 monsters, 405 artifacts, 4 Artifact Sets, 169 egos, 43 dungeons, and 74 races × 52 classes |

---

## Highlights (`v1.4.0` / `7.3.pipari.5`)

- **Unified Tabbed Options, Live Explainers & Birth Presets (`=` / `v1.4.0`)**: FrogCrawl-parity options UX with a 9-tab top bar (`Featured`, `Birth`, `Input`, `Map`, `Text`, `Play`, `Alerts`, `Destroy`, `Lists`), live `/` search across all options, fixed-height value-aware explainers, plain-English **Run Scoring** multiplier banner & badges, 1-click Birth Presets (`Modern`, `Classic`, `Challenge`, `Relaxed`), unified 3-mode **Item Identification** (`Standard` / `Auto-ID All` / `Classic`), SDL2/Web mouse hover & click support, and automatic QoL preference persistence (`crawlband-opts.prf` + browser IndexedDB).

- **Combat Juice, HD-2D Wall Depth, Procedural Audio, Offline PWA & Handhelds**: Non-blocking `< 120ms` combat VFX (melee lunges, floating `GF_*` damage popups, Knockback-Bowling slides, pulsing Wind-Up vectors, trailing HP drain), pure-2D integer-crisp raised wall shadows & flying hover, opt-in CC0 procedural retro SFX (`SFX: ON/OFF` / `Alt+A`), 1-click master **`Juice: ON/OFF`** HUD toggle & **`Alt+J`** hotkey, installable **Offline PWA**, **Context-Aware Action Hint Strip**, **`Alt+M` Explored Minimap**, native **Steam Deck / Gamepad** (`SDL_GameController` + Web Gamepad), and **Mobile/Tablet Touch HUD**! See [`docs/STEAM_DECK.md`](docs/STEAM_DECK.md).
- **8 Sprints & Micro-Games (`15–35 min` Modes, Data-Driven & Moddable)**: Play *Crucible of Pits*, *The Iron Corridor*, *The Crucible Draft* (Pick-1-of-3 pedestals), *Pocket Band* (10-floor compressed Angband tower), *Apex Predator* (Monster-Race-only 8× XP + Mutagen Shrines), *The Four Vaults* (M4 Artifact Set heist), *Beam & Bowling* (10-room CrawlBand tactics dojo at **[crawlband.org/play?sprint=dojo](https://crawlband.org/play?sprint=dojo)**), and *The Infinite Ziggurat* (+ Endless Mode) — via Desktop Birth Menu, `-S <slug>`, or 1-click browser launch with isolated `sprint_<slug>` saves! See [`docs/SPRINTS.md`](docs/SPRINTS.md).
- **Play Instantly in Your Browser (`https://crawlband.org/play`)**: Full client-side **WebAssembly (Emscripten + SDL2)** build of the 5-pane HiDPI workstation with top-HUD Sprint Switcher, `F10` Tiles ↔ ASCII toggle, live viewport resize, and **persistent IndexedDB saves** with one-click backup export/import — zero install required.
- **Native 5-Pane HiDPI SDL2 Workstation (`-msdl2`) + Instant `F10` Tiles ↔ ASCII Toggle**: Docked 5-pane desktop layout (Dungeon, Monsters, Objects, Equipment, Messages), draggable splitters, live `Ctrl+`/`Ctrl-`/`Ctrl+Wheel` zoom, `F11` fullscreen, bundled SIL OFL `LiberationMono-Regular.ttf`, floating GPU hover tooltips, click-to-travel/inspect, and first-class `ncurses` (`-mgcu`) terminal play.
- **100% Audited CC0 32×32 Layered Visuals (`2,228` Tiles, `6` Atlases)**: `2,199` sprites reproducibly ingested (`scripts/ingest_dcss_tiles.py`) strictly from DCSS `0.35.0`'s CC0 1.0 `rltiles/` subset (`0` unclear-license tiles) + **29 bespoke DCSS-matched 32×32 CC0 sprites (`atlas_custom.png`)** including Beholder, Morgoth, Tonberry, Chest Mimic, and a cozy Player Home cottage (`F:81`) — with **250 verified CC0 remaps**, **`A:<art_id>` artifact-specific art**, non-humanoid monster-race paperdoll fixes, behind-body cloaks, and branch floor underlays behind transparent features. Covers 100% of all 1,404 monsters, 536 object kinds, 188 terrain features, 74 player races, and 43 dungeon branches — plus all 52 Classes and 169 Egos in the web Catalog!
- **DCSS 0.35.0-Inspired Anti-Tedium Ergonomics**: Smart BFS Auto-Explore (`^O`), Global Stash Search (`^F`), Safe World Fast-Travel Atlas (`|` / `X`) with `H:` theme/resist hints & `R:` capstone rewards on all 43 dungeons, Simulated Equipment Comparison Deltas (`[LOSES COVERAGE]` warnings), zero generic hunger clocks (racial diets stay!), zero random elemental pack destruction, Unified Evoke (`h`/`x`), Sustained Utility Buffs (`P`), Dualswap (`K`), 0-turn Pet Orders & Recall (`p`), Smart Rest (`R&`), One-Key Ignore (`!`), Ego Glossary (`~g`), Resistance `%` HUD (`C`), and Death Recaps.
- **Clean-Room Tactical Kitchen-Sink Pack**: **4 Multi-Piece Artifact Sets** (`398..410`, 13 pieces), **6 Branded Caster Wizardstaves** (`270..275`), **3 Tactical Egos** (`of Bunkering`, `Clawed`, `of Ricochet`), **10 Tactical Monsters** (`1395..1404`) with 1-turn dodgeable Wind-Up Beams & non-destructive Slot-Suppression auras, **Venom Shredding**, **Heavy Blunt Knockback-Bowling**, and **Ice/Obsidian Terrain Bridges**.
- **Crash-Safe Engineering & Automated QA**: Atomic `.tmp` + `fsync` + `.bak` + `rename()` saves (preserving Frox/Frog `7.3.x` compatibility), async-signal-safe crash handling, Clang ASan/UBSan CI, cross-platform Linux/Windows/macOS releases, and a 7-check, 29,233-token C-table data/keymap validator (`scripts/validate_data.py`).

---

## Install & Quickstart

### Play in Browser or Install as an Offline PWA (Zero Install)

Jump straight into the full 5-pane HiDPI WebAssembly edition at **[crawlband.org/play](https://crawlband.org/play)**:
- Click **`Install App`** in the top HUD (or Safari *Share → Add to Home Screen*) to cache the entire WASM engine, all 2,228 CC0 tiles, and all 8 Sprints for **100% offline play** on phones, tablets, Chromebooks, and desktops.
- Click **Modes / Sprints** in the top HUD to switch between Standard CrawlBand and all 8 Sprints & Micro-Games (each uses its own isolated IndexedDB save slot!).
- Press **`Ctrl+S`** anytime to save to browser IndexedDB, and use the **Saves** modal to Export/Import portable save backups.
- Press **`F10`** (or click the HUD toggle) anytime to flip instantly between **32×32 CC0 Tiles** and **Crisp HiDPI ASCII**; touchscreens automatically get the **Mobile Touch HUD** and gamepads work out of the box!

### Steam Deck & Gamepads

CrawlBand runs **natively** on Steam Deck (`curl -fsSL https://crawlband.org/install.sh | sh` in Desktop Mode — zero `sudo`, native `SDL_GameController`, plus bundled CC0 Steam Library art in `share/steam/`). See **[`docs/STEAM_DECK.md`](docs/STEAM_DECK.md)** for the full setup and controller chord chart.

### Omarchy / Arch Linux

- **One-line install & update *(recommended — no `sudo`, adds `Super + Space` app launcher icon)*:**
  ```sh
  curl -fsSL https://crawlband.org/install.sh | sh
  ```
  Installs into `~/.local/bin/crawlband`, `~/.local/share/crawlband/lib/`, and registers the desktop entry & vector icon so you can launch **CrawlBand** straight from Omarchy's `Super + Space` launcher (re-run anytime to update).
- **Native Arch package (`.pkg.tar.zst`):** Download the latest `.pkg.tar.zst` from [GitHub Releases](https://github.com/MattyGPT/crawlband/releases/latest) and install with `pacman`:
  ```sh
  sudo pacman -U crawlband-bin-*.pkg.tar.zst
  ```
- **AUR (`crawlband-bin`, seamless `omarchy-update` / `yay -Syu`):**
  ```sh
  omarchy-pkg-aur-add crawlband-bin
  ```
  *(Once published to the AUR — see [`deploy/AUR.md`](deploy/AUR.md).)*

---

## Build from Source (CMake — Recommended)

### Dependencies (Linux)

- **Arch / Omarchy:**
  ```sh
  sudo pacman -S cmake gcc sdl2 sdl2_ttf libpng ncurses
  ```
- **Debian / Ubuntu:**
  ```sh
  sudo apt-get install cmake gcc pkg-config libsdl2-dev libsdl2-ttf-dev libpng-dev libncurses-dev
  ```

### Build & Run

```sh
cmake -B build
cmake --build build -j
```

Run directly from the repository root (uses `./lib/`):

```sh
# Launch the 5-pane HiDPI SDL2 desktop client (auto-selected when DISPLAY / WAYLAND_DISPLAY is set)
./build/crawlband

# Explicitly choose SDL2 or Curses
./build/crawlband -msdl2
./build/crawlband -mgcu

# Run the standalone 7-check data, C-flag & CC0 tile validator
python3 scripts/validate_data.py
```

### Debug + AddressSanitizer / UBSan Build

```sh
cmake -B build-asan -DCMAKE_BUILD_TYPE=Debug -DENABLE_SANITIZERS=ON
cmake --build build-asan -j
```

### CMake Options

| Option | Default | Description |
|---|---|---|
| `-DENABLE_SDL2=ON\|OFF` | `ON` | Flagship HiDPI SDL2 + SDL2_ttf desktop client |
| `-DENABLE_GCU=ON\|OFF` | `ON` *(Linux/macOS)* | ncurses (`ncursesw`) terminal frontend (`OFF` by default on `WIN32`) |
| `-DENABLE_X11=ON\|OFF` | `OFF` | Opt-in legacy X11 frontend |
| `-DENABLE_NO_INSTALL=ON\|OFF` | `ON` | Run in-place from repo root (`./lib/`); set `OFF` for system install |
| `-DENABLE_PRIVATE_DIRS=ON\|OFF` | `OFF` | Store user data in `$XDG_DATA_HOME/CrawlBand` (`~/.local/share/CrawlBand`) |
| `-DENABLE_SANITIZERS=ON\|OFF` | `OFF` | Enable `-fsanitize=address,undefined -fno-omit-frame-pointer` |

### SDL2 & Curses Launch Tips

```sh
# Override the bundled LiberationMono-Regular.ttf font or grid dimensions
CRAWLBAND_FONT=/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf \
CRAWLBAND_FONT_SIZE=18 CRAWLBAND_COLS=120 CRAWLBAND_ROWS=40 \
./build/crawlband -msdl2

# Curses multi-pane terminal layout
./build/crawlband -mgcu -- -right 57x26,* -bottom *x10
```

Detailed info on the syntax for the subopts (the options after '--') [can be found here](docs/TERMINAL_WINDOW_LAYOUT.md).

### Legacy Autotools Fallback

Autotools remains available for curses/X11/MinGW builds:

```sh
sh autogen.sh
./configure --with-no-install
make -j
```

---

## Lineage, Attribution & Licensing

CrawlBand stands gratefully on the shoulders of decades of open-source roguelike developers:

- **[FrogComposband](https://github.com/sulkasormi/frogcomposband)** by *sulkasormi* (Antero Sulka)
- **[FroxComposband](https://github.com/Gliktch/froxcomposband)** by *Gliktch* (base `v7.3.2` bugfix/QoL fork)
- **PosChengband** by *Chris Robertson* (`z-doc`, `inv`/`equip`, `class_t`/`race_t`, monster races, wilderness)
- **Composband** (*Gwilim Owen* / Gwarl), **Chengband**, **Hengband**, **ZAngband**, **Angband** (*Ben Harrison*, *James E. Wilson*, and contributors), and **Moria** (*Robert A. Koeneke*)
- **[Dungeon Crawl Stone Soup](https://github.com/crawl/crawl) (`0.35.0`)**, **BcadrenCrawl**, and **KimchiCrawl**: Clean-room UX & gameplay inspiration (**zero GPLv2+ DCSS code or data is copied**) plus **2,199 strictly audited CC0 1.0 Public Domain `rltiles/` sprites** (`lib/xtra/dcss32/LICENSE-CC0.txt`).

See [`COPYING`](COPYING) and [`docs/WHAT_IS_CRAWLBAND.md`](docs/WHAT_IS_CRAWLBAND.md) for full licensing and provenance details.

---

## In-Game Help & Save Compatibility

### Where Are My Savefiles?

| Platform / Install Method | Savefile Directory | Preferences & Layout (`user/`) |
|---|---|---|
| **Windows** *(portable `.zip`)* | `<CrawlBand folder>\lib\save\` | `<CrawlBand folder>\lib\user\` |
| **macOS** *(`CrawlBand.app`)* | `~/Library/Application Support/CrawlBand/save/` | `~/Library/Application Support/CrawlBand/user/` |
| **macOS** *(source build outside `.app`)* | `<repo>/lib/save/` | `<repo>/lib/user/` |
| **Linux** *(`install.sh` / portable / source)* | `~/.local/share/crawlband/lib/save/` *(or `<repo>/lib/save/`)* | `~/.local/share/crawlband/lib/user/` *(or `<repo>/lib/user/`)* |
| **Linux** *(Arch / Omarchy `.pkg.tar.zst` in `/usr/share/crawlband/lib`)* | `$XDG_DATA_HOME/crawlband/save/` *(default `~/.local/share/crawlband/save/`)* | `$XDG_DATA_HOME/crawlband/user/` *(default `~/.local/share/crawlband/user/`)* |
| **Browser** *(`crawlband.org/play`)* | Browser IndexedDB (`/persist/save/`) | Browser IndexedDB (`/persist/user/`) *(export/import via **Saves** button)* |

Press `?` in-game to open the built-in rich-text help browser (`a` for General Information, `c` for Commands). Existing FroxComposband `7.3.x` / FrogComposband `7.x` savefiles remain backward-compatible through `v7.3.pipari.5`, and CrawlBand automatically offers to import prior FroxComposband / FrogComposband user directories when running with private paths.
