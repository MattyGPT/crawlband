# CrawlBand on Steam Deck, Gamepads & Mobile (Offline PWA)

CrawlBand runs **natively** on Steam Deck (zero browser-kiosk wrappers, zero `sudo`, zero read-only SteamOS rootfs tweaks) AND installs as a **true Offline Progressive Web App (PWA)** on phones, tablets, Chromebooks, and desktops.

---

## 1. Steam Deck — Native Linux Setup (3 Minutes)

Steam Deck runs Arch-based SteamOS, so CrawlBand's native HiDPI SDL2 binary (`x86_64`) runs at full 60 FPS with native `SDL_GameController` support and zero browser overhead.

### Step 1: Install CrawlBand in Desktop Mode (No `sudo` Needed)
1. Hold the Power button → **Switch to Desktop**.
2. Open **Konsole** and run CrawlBand's one-line user-space installer:
   ```sh
   curl -fsSL https://crawlband.org/install.sh | sh
   ```
   This installs cleanly into `~/.local/bin/crawlband` and `~/.local/share/crawlband/lib/` (surviving SteamOS system updates without touching the read-only root partition!). Re-run the exact same command anytime to update.

### Step 2: Add to Steam Gaming Mode
1. Open **Steam** (still in Desktop Mode).
2. Click **Games → Add a Non-Steam Game to My Library...**.
3. Select **CrawlBand** from the application list (or click **Browse...** and pick `~/.local/bin/crawlband`).
4. Right-click **CrawlBand** in your Steam Library → **Properties**:
   - **Launch Options:** `-msdl2` *(or `-msdl2 -S pits` if you want a dedicated shortcut for a Sprint!)*
   - **Controller:** Set Steam Input to **Gamepad with Joystick Trackpad** (or **Standard Gamepad** — CrawlBand reads `SDL_GameController` natively!).
5. Switch back to **Gaming Mode** and launch!

> **Tip (Compact vs 5-Pane Layout):** At Steam Deck's native `1280×800`, CrawlBand renders the full docked 5-pane workstation cleanly. Use **`Alt+M`** (or the View Settings popover) to toggle the compact **Explored Level Minimap**, and **`Back / View`** to flip instantaneously between **2,228 CC0 32×32 Tiles** and **Crisp HiDPI ASCII** (`F10`)!

---

## 2. Applying Official Steam Library Artwork (`share/steam/`)

CrawlBand ships 4 original **CC0 1.0** Steam Deck / Steam Library art assets in [`share/steam/`](../share/steam/):

| File | Steam Slot | Recommended Size |
|---|---|---|
| `share/steam/icon.png` | Library Icon | Square icon |
| `share/steam/grid_portrait.png` | Vertical Capsule / Grid Art | `600×900` |
| `share/steam/hero.png` | Library Banner / Hero | `1920×620` |
| `share/steam/logo.png` | Transparent Title Logo | Transparent PNG |

In Steam Desktop Mode:
- **Vertical Grid:** Right-click CrawlBand on the Library home grid → **Manage → Set Custom Artwork** → select `grid_portrait.png`.
- **Hero Banner & Logo:** Open CrawlBand's game page, right-click the top banner → **Set Custom Background** (`hero.png`) and **Set Custom Logo** (`logo.png`).
- **Icon:** Right-click CrawlBand → **Properties** → click the icon square → select `icon.png`.

---

## 3. Gamepad & Steam Deck Controls Reference

Works identically on **native desktop/Steam Deck (`SDL_GameController`)** and **in the browser (`navigator.getGamepads()` at `crawlband.org/play`)**. CrawlBand's bottom **Context-Aware Action Hint Strip** automatically switches to gamepad button prompts as soon as you touch a stick or button!

### Movement & Core Actions

| Controller Input | CrawlBand Action | Equivalent Key |
|---|---|---|
| **Left Stick / D-Pad** | 8-way move / melee attack *(with deadzone & smooth repeat)* | Arrows / Numpad |
| **Hold `LB` + Left Stick / D-Pad** | Run in direction | `.` + dir |
| **`A`** | Confirm / Attack / Use Stairs / Pick up | `Enter` / `<` / `>` |
| **`B`** | Cancel / Back / Close menu | `Esc` |
| **`X`** | Smart Auto-Explore | `^O` |
| **`LB` + `X`** | Smart Status-Clearing Rest | `R&` |
| **`Y`** | Unified Evoke Device (Wands / Staves / Rods) | `h` |
| **Right Stick** | Look / Target mode *(press `A` to fire/confirm)* | `*` |
| **`Back` / `View`** | Instant Toggle: **32×32 CC0 Tiles ↔ Crisp ASCII** | `F10` |
| **`Start` / `Menu`** | Character Sheet, Resistance `%` & Active Artifact Sets | `C` |

