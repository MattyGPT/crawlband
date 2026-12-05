#ifndef INCLUDED_SDL2_VFX_H
#define INCLUDED_SDL2_VFX_H

#include "h-basic.h"

/*
 * CrawlBand Clean-Room Non-Blocking Combat VFX & Polish Contract (v1.3.0)
 *
 * Strictly cosmetic, <120ms snappy ring-buffer animations rendered over
 * already-resolved turn state in SDL2. Compiles to zero-cost no-ops when
 * USE_SDL2 is disabled (e.g. GCU-only terminal builds).
 */

enum {
    INPUT_MODE_KEYBOARD = 0,
    INPUT_MODE_GAMEPAD  = 1,
    INPUT_MODE_TOUCH    = 2
};

typedef struct {
    bool vfx_enabled;      /* Non-blocking combat VFX (lunges, popups, trails, sparks) */
    bool depth_25d;        /* HD-2D tabletop raised wall south-faces & cast shadows */
    bool idle_motion;      /* Integer +-1px flying hover bob & subtle water/shrine life */
    bool minimap_enabled;  /* Compact explored level minimap in right sidebar (Alt+M) */
    bool audio_enabled;    /* Procedural CC0 retro SFX (default OFF on web until opt-in) */
    int  audio_volume;     /* 0..100 (default 35) */
    bool low_hp_vignette;  /* Subtle crimson edge vignette below 30% HP (honors no_screen_flash) */
    int  input_mode;       /* INPUT_MODE_KEYBOARD / GAMEPAD / TOUCH */
} sdl2_vfx_opts_t;

#ifdef USE_SDL2

extern sdl2_vfx_opts_t sdl2_vfx_opts;

/* Lifecycle */
extern void sdl2_vfx_init(void);
extern void sdl2_vfx_reset(void);
extern void sdl2_vfx_tick(u32b now_ms);
extern bool sdl2_vfx_is_active(void);

/* Fire-and-forget gameplay event emitters (non-blocking, pure cosmetic) */
extern void sdl2_vfx_melee(int src_y, int src_x, int dst_y, int dst_x,
                           int dam, bool is_crit, bool is_player_attacker, int mon_id);
extern void sdl2_vfx_popup(int y, int x, cptr text, byte term_attr);
extern void sdl2_vfx_projectile(int y0, int x0, int y1, int x1, int gf_type);
extern void sdl2_vfx_sparks(int y, int x, int gf_type, int count);
extern void sdl2_vfx_bowling(int y0, int x0, int y1, int x1, int dam);
extern void sdl2_vfx_beam(int y0, int x0, int y1, int x1, int gf_type);
extern void sdl2_vfx_hp_drain(int mon_id, int old_hp_pct, int new_hp_pct);

/* Per-frame renderer queries (used by sdl2-tiles.c and main-sdl2.c) */
extern void sdl2_vfx_actor_offset(int cy, int cx, int mon_id, bool is_player,
                                  int *dx_px, int *dy_px, bool *hit_flash);
extern void sdl2_vfx_camera_nudge(int *dx_px, int *dy_px);
extern int  sdl2_vfx_hp_ghost_pct(int mon_id, int cur_hp_pct);
extern void sdl2_vfx_render_overlay(void *sdl_renderer,
                                    int map_px_x, int map_px_y,
                                    int map_px_w, int map_px_h,
                                    int cam_x, int cam_y,
                                    int tile_w, int tile_h,
                                    u32b now_ms);

#else /* !USE_SDL2: zero-cost no-op stubs for GCU-only builds */

#define sdl2_vfx_init()                                              ((void)0)
#define sdl2_vfx_reset()                                             ((void)0)
#define sdl2_vfx_tick(now_ms)                                        ((void)sizeof(now_ms))
#define sdl2_vfx_is_active()                                         (FALSE)
#define sdl2_vfx_melee(sy, sx, dy, dx, dam, crit, is_py, mid)        ((void)sizeof(sy), (void)sizeof(sx), (void)sizeof(dy), (void)sizeof(dx), (void)sizeof(dam), (void)sizeof(crit), (void)sizeof(is_py), (void)sizeof(mid))
#define sdl2_vfx_popup(y, x, text, attr)                             ((void)sizeof(y), (void)sizeof(x), (void)sizeof(text), (void)sizeof(attr))
#define sdl2_vfx_projectile(y0, x0, y1, x1, gf)                      ((void)sizeof(y0), (void)sizeof(x0), (void)sizeof(y1), (void)sizeof(x1), (void)sizeof(gf))
#define sdl2_vfx_sparks(y, x, gf, ct)                                ((void)sizeof(y), (void)sizeof(x), (void)sizeof(gf), (void)sizeof(ct))
#define sdl2_vfx_bowling(y0, x0, y1, x1, dam)                        ((void)sizeof(y0), (void)sizeof(x0), (void)sizeof(y1), (void)sizeof(x1), (void)sizeof(dam))
#define sdl2_vfx_beam(y0, x0, y1, x1, gf)                            ((void)sizeof(y0), (void)sizeof(x0), (void)sizeof(y1), (void)sizeof(x1), (void)sizeof(gf))
#define sdl2_vfx_hp_drain(mid, oldp, newp)                           ((void)sizeof(mid), (void)sizeof(oldp), (void)sizeof(newp))

#endif /* USE_SDL2 */

#endif /* INCLUDED_SDL2_VFX_H */
