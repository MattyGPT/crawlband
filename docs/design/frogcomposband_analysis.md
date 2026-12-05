# FrogComposband: Deep Review & Modernization Strategy

> [!NOTE]
> **Repository cloned locally:** [`crawlband`](../../)  
> **Snapshot:** `master` @ `3d28f6b1` (`v7.1.salmiak-63-g3d28f6b1`, last commit 2023-08-02)  
> **Scale:** 819 tracked files · 363,713 C/H LOC (212 `.c`, 52 `.h`) · 118 `lib/edit/` files (83,646 lines) · 206 `lib/help/` files (71,974 lines) · 46 `lib/pref/` files · 71 `lib/file/` files.  
> **Verification:** Every claim, count, and bug below was audited directly against the local repo by five domain specialists and independently fact-checked by a verifier.

---

## 1. Executive Thesis: What FrogComposband Is — and What Holds It Back

FrogComposband occupies a unique, deeply beloved niche in the roguelike world: it is the pinnacle **maximalist, "anti-DCSS" sandbox Angband variant**. Its soul lies in radical, mechanically authentic buildcraft—74 playable races (including 27 Monster Races like sentient Rings, Swords, Armor, Hydras, Possessors, and Mimics backed by 113 body topologies), 52 active classes, 21 personalities, 18 magic/technique realms + 8 dragon realms, 43 themed dungeons, 7 overworld towns, 92 quests, and deep ~18-resistance gear-puzzle optimization.