### `RB` Command Chords

| Chord | CrawlBand Action | Equivalent Key |
|---|---|---|
| **`RB` + `A`** | Open Inventory | `i` |
| **`RB` + `X`** | Open World Fast-Travel Atlas (`H:` Hints & `R:` Rewards) | `\|` |
| **`RB` + `Y`** | Open Global Stash Search | `^F` |
| **`RB` + `B`** | Dualswap Weapons / Shield | `K` |

---

## 4. Offline PWA & Touch Controls (Phone, Tablet & Chromebook)

Because CrawlBand's WebAssembly engine at **[https://crawlband.org/play](https://crawlband.org/play)** runs **100% client-side**, you can install it as an **Offline Progressive Web App (PWA)** — caching the entire WASM engine, all **2,228 CC0 32×32 tiles**, and all **8 Sprints & Micro-Games** for airplane/offline play!

### Installing the Offline App
- **Android (Chrome / Edge / Brave) & Desktop Chrome / Edge:**
  1. Visit **[https://crawlband.org/play](https://crawlband.org/play)** and wait ~2 seconds for the **`Ready Offline`** badge in the top HUD.
  2. Click **`Install App`** in the top HUD (or browser menu → *Install app*).
  3. Launch **CrawlBand** from your home screen or app drawer — works completely offline, with saves stored locally in IndexedDB (use **Saves → Export** anytime to back up your `.PLAYER` or `sprint_<slug>` save files!).
- **iOS / iPadOS (Safari):**
  1. Open **[https://crawlband.org/play](https://crawlband.org/play)** in Safari.
  2. Tap the **Share** button → **Add to Home Screen** → **Add**.
  3. Launch from your home screen in standalone fullscreen mode!

### Mobile & Tablet Touch HUD
On touchscreens (`pointer: coarse`) — or anytime you toggle **Touch Controls** in the **Settings** HUD popover — CrawlBand adapts automatically:
- **Responsive Compact Layout:** Narrow viewports (`<= 820px`) automatically collapse the desktop side panes so the dungeon map fills your screen cleanly.
- **8-Way Thumb Compass (bottom-left):** Tap or hold any of the 8 directions to move or attack.
- **Primary Action Cluster (bottom-right):** Instant thumb buttons for **Explore (`^O`)**, **Rest (`R&`)**, **Inv (`i`)**, **Evoke (`h`)**, **Cast (`m`)**, and **Stairs (`<`/`>`)** — switchable between **Melee**, **Caster**, and **Ranged** presets!
- **Collapsible Command Drawer:** One tap reveals **Atlas (`|`)**, **Stash (`^F`)**, **Dualswap (`K`)**, **Buffs (`P`)**, **Sheet (`C`)**, **Save (`^S`)**, **Esc**, and **Enter**.
- **Two-Finger Pinch-to-Zoom:** Pinch directly on the map canvas to zoom tiles/ASCII to your exact comfort size.

---

## 5. Visual & Audio Polish Toggles

Both Desktop (`sdl2-layout.ini`) and Browser (**Settings** popover & top HUD bar in `play.html`) let you toggle visual and audio features cleanly — with zero input delay for fast keyboard veterans:

- **1-Click Master `Juice: ON/OFF` (`Alt+J`):** Instantly switches all visual juice (**Combat VFX**, **HD-2D Wall Depth**, **Idle Motion**, and **Low-HP Vignette**) ON or OFF together, bidirectionally synced between the browser HUD button and desktop hotkey (while preserving individual checkboxes inside **Settings**!).
- **1-Click `SFX: ON/OFF` (`Alt+A`):** Instantly toggles opt-in CC0 **Procedural Retro Audio** (default OFF in browsers until opted in, with a volume slider in **Settings**).
- **Combat VFX (`< 120ms`, non-blocking):** Melee lunges & recoil, floating `GF_*` damage/status popups, Knockback-Bowling slides + dust rings, pulsing Wind-Up Beam vectors, elemental projectile trails/sparks, trailing HP-bar drain chunks, and Low-HP edge vignette (respects `no_screen_flash`).
- **HD-2D Tabletop Wall Depth:** Crisp pure-2D raised wall south-faces, wall-to-floor drop shadows, detached flying shadows, warm torchlight glow, and `120ms` LOS cross-fades (100% integer pixel art; `F10` ASCII untouched).
- **Idle Motion:** Subtle phase-staggered integer `±1px` hover bob for flying creatures (`CAN_FLY`) and gentle ambient shimmer.
- **Explored Level Minimap (`Alt+M`):** Compact explored-floor overview in the right sidebar showing walls, floors, stairs, shops, player `@`, and viewport rectangle.
