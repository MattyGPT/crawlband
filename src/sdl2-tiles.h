#ifndef INCLUDED_SDL2_TILES_H
#define INCLUDED_SDL2_TILES_H

#include "angband.h"

#ifdef USE_SDL2

#ifndef SDL_MAIN_HANDLED
#define SDL_MAIN_HANDLED
#endif
#include <SDL.h>
#include "ui-tile-query.h"

/*
 * CrawlBand M3 / v1.1.0: SDL2 5-Layer CC0 32x32 Tile Atlas Loader & GPU Renderer
 *
 * Loads lib/xtra/dcss32/atlas_{dngn,mon,item,player,misc,custom}.png via libpng,
 * indexes lib/xtra/dcss32/tiles_index.txt, and maps lib/pref/tiles-dcss32.prf
 * (F:, K:, A:, R:, P:, B:) into fast O(1) lookup tables for 5-layer compositing.
 */

#define TILE_ATLAS_DNGN   0
#define TILE_ATLAS_MON    1
#define TILE_ATLAS_ITEM   2
#define TILE_ATLAS_PLAYER 3
#define TILE_ATLAS_MISC   4
#define TILE_ATLAS_CUSTOM 5
#define TILE_ATLAS_COUNT  6

/* Initialize atlases and mappings for the given SDL_Renderer.
 * Returns TRUE if all atlases and mappings loaded cleanly; FALSE falls back
 * gracefully to crisp HiDPI TTF ASCII mode. */
extern bool sdl2_tiles_init(SDL_Renderer *renderer);

/* Destroy all GPU textures and free tile tables cleanly. */
extern void sdl2_tiles_shutdown(void);

/* Returns TRUE iff tile atlases and mappings are currently loaded and ready. */
extern bool sdl2_tiles_available(void);

/* Render Layers 1..4 of a single dungeon tile into pixel square `dst`. */
extern void sdl2_tiles_draw_cell(SDL_Renderer *renderer, const tile_cell_t *cell,
                                 const SDL_Rect *dst);

/* Render Layer 5 cursor highlight (hover or look/target cursor) onto `dst`. */
extern void sdl2_tiles_draw_cursor(SDL_Renderer *renderer, const SDL_Rect *dst,
                                   bool is_target, bool is_hover);

/* Render Layer 5 projectile/explosion effect onto `dst` given Term 0 attr/char. */
extern void sdl2_tiles_draw_fx(SDL_Renderer *renderer, const SDL_Rect *dst,
                               byte attr, char ch);

/* Reset LOS cross-fade grid (e.g. on level change) & query active transitions. */
extern void sdl2_tiles_reset_los_fade(void);
extern bool sdl2_tiles_has_active_fade(u32b now_ms);

#endif /* USE_SDL2 */

#endif /* INCLUDED_SDL2_TILES_H */
