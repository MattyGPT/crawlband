# Clean-Room Design Inspiration: What CrawlBand Can Learn from Polished Crawl

> [!IMPORTANT]
> **Strict License Boundary (`AGPL-3.0-or-later` Clean-Room Rule)**
> [`vittis/polished-crawl`](https://github.com/vittis/polished-crawl) (along with its upstreams `Caeous/orbrun` and `pocketzot`) is licensed under **GNU AGPL-3.0-or-later**, which is incompatible with CrawlBand's inherited FrogComposband/Angband licensing (`COPYING`).
> - **Zero code, shaders, scripts, CSS, loading art, or non-CC0 assets** from `polished-crawl` may ever be copied into CrawlBand.
> - This report studies only its **public documentation** (`ABOUT.md`, `INSTALL.md`, `STEAM.md`, `CHANGELOG.md`, `ATTRIBUTION.md`, `project-notes/`) purely for **clean-room UX, visual polish, and platform design inspiration**.

---

## 1. What Polished Crawl Does Best — and CrawlBand's Architectural Advantage

Polished Crawl transforms Dungeon Crawl Stone Soup's WebTiles experience into a tactile, welcoming, cross-device modern game. Its biggest breakthroughs are **not** heavy 3D graphics, but four cohesive player-experience pillars:

1. **Instant Cross-Device Accessibility**: Installable **Offline PWA** ("Add to Home Screen" on Android, iOS, desktop, and Chromebook), native-feeling **Steam Deck & Gamepad** play, and responsive **portrait/landscape Touch HUDs** with customizable thumb shortcuts.
2. **Tactile Visual & Combat Feedback**: Raised walls with depth, subtle creature idle life, melee lunges/recoil, elemental projectile trails, floating/clear hit feedback, low-HP danger vignette, and optional sound effects.
3. **Adaptive Ergonomics**: Context-aware on-screen action hints that adapt to whether you are using keyboard, gamepad, or touch, plus a flat overview minimap for instant spatial orientation.
4. **Inviting First Impression**: Silent real-gameplay showcase on the landing screen and effortless return-to-run resume flow.

### Why CrawlBand Can Execute These Even Cleaner

Because Polished Crawl is an external WebTiles client, it had to reverse-engineer combat types via a **156-entry prose parser** (`COMBAT-ELEMENTS.md`) and bundle an extra offline engine layer just to work disconnected. **CrawlBand has two huge built-in advantages:**

| Capability | Polished Crawl (WebTiles Client) | CrawlBand (`v1.2.0` C99 + SDL2 + WASM) |
| --- | --- | --- |
| **Combat & Element Ground Truth** | Parses plain-text server log messages to guess Fire/Cold/Acid/Physical hits | Owns the C99 simulation + SDL2 renderer in the same process (`GF_*` enums in `src/project.c`, exact crit/damage in `src/melee1.c`/`melee2.c`, Knockback-Bowling & Wind-Up Beams directly in `src/cmd1.c`/`src/ui-tile-query.c`) |
| **Offline Browser Architecture** | Must download & pin separate WebAssembly engine builds behind a WebSocket shim | `crawlband.org/play` is **already 100% client-side WASM + IndexedDB (`/persist`)** — adding `manifest.webmanifest` + a ~100-line Service Worker turns CrawlBand into a true Offline PWA overnight! |
| **Native Desktop & Steam Deck** | Browser-only (`--kiosk` Chrome wrapper on Steam Deck) | Ships **native Linux/Windows/macOS/Arch binaries** (`SDL_GameController` works natively on Steam Deck & Omarchy without Flatpak Chrome overrides!) *plus* the browser WASM edition |

---

## 2. High-Impact Clean-Room Wins for CrawlBand

### A. Visual Polish & Combat Juice (HD-2D Tabletop Depth + `<120ms` Snappy VFX)

1. **Crisp "HD-2D Tabletop" Wall Depth (Pure 2D SDL2 — Zero 3D Bloat)**
   - Rather than a 35-degree tilted camera projection (which Polished Crawl's own `0.1.2–0.1.4` changelogs note caused pixel shimmer and required a flat 2D toggle), CrawlBand can achieve ~90% of the physical depth at **100% razor-sharp integer pixel art** directly inside `src/sdl2-tiles.c`:
     - **Raised Wall South-Faces & Cast Drop Shadows**: Whenever `(cy, cx)` is `FF_WALL` and `(cy+1, cx)` is open floor, draw a subtle darkened south stone lip + 1px top specular bevel + soft 6px north-to-south gradient drop shadow onto the floor cell south of the wall (plus a subtle 3px east edge shadow).
     - **Grounded & Hovering Contact Shadows**: Draw a soft oval contact shadow under standing actors; `RF7_CAN_FLY` actors (Beholders, Sentient Rings, Angels, Dragons, Vortices) hover `2px` higher above a smaller detached shadow.
     - **Zero-Cost Warm Torchlight & `120ms` Soft LOS Cross-Fades**: Reuse CrawlBand's existing `cell.torch_lit`, `cell.in_los`, and `cell.dim_fog` flags for a gentle warm amber glow near `(py, px)` and a smooth `120ms` alpha fade when tiles enter/leave sight (no expensive raycast shadows).
     - **Toggleable**: Clean `2.5D Raised Walls` toggle in options; `F10` Crisp ASCII stays 100% untouched.

2. **Non-Blocking Combat Juice (`src/sdl2-vfx.{h,c}` — Zero Input Latency)**
   - Maintain a small fixed-size VFX ring buffer ticked at 60 FPS inside `sdl2_present()` strictly over the *already-resolved* turn state. Holding a movement key never stalls; rapid turns coalesce cleanly.
     - **Melee Lunges & Recoil (`~85ms`)**: Attacker eases `4–6px` toward the defender and snaps back; defender recoils `2px` with a `60ms` white/crimson flash (plus a subtle `2px` 1-frame micro-nudge on crits/lethal hits only).
     - **Floating Damage & Status Popups (`~450ms`)**: Crisp 1px-outlined `-42`, `CRIT -118!`, `+85`, `IMMUNE`, `STUN`, `SUPPRESSED` rising `14px`, color-coded by exact `GF_*` damage type.
     - **Elemental Projectile Trails & Size-Scaled Death Sparks**: Interpolated `GF_*` bolt/ball/breath streaks + `8–14` crisp `2x2` elemental pixel sparks scaled by monster weight/uniqueness (clean visual punch without messy floor gore clutter).
     - **CrawlBand-Native Signature Juice**:
       - **Knockback-Bowling Slide (`~110ms`)**: Smoothly slide bowled enemies across tiles with an impact dust ring on wall or monster collision!
       - **Upgraded Wind-Up Beam Telegraph**: Enhance `cell.windup_danger` (`src/sdl2-tiles.c`) with a pulsing directional crimson/amber lock-on vector line and a crisp `140ms` discharge flash when fired.
       - **Trailing HP-Bar Drain & Low-HP Danger Vignette**: Add a `150ms` white/red trailing ghost chunk on monster HP bars (keeping bars hidden at 100% HP), plus a subtle configurable crimson viewport vignette below `30% HP` (respecting `no_screen_flash`).

3. **Subtle Integer-Snapped Idle Life (Toggleable)**
   - Phase-staggered (by `m_idx`) `±1px` **strict integer-only** hover bob for flying creatures (`CAN_FLY`), Vortices, and Sentient Rings (zero subpixel blur!), subtle shimmer on water/lava/Mutagen Shrines/Draft Pedestals, and gentle drifting `z` on sleeping badges.

---

### B. Platform & Controls (Offline PWA, Gamepad / Steam Deck, Mobile Touch)

1. **True Offline PWA (`crawlband.org/play`) — Highest ROI Platform Win**
   - Because CrawlBand's `v1.2.0` WebAssembly build (`crawlband.js`, `crawlband.wasm`, `crawlband.data`) + IndexedDB saves (`/persist`) already run 100% locally in the browser with zero backend server, adding:
     - `site/manifest.webmanifest` (`display: standalone`, `theme_color: #0b0e14`, crisp PNG/SVG icons generated from `share/crawlband.svg`, shortcut entries for *Play Standard*, *Crucible of Pits*, and *The Iron Corridor*)
     - `site/sw.js` (versioned precache of `/play`, `/wasm/crawlband.{js,wasm,data}?v=...`, `/css/crawlband.css`, `/js/play.js`, `/data/sprints.json`, and `/assets/crawlband.svg` — cleanly invalidated whenever `ASSET_VER` bumps!)
     - An **"Install Offline App"** button + `"Ready Offline"` badge right inside the 44px `play.html` HUD bar (`beforeinstallprompt` + iOS "Add to Home Screen" tip)
   - Immediately turns CrawlBand into an **installable offline app** on Android, iOS/iPad, ChromeOS, Windows, macOS, and Linux — ideal for flights, commutes, and 15-minute Sprint sessions!

2. **First-Class Gamepad & Steam Deck Support (Native + Browser)**
   - **Native Desktop / Steam Deck / Omarchy (`src/main-sdl2.c`)**:
     - Initialize `SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER` (already ships inside SDL2 — zero new dependencies!).
     - Clean 8-direction **compass-first mapping** tailored to CrawlBand's modern QoL commands:
       - **Left Stick / D-Pad**: 8-way move / bump-attack (with clean deadzone + hold-to-repeat after `220ms`, `LB` held = Run / diagonal lock).
       - **A**: Confirm / Attack / Descend or Ascend stairs / Interact.
       - **B**: Cancel / `Escape` / Close menu.
       - **X**: Smart **Auto-Explore (`^O`)** (tap) / **Smart Rest (`R&`)** (hold or `LB+X`).
       - **Y**: **Unified Evoke (`h`)** / Cast Spell (`m`) context menu.
       - **RB + Face Buttons (Chord Layer)**: `RB+A` = Inventory (`i`), `RB+X` = World Fast-Travel Atlas (`|`), `RB+Y` = Global Stash Search (`^F`), `RB+B` = Dualswap (`K`).
       - **Right Stick**: Move targeting / look cursor (`*`) smoothly!
       - **Select / View**: `F10` Tiles ↔ ASCII toggle; **Start / Menu**: Character Sheet (`C`) / Quick Action Radial.
   - **Browser WASM (`site/js/play.js`)**: Poll `navigator.getGamepads()` in `requestAnimationFrame` using the identical button map, forwarding clean key events or a tiny `crawlband_web_key(int sym)` C helper.
   - **Steam Deck Packaging Kit (`docs/STEAM_DECK.md` + `share/steam/`)**:
     - Since CrawlBand ships a **native Linux x86_64 binary** (and Arch `.pkg.tar.zst`!), Steam Deck users can add `crawlband` directly as a native Non-Steam Game *without* needing Chrome Flatpak `--kiosk` hacks — and we can bundle crisp custom Steam library art (`icon`, `logo`, `hero`, `grid`, `portrait`)!

3. **Mobile & Tablet Touch UX (`site/play.html` + `site/js/play.js` + `site/css/crawlband.css`)**
   - Currently `play.html` shows a dismissible *"Desktop keyboard recommended"* notice on narrow viewports. With clean progressive enhancement (`pointer: coarse` / touch toggle in the HUD):
     - **Auto-Responsive Layout**: On narrow/touch screens (`<= 820px`), automatically collapse the side panes in SDL2 (`Term 0` full-width dungeon + compact bottom message strip) so the playable map stays big and readable in both portrait and landscape.
     - **Ergonomic Thumb Controls Overlay (strict CSP-clean HTML/CSS)**:
       - Bottom-left **8-way Touch Compass** (tap = 1 step, hold = run/repeat; tap directly on dungeon tiles for left-click travel/attack, long-press for hover/inspect!).
       - Bottom-right **Primary Action Cluster**: 2 large thumb buttons (`Explore ^O`, `Rest R&`) + 4 quick buttons (`Inv i`, `Evoke h`, `Cast m`, `Stairs >`) + collapsible **Command Drawer** (`Atlas |`, `Stash ^F`, `Dualswap K`, `Buffs P`, `Sheet C`, `Save ^S`) + 3 starter presets (**Melee**, **Caster**, **Ranged**)!
       - **Two-Finger Pinch-to-Zoom** on `#canvas` wired directly to CrawlBand's existing `Ctrl+Wheel` tile zoom!

---

### C. Audio & Feedback (Zero-Bloat, 100% Clean-Room Licensed)

- Polished Crawl's `ATTRIBUTION.md` shows why **not** to bundle third-party packs of mixed provenance (even CNC Open Sound Pack is fetched separately only on user request).
- **CrawlBand's Best Clean-Room Audio Path**:
  1. **Built-In Procedural Retro SFX Engine (100% Original CC0, `<15 KiB`, Zero External Assets)**:
     - Pure Web Audio API (`site/js/audio.js`) for `/play` + lightweight `SDL_OpenAudioDevice` (`src/sdl2-audio.c`) for native builds, synthesizing crisp, tactile, non-annoying roguelike cues directly from C99 game events (no regex log parsing!):
       - Crisp melee hit / crit thud / miss whoosh
       - Elemental spell cast & impact shimmer (Fire crackle, Cold chime, Elec zap, Acid hiss, Poison bubble)
       - Knockback-Bowling slam, Wind-Up Beam charge hum & discharge
       - Gold clink, Artifact / Artifact Set discovery fanfare, Level-Up chord, Stair descent, Low-HP heartbeat pulse
  2. **1-Click HUD Mute / Volume Control** (default **OFF** or subtle **30% opt-in** on first click so it respects browser autoplay policies and quiet play, persisted in `localStorage` / `sdl2-layout.ini`).
  3. *(Optional Phase 3)* **User-Imported Local Sound Pack ZIP** (`init.txt` sound rules) for veterans who want to load their own sound pack locally without CrawlBand distributing any non-CC0 audio.

---

### D. HUD, Navigation & Landing Ergonomics

1. **Context-Aware Adaptive Action Hint Bar (`src/main-sdl2.c` / `site/play.html`)**
   - A crisp 1-line bottom hint strip that adapts to both **current game context** AND **active input device** (Keyboard vs. Gamepad vs. Touch):
     - *Normal dungeon*: `[ ^O Explore | R& Rest | h Evoke | | Atlas | ^F Stash | F10 Tiles ]` (or `[ (X) Explore | (Y) Evoke | (RB+X) Atlas ]` when a controller moves!).
     - *Standing on stairs*: highlights `[ > Descend ]` or `[ < Ascend ]`.
     - *Standing on an item / Draft Pedestal*: highlights `[ g Pick Up | Tab Compare ]`.
     - *Targeting mode*: highlights `[ * Cycle Target | Enter Fire | Esc Cancel ]`.
     - *Inside a Sprint*: shows current Sprint objective & wave/stage progress right next to the hints!
2. **Optional Flat Overview Minimap Toggle**:
   - In CrawlBand's 5-pane SDL2 workstation, offer an optional compact **Explored Level Minimap** (or hotkey toggle `M` in a corner of the Monsters/Objects sidebar) showing explored corridors, stairs, shops, and the current viewport box — especially helpful in large dungeons and sprawling Sprints like *Crucible of Pits* and *The Four Vaults*.
3. **Interactive Homepage Mini-Dungeon & Live Sprint Demo**:
   - CrawlBand's `index.html` already has a live interactive 13×9 CC0-tile mini-dungeon with `F10` toggle and hover tooltips — we can optionally elevate it with a gentle 1-click *"Watch Wind-Up Beam Dodge"* demo button or subtle idle bob on the Sentinel/Lich while keeping zero heavy video files!

---

## 3. What NOT to Copy (Taste & Identity Filter)

Good design is mostly knowing what to **leave out**:

- **No 35-degree tilted 3D camera projection**: Tilted sprites blur crisp 32×32 pixel art, shrink visible tactical grid area, and fight CrawlBand's ultra-legible 5-pane workstation. Our **pure-2D HD-2D raised wall lips + cast shadows** deliver depth at 100% integer sharpness.
- **No input-blocking animations**: Angband/FrogComposband veterans routinely play at 5–8 turns/second. Every lunge, slide, popup, and fade must be strictly non-blocking (`<120ms`) and immediately coalesce/cancel on the next keypress.
- **No persistent gore / floor blood decals**: CrawlBand's dungeon floors carry rich information (traps, glowing Artifact Set tier borders, Knockback targets, Ice/Lava bridges, Wind-Up Beam danger overlays). Keep hit/death feedback as brief, clean elemental sparks that vanish cleanly.
- **No default-on dynamic raycast shadows**: Even Polished Crawl turned dynamic lighting OFF by default (`0.1.1`) for performance. Stick to zero-cost warm torch tints + `120ms` LOS fades.
- **No web-only layout sacrifices on desktop**: Never hide CrawlBand's docked Monsters / Objects / Equipment / Messages side panes on desktop — only collapse them automatically on narrow phones/tablets.
- **Zero compromise on `F10` Crisp ASCII**: Every visual enhancement lives cleanly in the Tile layer so `F10` HiDPI Liberation Mono ASCII remains instantaneous and razor-sharp for purists.

---

## 4. Concrete Phased Implementation Roadmap

### Phase 1 (`v1.3.0` — Offline PWA, Combat Juice & Procedural Audio) — *Highest Impact, Leanest Scope*

| Deliverable | Target Files | Est. Scope | Notes |
| --- | --- | --- | --- |
| **True Offline PWA** (`manifest.webmanifest` + Service Worker + Install button) | `site/manifest.webmanifest`, `site/sw.js`, `site/play.html`, `site/js/play.js`, `site/assets/icons/` | ~150 LOC JS/JSON | Precaches `/play` + `/wasm/*?v=...`; works offline on phone, tablet, Chromebook, desktop! |
| **Non-Blocking Combat VFX Engine** (`<120ms` lunges, recoil, Knockback-Bowling slide, floating `GF_*` damage popups, pulsing Wind-Up vector, elemental trails/sparks, trailing HP drain, low-HP vignette) | `src/sdl2-vfx.h`, `src/sdl2-vfx.c`, hooks in `src/melee1.c`, `src/melee2.c`, `src/project.c`, `src/cmd1.c`, `src/main-sdl2.c`, `src/sdl2-tiles.c` | ~500 LOC C99 | Strictly non-blocking ring buffer; respects `no_screen_flash` + individual `enable_vfx` option; works identically in native SDL2 & browser WASM! |
| **Zero-Asset Procedural Retro SFX** (opt-in HUD Mute/Volume toggle) | `src/sdl2-audio.h`, `src/sdl2-audio.c` (or `site/js/audio.js` bridge) | ~250 LOC | 100% original CC0 synthesized cues driven directly by C99 combat/loot events; zero external downloads. |
| **Context-Aware Action Hint Strip** | `src/main-sdl2.c` (bottom status strip) or `site/play.html` | ~120 LOC | Adapts cleanly to dungeon/stairs/item/targeting/Sprint state. |

### Phase 2 (`v1.4.0` — HD-2D Wall Depth, Gamepad / Steam Deck & Mobile Touch)

| Deliverable | Target Files | Est. Scope | Notes |
| --- | --- | --- | --- |
| **HD-2D Raised Wall South-Faces, Cast Shadows & Soft `120ms` LOS Fades** + integer `±1px` hover bob for `CAN_FLY` | `src/sdl2-tiles.c`, `src/ui-tile-query.{h,c}` | ~220 LOC C99 | 100% integer-sharp pixel art; toggleable `2.5D Wall Depth` & `Idle Motion` options; `F10` ASCII untouched. |
| **Gamepad & Steam Deck Controller Support** + Steam Deck Guide & Library Art | `src/main-sdl2.c` (`SDL_GameController`), `site/js/play.js` (`navigator.getGamepads`), `docs/STEAM_DECK.md`, `share/steam/` | ~350 LOC C99 + JS | Native Linux Steam Deck play with zero browser kiosk hacks + adaptive controller button glyphs in hint bar. |
| **Mobile & Tablet Touch HUD** (8-way compass, 6 thumb shortcuts, Melee/Caster/Ranged presets, pinch-to-zoom, auto-collapsed narrow viewport) | `site/play.html`, `site/js/play.js`, `site/css/crawlband.css`, `src/main-sdl2.c` (narrow single-pane auto-switch) | ~400 LOC JS/CSS | Strict `style-src 'self'` CSP-clean; turns `crawlband.org/play` (installed as Offline PWA) into a genuine pocket roguelike — especially paired with our 15-minute Sprints! |
| **Optional Compact Level Minimap Pane** | `src/main-sdl2.c`, `src/ui-tile-query.c` | ~180 LOC C99 | Toggleable explored-floor overview inside the right sidebar with live viewport rectangle. |

---

## 5. Summary Recommendation

If we prioritize for maximum player delight per line of code:
1. **Ship `v1.3.0` first**: **Offline PWA** (instant installable offline Sprints on every device) + **Non-Blocking Combat Juice (`src/sdl2-vfx.c`)** (melee lunges, floating `GF_*` damage numbers, Knockback-Bowling slides, pulsing Wind-Up Beam vectors, trailing HP drain) + **Opt-in Procedural CC0 Audio** + **Adaptive Action Hints**.
2. **Follow with `v1.4.0`**: **HD-2D Raised Wall Depth & Shadows** (pure 2D integer sharpness) + **Native & Web Gamepad / Steam Deck Support** + **Mobile Touch Controls** (making our 8 Sprints & Micro-Games genuinely playable anywhere offline!).
