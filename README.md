# CrawlBand

**CrawlBand** is a modern, desktop-first roguelike uniting **FrogComposband's maximalist sandbox** — **74 races & monster races, 52 classes, 113 body templates, 7 towns, and 43 themed dungeons** — with **modern Dungeon Crawl Stone Soup (0.35)-inspired anti-tedium ergonomics**, crash-safe engineering, and a native **HiDPI SDL2 desktop client**.

> *Keep the glorious kitchen-sink buildcraft and sprawling world. Cut the un-fun tedium.*

---

## Vision & Roadmap

CrawlBand is built incrementally on top of the battle-tested `FrogComposband` → `FroxComposband` v7.3 codebase (retaining full v7 savefile compatibility across the foundation phase):

- **Milestone 0 — Solid Foundation *(Live Now)***
  - **FroxComposband base**: 323 upstream bugfixes, UI/pet/Mogaminator/journey-travel QoL upgrades, and clean LF history.
  - **Crash-safe atomic saves & signals**: Saves write to `.tmp` + `fsync` + `.bak` backup + atomic `rename()`, truncated-save `EOF` checks, and strictly async-signal-safe crash handling (no more `SIGSEGV` save corruption).
  - **Security & logic fixes**: Removed legacy `system()` shell-out sound hooks, added HTML `<meta>` escaping on character dumps, removed `easy_damage`/`easy_id` score penalties, and fixed confirmed C precedence/copy-paste bugs.
  - **Modern build & validation**: Flagship out-of-tree **CMake** build (`-O2` Release default, optional ASan+UBSan), compiling **HiDPI SDL2 + SDL2_ttf** desktop skeleton (`-msdl2`), first-class ncurses (`-mgcu`), and `scripts/validate_data.py` data/keymap integrity validator.
- **Milestone 1 — Anti-Tedium Gameplay & Full SDL2 Multi-Pane Desktop**
  - Remove generic hunger clocks (preserving fun racial mechanics like Vampires/Ents/Androids), eliminate random elemental pack destruction, streamline single-step ID, add safe discovered-world fast-travel, and ship the full 5-pane docked HiDPI SDL2 workstation with live zoom and dynamic resize.
- **Milestone 2 — DCSS 0.35-Style Exploration, Search & Tactical Polish**
  - Smart auto-explore (`o`), unified stash/Home/Museum/floor search (`Ctrl-F`), simulated equipment comparison deltas, lethal-threat safeguards & death recaps, zero-turn pet orders, and tamed `DISPEL_MAGIC`/summon leashing.
- **Milestone 3 — Modern CC0 32×32 Visuals & Hybrid Mouse UX**
  - Audited upstream CC0 32×32 PNG alpha tiles with 100% monster/object coverage, rich status overlays, invisible-foe tracking, and optional GPU-composited hover tooltips + click-to-travel/target that never slow down keyboard play.
- **Milestone 4 — Kitchen-Sink Expansion & Cross-Platform Releases**
  - Multi-piece artifact sets, deployable cover & elemental terrain tactics, opt-in `classic_parody_content` birth toggle, and automated Linux/Windows/macOS (Universal) releases.

---

## Quickstart (CMake — Recommended)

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
# Launch the SDL2 desktop client (auto-selected when DISPLAY / WAYLAND_DISPLAY is set)
./build/crawlband

# Explicitly choose SDL2 or Curses
./build/crawlband -msdl2
./build/crawlband -mgcu

# Run the standalone data & keymap integrity validator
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
| `-DENABLE_GCU=ON\|OFF` | `ON` | ncurses (`ncursesw`) terminal frontend |
| `-DENABLE_X11=ON\|OFF` | `OFF` | Opt-in legacy X11 frontend |
| `-DENABLE_NO_INSTALL=ON\|OFF` | `ON` | Run in-place from repo root (`./lib/`); set `OFF` for system install |
| `-DENABLE_PRIVATE_DIRS=ON\|OFF` | `OFF` | Store user data in `$XDG_DATA_HOME/CrawlBand` (`~/.local/share/CrawlBand`) |
| `-DENABLE_SANITIZERS=ON\|OFF` | `OFF` | Enable `-fsanitize=address,undefined -fno-omit-frame-pointer` |

### SDL2 & Curses Launch Tips

```sh
# Customize SDL2 font & grid size (M0 environment overrides)
CRAWLBAND_FONT=/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf \
CRAWLBAND_FONT_SIZE=18 CRAWLBAND_COLS=120 CRAWLBAND_ROWS=40 \
./build/crawlband -msdl2

# Curses multi-pane terminal layout
./build/crawlband -mgcu -- -right 57x26,* -bottom *x10
```

### Legacy Autotools Fallback

Autotools remains available for curses/X11/MinGW builds:

```sh
sh autogen.sh
./configure --with-no-install
make -j
```

---

## Lineage, Attribution & Inspiration

CrawlBand stands gratefully on the shoulders of decades of open-source roguelike developers:

- **[FrogComposband](https://github.com/sulkasormi/frogcomposband)** by *sulkasormi* (Antero Sulka)
- **[FroxComposband](https://github.com/Gliktch/froxcomposband)** by *Gliktch* (base v7.3.2 bugfix/QoL fork)
- **PosChengband** by *Chris Robertson* (`z-doc`, `inv`/`equip`, `class_t`/`race_t`, monster races, wilderness)
- **Composband** (*Gwilim Owen* / Gwarl), **Chengband**, **Hengband**, **ZAngband**, **Angband** (*Ben Harrison*, *James E. Wilson*, and contributors), and **Moria** (*Robert A. Koeneke*)
- **Clean-room design inspiration** from **[Dungeon Crawl Stone Soup](https://github.com/crawl/crawl)** (`0.35.0`), **BcadrenCrawl**, and **KimchiCrawl** *(no GPLv2+ DCSS code or data is copied into CrawlBand; future tiles will use only upstream audited CC0 assets).*

See [`COPYING`](COPYING) for full licensing and provenance details.

---

## In-Game Help & Save Compatibility

Press `?` in-game to open the built-in rich-text help browser (`a` for General Information, `c` for Commands). Existing FroxComposband 7.3 / FrogComposband 7.x savefiles remain compatible in Milestone 0, and CrawlBand automatically offers to import prior FroxComposband / FrogComposband user directories when running with private paths.
