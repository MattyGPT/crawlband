# Terminal (GCU) Window Layout Options

The curses frontend (`-mgcu`) can split your terminal into a main map window
and up to **7 extra sub-windows** (inventory, equipment, messages, monster
recall, etc.). You set the layout with *subopts*: arguments that come after
`--` on the command line.

```sh
crawlband -mgcu -- [layout options...]
```

> These options only apply to the GCU/curses frontend. The SDL2 frontend saves
> its window layout in `sdl2-layout.ini` in your user directory instead.

Implementation: `init_gcu()` in `src/main-gcu.c`.

---

## Options

| Option | Argument | Effect |
|---|---|---|
| `-right`  | `WxH1,H2,...` | Adds a column of windows `W` wide on the right edge, stacked top to bottom with heights `H1`, `H2`, ... |
| `-left`   | `WxH1,H2,...` | Same as `-right`, but on the left edge. |
| `-bottom` | `W1,W2,...xH` | Adds a row of windows `H` tall along the bottom edge, placed left to right with widths `W1`, `W2`, ... |
| `-top`    | `W1,W2,...xH` | Same as `-bottom`, but along the top edge. |
| `-spacer` | `CXxCY`       | Sets the gap between windows: `CX` columns horizontally, `CY` rows vertically. Default is `1x1`. |

### Size syntax

- The list of sizes is comma-separated. Each number in the list adds one window.
- `*` means "use whatever space is left." In practice you only want it as the
  last entry in a list.
  - **Shell quoting tip (`zsh` / `bash`):** Always quote arguments containing `*`
    so your shell does not try to expand them as filename globs (for example,
    `crawlband -mgcu -- -right '30x27,*' -bottom '*x7'`).
- For `-left`/`-right`, the **single** number before the `x` is the strip
  width, and the **list** after it gives the window heights.
- For `-top`/`-bottom`, the **list** before the `x` gives the window widths,
  and the **single** number after it is the strip height.
- The width or height of a strip is never less than 2.

---

## How layout works

Think of the screen as one rectangle. Each strip option, **taken in the order
you wrote it**, cuts a strip off one edge of the space that is still free.
Whatever is left at the end becomes the map window (Term-0).

Some consequences:

1. **Order matters.** A strip you specify first takes the full length of its
   edge. Strips you specify later only get the space that is still free.
2. **Windows are numbered in the order they are created.** Term-1, Term-2, ...
   follow the order on the command line. Because the frontend can't show you
   these numbers, you need this order when you assign window contents in the
   in-game window setup screen (`=` options menu).
3. **Spacers take space too.** After each strip, the spacer gap is removed
   from the free space, and the gap is also placed between windows inside the
   strip.
4. **`-spacer` only affects strips that come after it.** Put it first if you
   want it to apply to every strip.
5. You can repeat options. For example, two `-right` strips give you two
   side-by-side columns.

---

## Examples

All diagrams assume the default `1x1` spacer. `COLS` and `LINES` are the
terminal's size.

### Right column first, then bottom row

```sh
crawlband -mgcu -- -right 30x27,* -bottom *x7
```

```
+-----------------------------+ +----------------+
| Term-0: Map                 | | Term-1         |
| (COLS-31) x (LINES-8)       | | 30 x 27        |
|                             | +----------------+
+-----------------------------+ | Term-2         |
| Term-3: (COLS-31) x 7       | | 30 x (LINES-28)|
+-----------------------------+ +----------------+
```

The right column takes the full height. The bottom row only spans the width
that is left.

### Bottom row first, then right column

```sh
crawlband -mgcu -- -bottom *x7 -right 30x27,*
```

```
+-----------------------------+ +----------------+
| Term-0: Map                 | | Term-2         |
| (COLS-31) x (LINES-8)       | | 30 x 27        |
|                             | +----------------+
|                             | | Term-3         |
+-----------------------------+ +----------------+
+------------------------------------------------+
| Term-1: COLS x 7                               |
+------------------------------------------------+
```

Now the bottom row takes the full width, and the window numbers are
different.

### Bottom row split into several windows

```sh
crawlband -mgcu -- -bottom 60,*x8
```

This adds two bottom windows that are 8 rows tall: Term-1 is 60 columns wide,
and Term-2 uses the rest of the width.

### Left and right columns with no gaps

```sh
crawlband -mgcu -- -spacer 0x0 -left 32x* -right 40x20,20,*
```

This adds one full-height window on the left (Term-1) and three stacked
windows on the right (Term-2..4), with no gaps between any of them.

---

## Limits and errors

| Constraint | Value / behavior |
|---|---|
| Max total windows (map included) | 8 (`MAX_TERM_DATA`) |
| Minimum map size | 80 x 24 (`MAP_MIN_CX` x `MAP_MIN_CY`) |
| `*` value | Stored internally as 255 and then clipped to the space that is left |

The game exits with an error message if:

- A strip option has no size argument, or the size has no `x`.
- A strip's width (or height) is as large as, or larger than, the space left.
- A window inside a strip ends up with no room because the earlier entries
  already used the whole strip.
- More than 8 windows are requested.
- The space left for the map is smaller than 80x24.

> [!TIP]
> If you get an error about the map size, make your terminal bigger, make the
> strips smaller, or use `-spacer 0x0` to get back the gap rows and columns.

---

## Assigning window contents

After the game starts, open the options menu (`=`) and go to the window
settings. Use the Term-N numbers from the order above to pick what each
sub-window shows. These choices are saved with your preferences.