The core paradox uncovered by our review is that **FrogComposband's biggest problems are not lack of depth or even a rotten C core**:
- Its C99 core still compiles and links cleanly on modern **GCC 16** and **Clang 23**, and already contains surprisingly modern PosChengband-era subsystems (`z-doc.c` rich-text hyperlinked documents, `obj_prompt.c` tabbed inventory/equipment/quiver/floor dialogs, SP-regenerating devices, the Mogaminator autopicker, modular Coffee-break/No-Wilderness toggles, and standalone C99 ADTs like `c-vec`, `str-map`, and `int-map`).
- What actually holds FrogComposband back from thriving as a modern, best-practice Angband variant is **five compounding layers of friction**:
  1. **Build, packaging & platform rot:** Linux release builds silently compile with `-O0`, `configure` silently disables ncurses on ncurses 6 systems, `main-sdl.c` (SDL 1.2) and `main-cocoa.m` (2013) don't even link, `Makefile.osx` targets removed `i386`/macOS 10.5, and there is zero CI or automated binary distribution.
  2. **Hostile UX defaults & cognitive overload:** Great existing QoL features (`display_path`, `flush_disturb`, `display_hp_bar`, `show_damage_range`, `shops_mark_unseen`) ship OFF; there is zero side-by-side equipment comparison; 195 `BAR_*` indicators fight over a 1-line status bar; `tang.txt` (an awesome 111 KB Newbie Guide) is buried off the start page; and 23.3% of monsters lack tile mappings.
  3. **Late-game pacing & tedium loops:** 79 timed buffs wiped in one turn by `DISPEL_MAGIC`, Cyberdemon/Unique chain-summoning, unwarned double-turn lethal spikes, no true auto-explore, and ID/haul-to-sell friction on default settings.
  4. **Data-authoring & doc drift:** Positional integer tables (`s_info.txt` at 17.3k lines, `m_info.txt` at 6.7k lines), numeric IDs baked into dungeon/quest flags, hardcoded C ID mirrors (593 `MON_*`, 339 `ART_*`, etc.), no data validator, 39.3% of artifacts lacking lore descriptions, and committed docs stuck at `7.1.toffee.5` (omitting `7.1.salmiak`'s Mummy).
  5. **Overlooked ecosystem, security & licensing blockers:** No `COPYING`/`LICENSE` file (74 files carry the 1997 non-commercial Ben Harrison Angband license), non-atomic save overwrites that can destroy saves on crash, `system()` shell calls and unescaped HTML `<meta>` exports affecting `angband.live`, and an existing community bugfix fork (`Gliktch/froxcomposband`) that should be audited/unified rather than duplicated.

> [!IMPORTANT]
> **Strategic architectural verdict:** Do **not** rewrite FrogComposband in C++ (Hengband's path) and do **not** rebase it onto Vanilla Angband 4.2 (FAangband/NarSil's path). With ~364k LOC of deeply bespoke mechanics (113 body templates, Possessor/Ring/Skillmaster, SP devices, Mogaminator, `z-doc`), a rebase or rewrite would stall for years before delivering a single player-facing improvement. **Incremental C99 modernization**—building on FrogComposband's existing clean ADTs and keeping `angband.live` (`main-gcu.c`) first-class—is dramatically higher ROI.

---

## 2. Confirmed Live Bugs, Data-Loss Hazards & Security Issues

Every issue below was verified directly in the upstream FrogComposband checkout:

| Severity | Issue | Exact Location | Impact |
|---|---|---|---|
| **Critical** | **Non-atomic savefile overwrite + ignored `EOF`** | [savefile.c](../../src/savefile.c#L73), [savefile.c](../../src/savefile.c#L128) | `savefile_open_write()` calls `fd_kill(name)` *before* writing the new file—any crash or disk-full destroys the previous valid save. `savefile_read_byte()` stores `getc()` into `byte` without checking `EOF`. |
| **Critical** | **Unsafe `SIGSEGV` panic-save handler** | [files.c](../../src/files.c#L3968-L4139) | Uses legacy `signal()` (even registering `SIGKILL` at line 4100) and invokes non-async-signal-safe `Term_*`/`malloc`/`fopen`/`save_player()` inside crash handlers—risking corrupting good saves during heap corruption. |
| **High** | **Shell command injection in sound hooks** | [main-gcu.c](../../src/main-gcu.c#L972-L973), [main-x11.c](../../src/main-x11.c#L2637-L2638) | Calls `system("./gcusound.sh ...")` / `system("./playwave.sh ...")` with unsanitized `sound_file[v]` strings from `sound.cfg`. |
| **High** | **Unescaped HTML `<meta>` dump export (XSS)** | [py_info.c](../../src/py_info.c#L2710-L2735) | Interpolates raw `player_name` and `died_from` into HTML `<meta>` tags with zero HTML escaping (risk for dump-hosting sites if not sanitized upstream). |
| **High** | **Linux builds silently unoptimized (`-O0`)** | [src/Makefile](../../src/Makefile#L15) | Appends `-O0` *after* `-O2`, forcing unoptimized debug builds by default. |
| **High** | **Curses silently disabled on modern Linux** | [acinclude.m4](../../acinclude.m4#L326-L350) | Only probes `ncursesw5-config`, missing `ncursesw6-config` and `pkg-config ncursesw`. Also `configure` lacks `+x` in git, and `configure.ac` has typos (`$with_noinstall` line 182, self-assignment line 214, `$with_sdl` in Win summary line 443). |
| **High** | **Broken SDL 1.2 & macOS Cocoa frontends** | [main-sdl.c](../../src/main-sdl.c#L2330), [main-cocoa.m](../../src/main-cocoa.m#L2770), [Makefile.osx](../../src/Makefile.osx#L19-L31) | Both call undefined `Term_mousepress()`; `Makefile.osx` hardcodes `-arch i386 -arch x86_64`, macOS 10.5, Vanilla's `org.rephial.angband`, and nonexistent `.hlp`/`tests` paths. |
| **Medium** | **`OFC_ALLERGY` operator precedence bug** | [dungeon.c](../../src/dungeon.c#L2294) | `(!get_race()->flags & RACE_IS_NONLIVING)` applies `!` before `&`; since `RACE_IS_NONLIVING` is `0x0001`, *any* race with any flag set evaluates to `0`, granting unintended allergy immunity. |
| **Medium** | **Chaotic personality bounds check bug** | [personality.c](../../src/personality.c#L115) | `if ((p_ptr->lev < 1) && (p_ptr->lev > 50)) return;` is tautologically false (`&&` should be `||`). |
| **Medium** | **`easy_damage` winner score inflation bug** | [py_info.c](../../src/py_info.c#L2682) | `((tulos - 6500000L) / 2) + 6500000L` fires when `total_winner` is true—so an `easy_damage` winner finishing under 6.5M XP (e.g., Coffee-break) gets their score *inflated* toward 6.5M. |
| **Medium** | **UB function-pointer casts & compiler warnings** | [wizard1.c](../../src/wizard1.c#L2291-L2459) | `_cmp_class_name(int, int)` cast to `vec_cmp_f` (undefined behavior). Across the codebase: 111 GCC 16 warnings (29 `-Wformat-overflow`, 8 `-Wmisleading-indentation`) and 78 Clang 23 warnings (5 `-Wformat-security`, uninitialized vars). |
| **Medium** | **Monster fear bark ID swap** | [monfear.txt](../../lib/file/monfear.txt#L40-L41) vs [r_info.txt](../../lib/edit/r_info.txt#L18892-L18906) | IDs `1059` (Noborta Kesyta, Yeek President) and `1060` (Mori Troll) are swapped, so fleeing Mori Trolls shout *"I'm a head of state! You can't *do* this!"* |
| **Low (Latent)** | **Possessor weapon-blows copy-paste bug** | [r_poss.c](../../src/r_poss.c#L866-L875) | Overwrites `info_ptr->blows_calc.max` three times instead of setting `.wgt` and `.mult`. Currently dormant only because all 12 `P:Blows:` lines in `r_info.txt` pass 1 arg, making it a latent landmine for content authors. |

---

## 3. Architecture & Engineering Audit

### What's Solid (Preserve and Build On)
- **Modern PosChengband C99 nucleus (~25.2k LOC):** Clean standalone ADTs (`c-string`, `c-vec`, `int-map`, `str-map`, `rect`—none include `angband.h`), the `z-doc.c` rich-text/HTML/help/spoiler engine (2,177 LOC), unified inventory containers (`inv`/`equip`/`pack`/`quiver`/`home`/`shop`), structured `monspell.c`/`gf.c`, and polymorphic `class_t`/`race_t` vtables.
- **No binary `.raw` cache baggage:** Already removed (`init2.c:408-420`, parsing takes ~150 ms).
- **Clean modern C compilation:** Compiles cleanly (exit 0) on both GCC 16.2.1 and Clang 23.1.5 once ncurses6 is pointed at, and `configure.ac` already has sanitizer (`SANITIZE_FLAGS`) scaffolding.

### Structural Debt & Engineering Bottlenecks
- **Monolithic coupling:** `angband.h` is included by 200/212 `.c` files (`defines.h` 6,223 LOC, `types.h` 2,173 LOC, `externs.h` 3,020 LOC with 2,503 `extern`s). Global singletons dominate (`p_ptr->` has 16,443 refs across 168 files). Giant switch monoliths include `do-spell.c` (9,483 LOC), `effects.c` (8,028), `cmd4.c` (7,711), `devices.c` (7,452), `autopick.c` (6,788), and `dungeon.c` (6,724).
- **Incomplete polymorphism & UI coupling:** Despite `classes.c:58`'s goal of one `pclass` switch, `p_ptr->pclass` still appears 871 times across 85 files. Engine files directly invoke `Term_*` (594 calls/49 files), `prt`/`put_str` (922/44), blocking `inkey`/`get_check` (287/71), and `msg_print`/`msg_format` (4,372/149).
- **Dead museum code:** 12 `.c`/`.m` files (17,594 LOC) aren't even in `Makefile.src`, including ~13.3k LOC of obsolete ports (`main-mac.c`, `main-dos.c`, `main-ibm.c`, `main-xaw.c`, `main-cap.c`), plus mixed CRLF/LF line endings (92 CRLF vs 172 LF in `src/`).
- **Memory safety & zero test suite:** 613 `sprintf`, 383 `strcpy`, 141 `strcat` vs 0 `snprintf`; zero automated tests and zero CI (only an unbuilt 41-LOC `z-doc-test.c`).
- **Brittle data/save boundaries:** Hundreds of hardcoded C ID constants mirror `lib/edit/` (593 `MON_*`, 339 `ART_*`, 187 `EGO_*`, 426 `SV_*`, 48 `DUNGEON_*`), legacy `FAKE_*_SIZE` string pools remain (`init2.c:417` literally has a `TODO` to remove them), `misc.txt` hardcodes manual array caps, and the v7 savefile is an untagged positional binary stream with 54 `savefile_is_older_than()` branches.
- **Licensing & distribution blind spot:** No `COPYING`/`LICENSE` file exists. 74 `src/*.[chm]` files carry the **1997 Ben Harrison non-commercial Angband license** (because ZAngband→Hengband→PosChengband forked before Vanilla Angband's GPLv2 relicensing). Only 3 backported files are dual-licensed GPLv2/Angband. This prevents inclusion in Debian `main`/Fedora and requires explicit non-FOSS license declaration on Flathub, alongside third-party IP awareness (Tolkien, Amber, Lovecraft, anime/manga uniques).

---

## 4. Gameplay Mechanics, Balance & Pacing

### Core Strengths to Amplify
- **Unmatched build space:** 74 races (47 standard incl. 13 Demigods & 9 Draconians; 27 Monster Races incl. 14 Dragons, 4 Demons, 5 Giants, 4 Elementals, 4 Trolls, 3 Golems, 2 Spiders, 2 Orcs, plus Living Ring, Sentient Sword, Living Armor, Quylthulg, Possessor, Mimic, Mummy) × 52 active classes (incl. 11 Weaponmaster specialties, 7 Warlock pacts, 5 Devicemaster specialties, 3 Disciple patrons, Skillmaster, Wild-Talent, Magic-Eater, Mirror-Master, Time-Lord, Ninja-Lawyer, Politician) × 21 personalities × 152 mutations.
- **Data-driven body anatomy ([b_info.txt](../../lib/edit/b_info.txt)):** 113 body templates dynamically drive equipment slots (6-arm Marilith, multi-head Hydra, Beholder eye stalks, Jelly belly `ANY` slots, zero-slot Living Ring riding a Ringbearer).
- **Smart modern systems already built in:** SP-regenerating wands/staves/rods (`devices.c`), 6-tier Fear (`fear.c`), Artifact Reforging scaled by Fame (`artifact.c`), unbounded Home + trophy Museum (`home.c`), modernized Nexus (no permanent stat-scrambling), tuned `no_selling` piecewise gold curve (`6.05x` at DL1 → `1.55x` at DL100 in `object2.c`), and built-in Coffee-break / Instant-Coffee / No-Wilderness pacing modes.

### Core Pain Points & Modernization Opportunities
1. **Buff upkeep & `DISPEL_MAGIC` yo-yo:** `player_type` tracks 89 timed effects, and `dispel_player()` ([effects.c](../../src/effects.c#L658-L767)) strips ~79 of them in one cast. Endgame boss fights devolve into re-buffing cycles and teleport-scumming.
   - *Fix:* Change `DISPEL_MAGIC` to strip 1–2 buffs or halve durations (with a save/cooldown), and explore sustained/toggleable aura buffs (reserving a flat % of max SP) for routine utility buffs.
2. **Endgame sudden-death & summon cascades:** +45 speed bosses (`Serpent`, `Shiva`, `Unicorn of Order`) combining `HAND_DOOM`, 600-damage `ROCKET`/`BR_CHAOS`, and `S_CYB`/`S_UNIQUE` summon chains (where `anti_summon` only blocks 2/3 of casts) create abrupt double-turn deaths and Healing-stockpile grinding.
   - *Fix:* Add a 1-turn spawn cooldown for newly summoned monsters (cannot immediately act or chain-summon) and cap `S_CYBER`/`S_UNIQUE` recursion; add telegraphed warnings for lethal breath/burst ranges.
3. **Unwarned trap/challenge builds & class crowding:** Challenge/joke picks (`PERS_FRAGILE`, `PERS_LAZY`, `PERS_UNLUCKY`, `CLASS_TOURIST`) and overpowered picks (`PERS_MUNCHKIN`) sit unlabeled alongside standard choices; 7 pure-arcane casters and 3 martial artists overlap heavily.
   - *Fix:* Keep the full kitchen-sink roster intact, add clear birth badges (`[Beginner-Friendly]`, `[Challenge]`, `[Exotic Body]`, `[Overpowered]`), and gradually differentiate overlapping classes through distinct passives rather than cutting them.
4. **Gear-swap micro & inventory pressure:** `weight_limit()` was halved from Hengband (`adj_str_wgt * 50`), and with 18 resistances, situational immunities, and `res_save_inventory()` requiring 3x resist (`72%`) to fully prevent pack destruction (1x resist `50%` still leaves ~24% destruction risk), inventory juggling is intense. Exotic monster bodies still discard 70–90% of drops.
   - *Fix:* Add named quick-swap loadouts / 1-key utility swaps (digging/light), soften early carry encumbrance, and expand Fame-based Reforging or body-adapted conversion sinks so late-game gold stays meaningful.
5. **Pacing & hidden options:** Standard runs take 40–100+ hours while Coffee-break mode, `no_selling`, `easy_id`, and `easy_lore` are hidden or disabled by default.

---

## 5. UI, UX, Visuals & Onboarding

### Surprising Strengths Under the Hood
- **`z-doc.c`** provides hyperlinked, colored, searchable, HTML-exportable in-game documentation and character sheets.
- **`obj_prompt.c`** gives tabbed Inventory/Equipment/Quiver/Floor dialogs with live uppercase inspection and `?` context help.
- **`cmd3.c` Monster/Object lists (`[` / `]`)** already support direct inspect, target (`*`), and Dijkstra travel (`J`), alongside `H` (journey to nearest unseen object) and `^G` (vacuum wanted loot/ammo).
- **`main-gcu.c`** already has CLI split-pane tiling (`-left`, `-right`, `-top`, `-bottom`) and 256-color/32-color (`ALLOW_XTRA_COLOURS = 1` by default in `configure.ac`) terminal support.
- **`py_birth.c`** already uses clean 30-point-buy stats and includes a curated Beginner Mode.

### Critical UX Friction & High-Impact Fixes
1. **Zero Equipment Comparison (Highest-ROI Single Feature):** `obj_info.c` cannot preview what equipping an item will do. Players must equip, open `C`, scroll 100+ lines, swap back, and compare from memory across 12–16 slots and 18 resistances.
   - *Fix:* Run a lightweight simulated `calc_bonuses()` / `display_weapon_info()` delta inside `obj_info.c` (`DPS: 142 → 189 (+47)`, `Blows: 4.0 → 4.5`, `AC: +12`, `Resists: +rPois, -rFire`, `Fail: 5% → 8%`).
2. **Hostile Out-of-the-Box Defaults ([tables.c](../../src/tables.c#L2110-L2620)):** Pure UI clarity features ship `FALSE`: `display_path`, `flush_disturb`, `display_hp_bar`, `display_sp_bar`, `show_damage_range`, `show_power`, `shops_mark_unseen`, `display_distance`, `display_skill_num`, `exp_need`.
   - *Fix:* Flip pure-UI defaults ON immediately and offer a 1-key **Modern vs. Classic Defaults** preset in `=`.
3. **HUD & Status-Bar Overflow ([xtra1.c](../../src/xtra1.c#L448)):** 195 `BAR_*` flags cram into a 1-line bottom bar; sidebar `ROW_EFFECTS` overflows off 24-row screens.
   - *Fix:* Pin critical debuffs (Paralysis, Blind, Confused, Poison, Cut, Stun, Low HP) to the front; add compact `PW_RESIST_SUMMARY` and `PW_EQUIP_COMBAT` subwindow types.
4. **Lethal Danger & Input-Buffering Safeguards:** `hitpoint_warn` only fires on the *first* crossing below 50% HP (not subsequent massive hits), `flush_disturb` defaults OFF, and there is no `force_more` on sighting deadly/out-of-depth uniques.
   - *Fix:* Trigger forced-Space warning on *any* hit below `hitpoint_warn` or >35% max HP lost in one turn, add optional lethal-unique `force_more`, and add ToME4-style **post-death damage recaps** showing the exact lethal sequence.
5. **No True Auto-Explore & Cryptic Autopick:** `travel_flow()` Dijkstra pathing already exists, making BFS **Auto-Explore** (DCSS `o`-style, stopping on monsters, unseen items, stairs, doors, low HP) very achievable. Meanwhile, the powerful 6,788-LOC Mogaminator (`autopick.c`) lacks a simple one-key **"Ignore/Destroy this item kind"** action from `obj_prompt`/`k`.
6. **Fragmented Frontends, Missing Tiles & No Resize:** `main-gcu.c` lacks `KEY_RESIZE`/`SIGWINCH` dynamic reflow (hurting `angband.live` and terminal users); `main-x11.c` requires archaic XLFD font env vars and has no Wayland/Xft; `main-win.c` lacks HiDPI awareness; `main-sdl.c` and `main-cocoa.m` are broken; `graf-new.prf` leaves **23.3% of monsters (325/1,394)** unmapped in tile mode; gameplay mouse support is zero.
7. **Onboarding Friction:** Promote `tang.txt` (*The Newbie Guide*) to the top of `lib/help/start.txt`, add case-insensitive cross-file help search + a searchable Command Palette (replacing the outdated `Enter` `command_menu`), separate QoL options from Challenge modes on the birth screen, and reconsider Beginner Mode's default (Hobbit Burglary Rogue is flavorful as a Bilbo homage, though a Dwarf/High-Elf Warrior or Paladin is more forgiving for first-timers).

---

## 6. Game Content, Worldbuilding & Authoring Ergonomics

### Content Inventory (Verified)
- **World:** 99×66 wilderness (`w_info.txt`), 7 overworld towns + 2 compact towns (`t_lite.txt`, `t_ulite.txt`), 43 dungeons (`d_info.txt`, DL 1–127 plus Hell DL 666–696 & Heaven DL 555–586, 4 mythic pantheons, 4 random wilderness dungeons, and `SUBSTITUTE_*` run-to-run swaps), 92 quest entries (`q_info.txt`: 81 fixed/custom, 10 Angband Random Quests, 1 Purple Unique).
- **Entities:** 1,394 monsters (442 uniques incl. 12 Amberites), 392 fixed artifacts, 160 ego types, 537 base object kinds, 188 terrain features, 500 room/vault/encounter templates (65 encounters, 277 rooms, 158 vaults), 20 rotating ASCII title screens, 135 speaking uniques.

### Content Debt & Authoring Friction
- **Positional integer nightmares:** `s_info.txt` (17,269 lines of raw `tval/sval` integer rows × 52 classes), `m_info.txt` (6,703 lines of unnamed ordinal spell rows), `d_info.txt` baking raw IDs into flag names (`FINAL_GUARDIAN_1391`, `SUBSTITUTE_38`), and `q_*.txt` still using `$QUEST24`/`K:86` even though `MON(name)` and `ART(name)` were already modernized.
- **Stale docs & broken mirrors:** `lib/edit/help_upd.txt` is stuck at `V:7.1.toffee.5`, so committed `lib/help/MonsterRaces.txt`, `text/`, and `html/` completely omit `7.1.salmiak` and **Mummy**; 12 top-level help files are missing from `html/`/`text/`; `design/dungeons.ods` only covers 24 of 43 dungeons.
- **Lore & reward gaps:** **154/392 fixed artifacts (39.3%)**—including iconic ones like `'Crimson'`, `'Frakir'`, `'Terror Mask'`—and **82/1,395 monsters** have zero `D:` description. Ten non-random dungeons (including `Anti-magic cave`, `Anti-melee cave`, `Castle`, and the Pantheon dungeons) lack `FINAL_*` rewards.
- **Dead/stray repo clutter:** Accidental personal deploy script `lib/edit/update.sh`, root `my-windows` (calling nonexistent `./my-configure`), `/play`, `/build`, `t_lite.old`, corrupted `book-0_jp.txt`, 13 dead-platform `lib/pref/` files, 3 unused quest files (`q_logrus_master.txt`, `q_pumpkins.txt`, `q_vapor.txt`; `q_removed.txt` is an intentional save-compat stub), empty `lib/xtra/sound/` & `lib/xtra/music/` dirs, and 3 non-UTF-8 files (`book-0_jp.txt`, `picktype.prf`, `proxy.prf`).
- **Tonal whiplash:** Alongside genuinely great writing (`corny.txt` banking T&C satire, `q_apina.txt`, `q_eddies.txt`, Kalevala/Pantheon/Amber mythos) sits dated 1990s parody (`q_microsoft.txt` / `Bull Gates`) and undescribed Hengband anime drops (`Dio Brando`, `Kenshirou`, `Ohmu`).

---

## 7. External Ecosystem & Community Growth Strategy

- **`angband.live` is the #1 player acquisition & community funnel** (>1,300 FCPB ladder dumps, live spectating, chat, forums). Every engineering and UX decision must keep Linux `--with-gcu`, 256/32-color rendering, `--with-no-install`, and the `py_info.c:2710-2735` HTML `<meta>` ladder-dump schema rock-solid.
- **Unify rather than fragment (`Gliktch/froxcomposband`):** An active savefile-compatible bugfix/QoL fork already exists on `angband.live` with 50+ fixes (live subwindow refreshes, awake-first monster sorting, non-committing look-only world map, `--with-no-install`). **Audit and merge/align with FroxComposband** before starting a fresh fork.
- **Modern distribution:** Automate GitHub Releases via GitHub Actions for Windows zip, macOS universal/Apple Silicon `.dmg`, and Linux AppImage (plus Flathub once licensing is clarified).
- **Living web documentation:** Auto-generate Sphinx/ReadTheDocs reference docs (like `angband.readthedocs.io`) directly from `src/spoilers.c` + `lib/edit/` in CI, anchored by a concise *"First 30 Minutes"* guide derived from `tang.txt`.
- **Savefile & ladder discipline:** Preserve v7 savefile read compatibility across minor releases (the #1 reason players trusted FroxComposband) and coordinate any scoring or gameplay-default changes cleanly with `angband.live` version buckets (`7.2` / `8.0`).

---

## 8. Prioritized 4-Stage Modernization Roadmap

```mermaid
flowchart LR
    S0["Stage 0: Stabilize & Unify\n(1-2 wks, v7-compat)"] --> S1["Stage 1: High-Impact UX\n(2-4 wks, v7-compat)"]
    S1 --> S2["Stage 2: 7.2 Engine & Gameplay\n(1-3 mos, v7-compat)"]
    S2 --> S3["Stage 3: 8.0 Modern Client & v8 Saves\n(3-6 mos)"]
```

### Stage 0 — Stabilize, Secure & Unify (1–2 weeks, 100% v7 save-compatible)
- **Ecosystem check:** Audit `Gliktch/froxcomposband` for proven bugfixes and QoL commits to cherry-pick or align around.
- **Safety & security:** Atomic save writes (`*.tmp` + `fsync` + `rename` + `.bak`, panic saves to `.panic`), check `EOF` in `savefile_read_byte()`, safe `sigaction()` handler, remove `system()` sound hooks, HTML-escape `py_info.c` `<meta>` tags, add explicit `COPYING` / licensing clarity.
- **Build & bug cleanup:** Fix `src/Makefile:15` (`-O0`), `acinclude.m4` (ncursesw6/`pkg-config`), `configure.ac` typos, `chmod +x configure`; fix confirmed bugs (`dungeon.c:2294`, `personality.c:115`, `r_poss.c:869-875`, `py_info.c:2682`, `wizard1.c`, `monfear.txt:40-41`, `-Wformat-security`/`-Wmisleading-indentation`); prune ~13.3k LOC of dead platform ports (`main-mac/dos/ibm/xaw/cap.c`) and stray scripts (`lib/edit/update.sh`, `t_lite.old`, etc.).
- **CI foundation:** GitHub Actions building Linux (GCC + Clang + ASan/UBSan) and Windows (MinGW), automated `lib/help/` spoiler & HTML sync, and a Python `lib/edit/` + `lib/file/` referential-integrity validator.

### Stage 1 — Zero-Risk, High-Impact UX & Onboarding (2–4 weeks, v7-compatible)
- **Modern pure-UI defaults:** Enable `display_path`, `flush_disturb`, `display_hp_bar`, `display_sp_bar`, `show_damage_range`, `show_power`, `shops_mark_unseen`, `display_distance`, `display_skill_num`, `exp_need` with a 1-key **Modern / Classic** preset toggle.
- **Terminal & `angband.live` polish:** Add `KEY_RESIZE`/`SIGWINCH` reflow to `main-gcu.c` and clean subwindow layout presets.
- **Safety & onboarding:** Repeat-hit `hitpoint_warn` + lethal-unique `force_more`; promote `tang.txt` onto `start.txt`; add birth-screen difficulty/synergy badges (`[Beginner]`, `[Challenge]`, `[Exotic Body]`); surface Coffee-break mode alongside Standard; add one-key ignore/autopick rule creation from `obj_prompt`/`k`; raise message log buffer (`500 → 5,000+`) with case-insensitive `/` search.

### Stage 2 — Signature In-Engine Modernization (`7.2` milestone, 1–3 months)
- **Gameplay & UX standouts:**
  - **Simulated equipment comparison delta** in `obj_info.c` (DPS, blows, AC, resists, spell fail-rate diff).
  - **True BFS Auto-Explore** built on existing `travel_flow()`.
  - Compact `PW_RESIST_SUMMARY` / `PW_EQUIP_COMBAT` subwindows + priority-pinned status bar + ToME4-style **post-death damage recap** + searchable Command Palette.
  - Fix unfair endgame mechanics: tame `DISPEL_MAGIC` (strip 1–2 buffs or halve durations), add 1-turn spawn cooldown to stop summon chains, add quick-swap loadouts.
  - Coordinate with `angband.live` on versioned gameplay defaults (`no_selling`, `easy_id`, `easy_damage` scoring).
- **Testing & data ergonomics:**
  - Headless `main-test.c` + LibFuzzer harnesses (`load.c`, `init1.c`, `autopick.c`) + v7 save & HTML dump-schema regression tests.
  - Eliminate `misc.txt` manual caps and `FAKE_*_SIZE` pools via `c-vec`; migrate `d_info.txt`/`q_*.txt` numeric IDs to symbolic keys (`str-map.c`); replace `s_info.txt`/`m_info.txt` positional walls with sparse symbolic definitions.
  - Community lore pass for the 154 undescribed artifacts & 82 undescribed monsters + capstone rewards for rewardless dungeons.

### Stage 3 — Modern Cross-Platform Desktop Client (`8.0` milestone, 3–6 months)
- **Lean SDL2 + SDL_ttf + HiDPI frontend:** Replace broken `main-sdl.c`, `main-cocoa.m`, and archaic `main-x11.c` with a clean cross-platform SDL2 client (Linux Wayland/X11, macOS Apple Silicon `.dmg`, Windows zip, Linux AppImage) featuring crisp TTF fonts, multi-window layouts without env vars, optional hover/click mouse ergonomics, and complete tile-mapping validation (0% unmapped monsters/objects).
- **Savefile v8 & architectural hygiene:** Chunk-tagged v8 savefiles with section lengths + CRC32 (plus CI-verified v7 importer), bounded string hygiene (`snprintf` replacing 613 `sprintf`), and progressive `ui-event` decoupling.

---

## 9. Open Design Decisions for Your Input

Before we turn this into an implementation plan (or combine it with your ideas), these five high-leverage design forks are genuine **product taste calls** rather than purely technical fixes:

1. **Fork & community strategy:** Do you want to build a personal/modernized fork directly off `sulkasormi/frogcomposband`, inspect & incorporate `Gliktch/froxcomposband`'s fixes first, or aim to make this an actively maintained community successor targeting `angband.live`?
2. **Identification philosophy:** Keep classic single-step ID (`easy_id = TRUE` default, preserving ID scrolls/staves/spells and Sorcery/Archaeologist value) OR move all the way to Vanilla Angband 4.2's **Rune-based ID + ID-by-use** (zero ID tedium, bigger class/flavor shift)?
3. **Default world & pacing:** Keep the sprawling 7-town / 43-dungeon wilderness as default (with safe fast-travel between discovered locations), or promote **Coffee-break / No-Wilderness** as the co-equal headline mode on the birth screen?
4. **Inventory destruction & food clock:** Soften inventory destruction so 1x resistance (`50%`) fully protects pack items (preserving resist incentives while stopping rage-inducing losses), or remove elemental pack destruction / generic hunger clocks altogether?
5. **Tonal curation & desktop vs. terminal priority:** Keep all classic meme/parody content (`q_microsoft.txt`, anime uniques) untouched, gate it behind an optional birth toggle, or leave content untouched while focusing first on **terminal (`angband.live`/GCU) + in-engine UX** vs. **modern desktop GUI (SDL2 + tiles)**?
