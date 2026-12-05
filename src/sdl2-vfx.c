/* File: sdl2-vfx.c */

/*
 * CrawlBand v1.3.0: Clean-Room Non-Blocking Combat VFX & Polish Engine
 *
 * Pure cosmetic 60 FPS ring-buffer animations rendered over already-resolved
 * turn state in SDL2: melee lunges & target recoil, floating GF_* color-coded
 * damage/status popups, elemental projectile trails & beams, Knockback-Bowling
 * slide trails & collision dust rings, size-scaled 2x2 pixel sparks, trailing
 * monster HP-bar drain, pulsing Wind-Up Beam lock-on vectors, and soft low-HP
 * edge vignette. Strictly non-blocking (<120ms combat snappy) and zero mallocs.
 *
 * Copyright (c) 2026 CrawlBand contributors.
 *
 * This file may be redistributed under the terms of the GNU General Public
 * License, version 2 or (at your option) any later version.
 */

#include "angband.h"
#include "gf.h"
#include "sdl2-vfx.h"

#ifdef USE_SDL2

#ifndef SDL_MAIN_HANDLED
#define SDL_MAIN_HANDLED
#endif
#include <SDL.h>
#include <ctype.h>
#include <string.h>
#include "sdl2-tiles.h"

/* Global visual/audio/controls polish options (persisted by main-sdl2.c) */
sdl2_vfx_opts_t sdl2_vfx_opts = {
    TRUE,                /* vfx_enabled */
    TRUE,                /* depth_25d */
    TRUE,                /* idle_motion */
    FALSE,               /* minimap_enabled */
    FALSE,               /* audio_enabled (opt-in via HUD) */
    35,                  /* audio_volume */
    TRUE,                /* low_hp_vignette */
    INPUT_MODE_KEYBOARD  /* input_mode */
};

/* Ring buffer capacities (all static, zero heap allocation) */
#define VFX_MAX_LUNGES   64
#define VFX_MAX_POPUPS   64
#define VFX_MAX_TRAILS   32
#define VFX_MAX_SPARKS   96
#define VFX_MAX_BOWLS    16
#define VFX_MAX_HPDRAIN  32

/* Durations in milliseconds (snappy, non-blocking) */
#define VFX_LUNGE_MS     85u
#define VFX_RECOIL_MS    65u
#define VFX_POPUP_MS     450u
#define VFX_PROJ_MS      105u
#define VFX_BEAM_MS      140u
#define VFX_BOWL_MS      115u
#define VFX_SPARK_MS     240u
#define VFX_HPDRAIN_MS   160u
#define VFX_SHAKE_MS     45u

typedef struct vfx_lunge_t
{
    bool active;
    bool is_player;
    bool is_recoil;
    int  mon_id;
    int  cy;
    int  cx;
    int  dir_x;      /* -1, 0, +1 */
    int  dir_y;      /* -1, 0, +1 */
    int  amp_px;     /* peak displacement in pixels */
    u32b start_ms;
    u32b dur_ms;
} vfx_lunge_t;

typedef struct vfx_popup_t
{
    bool active;
    int  cy;
    int  cx;
    int  x_jitter;
    char text[24];
    byte r;
    byte g;
    byte b;
    u32b start_ms;
    u32b dur_ms;
} vfx_popup_t;

typedef struct vfx_trail_t
{
    bool active;
    bool is_beam;
    int  y0;
    int  x0;
    int  y1;
    int  x1;
    byte r;
    byte g;
    byte b;
    u32b start_ms;
    u32b dur_ms;
} vfx_trail_t;

typedef struct vfx_spark_t
{
    bool active;
    int  cy;
    int  cx;
    int  vx_fp;      /* fixed-point (px * 256) per second */
    int  vy_fp;
    byte r;
    byte g;
    byte b;
    u32b start_ms;
    u32b dur_ms;
} vfx_spark_t;

typedef struct vfx_bowl_t
{
    bool active;
    int  y0;
    int  x0;
    int  y1;
    int  x1;
    u32b start_ms;
    u32b dur_ms;
} vfx_bowl_t;

typedef struct vfx_hpdrain_t
{
    bool active;
    int  mon_id;
    int  old_pct;
    int  new_pct;
    u32b start_ms;
    u32b dur_ms;
} vfx_hpdrain_t;

typedef struct vfx_state_t
{
    bool initialized;
    u32b now_ms;
    u32b prng;
    int  active_count;

    /* Subtle 1-frame camera nudge on crits/lethal blows */
    bool shake_active;
    int  shake_dx;
    int  shake_dy;
    u32b shake_start_ms;

    int lunge_head;
    int popup_head;
    int trail_head;
    int spark_head;
    int bowl_head;
    int hpdrain_head;

    vfx_lunge_t   lunges[VFX_MAX_LUNGES];
    vfx_popup_t   popups[VFX_MAX_POPUPS];
    vfx_trail_t   trails[VFX_MAX_TRAILS];
    vfx_spark_t   sparks[VFX_MAX_SPARKS];
    vfx_bowl_t    bowls[VFX_MAX_BOWLS];
    vfx_hpdrain_t hpdrains[VFX_MAX_HPDRAIN];
} vfx_state_t;

static vfx_state_t vfx;

static u32b vfx_now(void)
{
    return (u32b)SDL_GetTicks();
}

static u32b vfx_rand(void)
{
    u32b x = vfx.prng ? vfx.prng : 0x9E3779B9u;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    vfx.prng = x;
    return x;
}

static int vfx_sign(int d)
{
    if (d > 0) return 1;
    if (d < 0) return -1;
    return 0;
}

static void vfx_gf_rgb(int gf_type, byte *r, byte *g, byte *b)
{
    switch (gf_type)
    {
    case GF_FIRE:
    case GF_PLASMA:
    case GF_HELL_FIRE:
    case GF_METEOR:
    case GF_ROCKET:
        *r = 255; *g = 126; *b = 44;
        return;
    case GF_COLD:
    case GF_ICE:
        *r = 112; *g = 224; *b = 255;
        return;
    case GF_ELEC:
    case GF_STORM:
        *r = 255; *g = 232; *b = 88;
        return;
    case GF_ACID:
    case GF_NUKE:
        *r = 152; *g = 242; *b = 64;
        return;
    case GF_POIS:
        *r = 76; *g = 204; *b = 96;
        return;
    case GF_LITE:
    case GF_HOLY_FIRE:
    case GF_CRUSADE:
        *r = 255; *g = 244; *b = 176;
        return;
    case GF_DARK:
    case GF_NETHER:
    case GF_UNHOLY_WORD:
    case GF_UNLIFE:
        *r = 168; *g = 118; *b = 220;
        return;
    case GF_CHAOS:
    case GF_MANA:
    case GF_NEXUS:
    case GF_DISENCHANT:
    case GF_DISINTEGRATE:
    case GF_TIME:
    case GF_PSI:
    case GF_PSY_SPEAR:
    case GF_MIND_BLAST:
    case GF_BRAIN_SMASH:
        *r = 216; *g = 128; *b = 255;
        return;
    case GF_WATER:
        *r = 88; *g = 174; *b = 255;
        return;
    case GF_SOUND:
    case GF_SHARDS:
    case GF_FORCE:
    case GF_GRAVITY:
    case GF_ROCK:
    case GF_ARROW:
    case GF_MISSILE:
        *r = 224; *g = 212; *b = 186;
        return;
    case GF_OLD_HEAL:
    case GF_STAR_HEAL:
        *r = 96; *g = 240; *b = 136;
        return;
    default:
        *r = 235; *g = 238; *b = 245;
        return;
    }
}

static void vfx_term_rgb(byte term_attr, byte *r, byte *g, byte *b)
{
    int idx = (int)(term_attr & 0x1F);
    *r = angband_color_table[idx][1];
    *g = angband_color_table[idx][2];
    *b = angband_color_table[idx][3];
    if (*r < 48 && *g < 48 && *b < 48)
    {
        *r = 236; *g = 238; *b = 242;
    }
}

/* ========================================================================
 * Crisp Built-in 5x7 Pixel Bitmap Font (Zero TTF / Zero Malloc Overhead)
 * ======================================================================== */

static void vfx_glyph_5x7(char ch, byte rows[7])
{
    static const byte g_0[7] = {0x0E,0x11,0x13,0x15,0x19,0x11,0x0E};
    static const byte g_1[7] = {0x04,0x0C,0x04,0x04,0x04,0x04,0x0E};
    static const byte g_2[7] = {0x0E,0x11,0x01,0x06,0x08,0x10,0x1F};
    static const byte g_3[7] = {0x1E,0x01,0x01,0x0E,0x01,0x01,0x1E};
    static const byte g_4[7] = {0x02,0x06,0x0A,0x12,0x1F,0x02,0x02};
    static const byte g_5[7] = {0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E};
    static const byte g_6[7] = {0x06,0x08,0x10,0x1E,0x11,0x11,0x0E};
    static const byte g_7[7] = {0x1F,0x01,0x02,0x04,0x08,0x08,0x08};
    static const byte g_8[7] = {0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E};
    static const byte g_9[7] = {0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C};
    static const byte g_A[7] = {0x0E,0x11,0x11,0x1F,0x11,0x11,0x11};
    static const byte g_B[7] = {0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E};
    static const byte g_C[7] = {0x0E,0x11,0x10,0x10,0x10,0x11,0x0E};
    static const byte g_D[7] = {0x1C,0x12,0x11,0x11,0x11,0x12,0x1C};
    static const byte g_E[7] = {0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F};
    static const byte g_F[7] = {0x1F,0x10,0x10,0x1E,0x10,0x10,0x10};
    static const byte g_G[7] = {0x0E,0x11,0x10,0x17,0x11,0x11,0x0F};
    static const byte g_H[7] = {0x11,0x11,0x11,0x1F,0x11,0x11,0x11};
    static const byte g_I[7] = {0x0E,0x04,0x04,0x04,0x04,0x04,0x0E};
    static const byte g_J[7] = {0x07,0x02,0x02,0x02,0x02,0x12,0x0C};
    static const byte g_K[7] = {0x11,0x12,0x14,0x18,0x14,0x12,0x11};
    static const byte g_L[7] = {0x10,0x10,0x10,0x10,0x10,0x10,0x1F};
    static const byte g_M[7] = {0x11,0x1B,0x15,0x15,0x11,0x11,0x11};
    static const byte g_N[7] = {0x11,0x19,0x15,0x13,0x11,0x11,0x11};
    static const byte g_O[7] = {0x0E,0x11,0x11,0x11,0x11,0x11,0x0E};
    static const byte g_P[7] = {0x1E,0x11,0x11,0x1E,0x10,0x10,0x10};
    static const byte g_Q[7] = {0x0E,0x11,0x11,0x11,0x15,0x12,0x0D};
    static const byte g_R[7] = {0x1E,0x11,0x11,0x1E,0x14,0x12,0x11};
    static const byte g_S[7] = {0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E};
    static const byte g_T[7] = {0x1F,0x04,0x04,0x04,0x04,0x04,0x04};
    static const byte g_U[7] = {0x11,0x11,0x11,0x11,0x11,0x11,0x0E};
    static const byte g_V[7] = {0x11,0x11,0x11,0x11,0x11,0x0A,0x04};
    static const byte g_W[7] = {0x11,0x11,0x11,0x15,0x15,0x1B,0x11};
    static const byte g_X[7] = {0x11,0x11,0x0A,0x04,0x0A,0x11,0x11};
    static const byte g_Y[7] = {0x11,0x11,0x0A,0x04,0x04,0x04,0x04};
    static const byte g_Z[7] = {0x1F,0x01,0x02,0x04,0x08,0x10,0x1F};
    static const byte g_minus[7] = {0x00,0x00,0x00,0x1F,0x00,0x00,0x00};
    static const byte g_plus[7]  = {0x00,0x04,0x04,0x1F,0x04,0x04,0x00};
    static const byte g_bang[7]  = {0x04,0x04,0x04,0x04,0x04,0x00,0x04};
    static const byte g_dot[7]   = {0x00,0x00,0x00,0x00,0x00,0x0C,0x0C};
    static const byte g_pct[7]   = {0x19,0x19,0x02,0x04,0x08,0x13,0x13};
    static const byte g_slash[7] = {0x01,0x02,0x02,0x04,0x08,0x08,0x10};
    static const byte g_sp[7]    = {0x00,0x00,0x00,0x00,0x00,0x00,0x00};
    const byte *src = g_sp;
    int u = toupper((unsigned char)ch);

    switch (u)
    {
    case '0': src = g_0; break; case '1': src = g_1; break;
    case '2': src = g_2; break; case '3': src = g_3; break;
    case '4': src = g_4; break; case '5': src = g_5; break;
    case '6': src = g_6; break; case '7': src = g_7; break;
    case '8': src = g_8; break; case '9': src = g_9; break;
    case 'A': src = g_A; break; case 'B': src = g_B; break;
    case 'C': src = g_C; break; case 'D': src = g_D; break;
    case 'E': src = g_E; break; case 'F': src = g_F; break;
    case 'G': src = g_G; break; case 'H': src = g_H; break;
    case 'I': src = g_I; break; case 'J': src = g_J; break;
    case 'K': src = g_K; break; case 'L': src = g_L; break;
    case 'M': src = g_M; break; case 'N': src = g_N; break;
    case 'O': src = g_O; break; case 'P': src = g_P; break;
    case 'Q': src = g_Q; break; case 'R': src = g_R; break;
    case 'S': src = g_S; break; case 'T': src = g_T; break;
    case 'U': src = g_U; break; case 'V': src = g_V; break;
    case 'W': src = g_W; break; case 'X': src = g_X; break;
    case 'Y': src = g_Y; break; case 'Z': src = g_Z; break;
    case '-': src = g_minus; break;
    case '+': src = g_plus; break;
    case '!': src = g_bang; break;
    case '.': src = g_dot; break;
    case '%': src = g_pct; break;
    case '/': src = g_slash; break;
    default:  src = g_sp; break;
    }
    memcpy(rows, src, 7);
}

static void vfx_draw_outlined_text(SDL_Renderer *ren, int cx_px, int cy_px,
                                   cptr text, byte r, byte g, byte b, byte alpha,
                                   int scale)
{
    int len;
    int total_w;
    int x0;
    int y0;
    int i;
    int gy;
    int gx;
    byte rows[7];
    SDL_Rect px;

    if (!text || !text[0] || alpha < 12) return;
    if (scale < 1) scale = 1;

    len = (int)strlen(text);
    total_w = len * 6 * scale - scale;
    x0 = cx_px - total_w / 2;
    y0 = cy_px - (7 * scale) / 2;

    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);

    /* Crisp 1px dark shadow/outline pass */
    SDL_SetRenderDrawColor(ren, 8, 10, 16, (byte)((int)alpha * 9 / 10));
    for (i = 0; i < len; i++)
    {
        vfx_glyph_5x7(text[i], rows);
        for (gy = 0; gy < 7; gy++)
        {
            for (gx = 0; gx < 5; gx++)
            {
                if (rows[gy] & (1u << (4 - gx)))
                {
                    px.x = x0 + (i * 6 + gx) * scale - 1;
                    px.y = y0 + gy * scale - 1;
                    px.w = scale + 2;
                    px.h = scale + 2;
                    SDL_RenderFillRect(ren, &px);
                }
            }
        }
    }

    /* Foreground crisp colored glyph pass */
    SDL_SetRenderDrawColor(ren, r, g, b, alpha);
    for (i = 0; i < len; i++)
    {
        vfx_glyph_5x7(text[i], rows);
        for (gy = 0; gy < 7; gy++)
        {
            for (gx = 0; gx < 5; gx++)
            {
                if (rows[gy] & (1u << (4 - gx)))
                {
                    px.x = x0 + (i * 6 + gx) * scale;
                    px.y = y0 + gy * scale;
                    px.w = scale;
                    px.h = scale;
                    SDL_RenderFillRect(ren, &px);
                }
            }
        }
    }
}

/* ========================================================================
 * Public Lifecycle API
 * ======================================================================== */

void sdl2_vfx_init(void)
{
    (void)WIPE(&vfx, vfx_state_t);
    vfx.initialized = TRUE;
    vfx.prng = 0xA341316Cu ^ vfx_now();
    vfx.now_ms = vfx_now();
}

void sdl2_vfx_reset(void)
{
    u32b seed = vfx.prng;
    (void)WIPE(&vfx, vfx_state_t);
    vfx.initialized = TRUE;
    vfx.prng = seed ? seed : 0xA341316Cu;
    vfx.now_ms = vfx_now();
    sdl2_tiles_reset_los_fade();
}

void sdl2_vfx_tick(u32b now_ms)
{
    int i;
    int ct = 0;

    if (!vfx.initialized) sdl2_vfx_init();
    vfx.now_ms = now_ms;

    if (vfx.shake_active)
    {
        if ((u32b)(now_ms - vfx.shake_start_ms) >= VFX_SHAKE_MS)
            vfx.shake_active = FALSE;
        else
            ct++;
    }

    for (i = 0; i < VFX_MAX_LUNGES; i++)
    {
        if (!vfx.lunges[i].active) continue;
        if ((u32b)(now_ms - vfx.lunges[i].start_ms) >= vfx.lunges[i].dur_ms)
            vfx.lunges[i].active = FALSE;
        else
            ct++;
    }

    for (i = 0; i < VFX_MAX_POPUPS; i++)
    {
        if (!vfx.popups[i].active) continue;
        if ((u32b)(now_ms - vfx.popups[i].start_ms) >= vfx.popups[i].dur_ms)
            vfx.popups[i].active = FALSE;
        else
            ct++;
    }

    for (i = 0; i < VFX_MAX_TRAILS; i++)
    {
        if (!vfx.trails[i].active) continue;
        if ((u32b)(now_ms - vfx.trails[i].start_ms) >= vfx.trails[i].dur_ms)
            vfx.trails[i].active = FALSE;
        else
            ct++;
    }

    for (i = 0; i < VFX_MAX_SPARKS; i++)
    {
        if (!vfx.sparks[i].active) continue;
        if ((u32b)(now_ms - vfx.sparks[i].start_ms) >= vfx.sparks[i].dur_ms)
            vfx.sparks[i].active = FALSE;
        else
            ct++;
    }

    for (i = 0; i < VFX_MAX_BOWLS; i++)
    {
        if (!vfx.bowls[i].active) continue;
        if ((u32b)(now_ms - vfx.bowls[i].start_ms) >= vfx.bowls[i].dur_ms)
            vfx.bowls[i].active = FALSE;
        else
            ct++;
    }

    for (i = 0; i < VFX_MAX_HPDRAIN; i++)
    {
        if (!vfx.hpdrains[i].active) continue;
        if ((u32b)(now_ms - vfx.hpdrains[i].start_ms) >= vfx.hpdrains[i].dur_ms)
            vfx.hpdrains[i].active = FALSE;
        else
            ct++;
    }

    vfx.active_count = ct;
}

static bool vfx_has_visible_windup(void)
{
    int i;
    if (!character_dungeon || !m_list) return FALSE;
    for (i = 1; i < m_max; i++)
    {
        monster_type *m_ptr = &m_list[i];
        if (!m_ptr->r_idx || !m_ptr->ml) continue;
        if ((m_ptr->mflag2 & MFLAG2_WINDUP) && m_ptr->windup_timer > 0)
            return TRUE;
    }
    return FALSE;
}

bool sdl2_vfx_is_active(void)
{
    u32b now = vfx_now();

    if (!vfx.initialized) return FALSE;
    if (vfx.active_count > 0) return TRUE;
    if (sdl2_vfx_opts.depth_25d && sdl2_tiles_has_active_fade(now)) return TRUE;
    if (!no_screen_flash && sdl2_vfx_opts.vfx_enabled && vfx_has_visible_windup()) return TRUE;
    if (!no_screen_flash && sdl2_vfx_opts.low_hp_vignette &&
        character_dungeon && p_ptr && p_ptr->mhp > 0 &&
        p_ptr->chp > 0 && p_ptr->chp * 100 < p_ptr->mhp * 30)
    {
        return TRUE;
    }
    return FALSE;
}

/* ========================================================================
 * Fire-and-Forget Cosmetic Event Emitters
 * ======================================================================== */

static void vfx_push_lunge(int cy, int cx, int mon_id, bool is_player,
                           bool is_recoil, int dx, int dy, int amp, u32b dur)
{
    vfx_lunge_t *slot;
    int i;

    /* Coalesce onto an existing active slot for the same actor to avoid jitter */
    for (i = 0; i < VFX_MAX_LUNGES; i++)
    {
        if (!vfx.lunges[i].active) continue;
        if (vfx.lunges[i].is_player == is_player &&
            ((is_player) || (mon_id > 0 && vfx.lunges[i].mon_id == mon_id)) &&
            vfx.lunges[i].is_recoil == is_recoil)
        {
            slot = &vfx.lunges[i];
            slot->cy = cy;
            slot->cx = cx;
            slot->dir_x = dx;
            slot->dir_y = dy;
            slot->amp_px = amp;
            slot->start_ms = vfx_now();
            slot->dur_ms = dur;
            vfx.active_count++;
            return;
        }
    }

    slot = &vfx.lunges[vfx.lunge_head];
    vfx.lunge_head = (vfx.lunge_head + 1) % VFX_MAX_LUNGES;
    slot->active = TRUE;
    slot->is_player = is_player;
    slot->is_recoil = is_recoil;
    slot->mon_id = mon_id;
    slot->cy = cy;
    slot->cx = cx;
    slot->dir_x = dx;
    slot->dir_y = dy;
    slot->amp_px = amp;
    slot->start_ms = vfx_now();
    slot->dur_ms = dur;
    vfx.active_count++;
}

void sdl2_vfx_popup(int y, int x, cptr text, byte term_attr)
{
    vfx_popup_t *slot;
    int same_tile = 0;
    int i;
    u32b now;

    if (!sdl2_vfx_opts.vfx_enabled || !text || !text[0]) return;
    if (!vfx.initialized) sdl2_vfx_init();
    now = vfx_now();

    for (i = 0; i < VFX_MAX_POPUPS; i++)
    {
        if (vfx.popups[i].active &&
            vfx.popups[i].cy == y && vfx.popups[i].cx == x &&
            (u32b)(now - vfx.popups[i].start_ms) < 220u)
        {
            same_tile++;
        }
    }

    slot = &vfx.popups[vfx.popup_head];
    vfx.popup_head = (vfx.popup_head + 1) % VFX_MAX_POPUPS;
    slot->active = TRUE;
    slot->cy = y;
    slot->cx = x;
    slot->x_jitter = (same_tile == 0) ? 0 : (((same_tile & 1) ? 1 : -1) * (4 + (same_tile * 2)));
    my_strcpy(slot->text, text, sizeof(slot->text));
    vfx_term_rgb(term_attr, &slot->r, &slot->g, &slot->b);
    slot->start_ms = now;
    slot->dur_ms = VFX_POPUP_MS;
    vfx.active_count++;
}

void sdl2_vfx_sparks(int y, int x, int gf_type, int count)
{
    int i;
    byte br, bg, bb;
    u32b now;

    if (!sdl2_vfx_opts.vfx_enabled || count <= 0) return;
    if (!vfx.initialized) sdl2_vfx_init();
    if (count > 16) count = 16;

    now = vfx_now();
    vfx_gf_rgb(gf_type, &br, &bg, &bb);

    for (i = 0; i < count; i++)
    {
        vfx_spark_t *s = &vfx.sparks[vfx.spark_head];
        u32b r1 = vfx_rand();
        u32b r2 = vfx_rand();
        int vx = (int)(r1 % 130u) - 65;   /* -65..+64 px/sec */
        int vy = (int)(r2 % 130u) - 80;   /* biased slightly upward */

        vfx.spark_head = (vfx.spark_head + 1) % VFX_MAX_SPARKS;
        s->active = TRUE;
        s->cy = y;
        s->cx = x;
        s->vx_fp = vx * 256;
        s->vy_fp = vy * 256;
        s->r = (byte)MIN(255, (int)br + (int)(r1 & 15u));
        s->g = (byte)MIN(255, (int)bg + (int)((r1 >> 4) & 15u));
        s->b = (byte)MIN(255, (int)bb + (int)((r1 >> 8) & 15u));
        s->start_ms = now;
        s->dur_ms = VFX_SPARK_MS - (r2 % 70u);
    }
    vfx.active_count++;
}

void sdl2_vfx_melee(int src_y, int src_x, int dst_y, int dst_x,
                    int dam, bool is_crit, bool is_player_attacker, int mon_id)
{
    int dx = vfx_sign(dst_x - src_x);
    int dy = vfx_sign(dst_y - src_y);
    char buf[24];

    if (!sdl2_vfx_opts.vfx_enabled) return;
    if (!vfx.initialized) sdl2_vfx_init();

    /* Attacker lunge (85ms, 5px) */
    vfx_push_lunge(src_y, src_x, is_player_attacker ? 0 : mon_id,
                   is_player_attacker, FALSE, dx, dy,
                   is_crit ? 6 : 5, VFX_LUNGE_MS);

    if (dam > 0)
    {
        /* Defender recoil + hit flash (65ms, 2px) */
        vfx_push_lunge(dst_y, dst_x, is_player_attacker ? mon_id : 0,
                       !is_player_attacker, TRUE, dx, dy, 2, VFX_RECOIL_MS);

        if (is_crit)
            strnfmt(buf, sizeof(buf), "CRIT -%d!", dam);
        else
            strnfmt(buf, sizeof(buf), "-%d", dam);

        sdl2_vfx_popup(dst_y, dst_x, buf,
                       is_player_attacker ? (is_crit ? TERM_YELLOW : TERM_WHITE)
                                          : (is_crit ? TERM_L_RED : TERM_RED));

        sdl2_vfx_sparks(dst_y, dst_x,
                        is_crit ? GF_LITE : GF_SHARDS,
                        is_crit ? 10 : 5);

        /* Subtle 2px 1-frame camera nudge on crits or heavy hits only */
        if (!no_screen_flash && (is_crit || dam >= 45))
        {
            vfx.shake_active = TRUE;
            vfx.shake_dx = dx ? (dx * 2) : 2;
            vfx.shake_dy = dy ? (dy * 2) : 1;
            vfx.shake_start_ms = vfx_now();
            vfx.active_count++;
        }
    }
}

void sdl2_vfx_projectile(int y0, int x0, int y1, int x1, int gf_type)
{
    vfx_trail_t *t;

    if (!sdl2_vfx_opts.vfx_enabled) return;
    if (!vfx.initialized) sdl2_vfx_init();

    t = &vfx.trails[vfx.trail_head];
    vfx.trail_head = (vfx.trail_head + 1) % VFX_MAX_TRAILS;
    t->active = TRUE;
    t->is_beam = FALSE;
    t->y0 = y0;
    t->x0 = x0;
    t->y1 = y1;
    t->x1 = x1;
    vfx_gf_rgb(gf_type, &t->r, &t->g, &t->b);
    t->start_ms = vfx_now();
    t->dur_ms = VFX_PROJ_MS;
    vfx.active_count++;

    sdl2_vfx_sparks(y1, x1, gf_type, 6);
}

void sdl2_vfx_beam(int y0, int x0, int y1, int x1, int gf_type)
{
    vfx_trail_t *t;

    if (!sdl2_vfx_opts.vfx_enabled) return;
    if (!vfx.initialized) sdl2_vfx_init();

    t = &vfx.trails[vfx.trail_head];
    vfx.trail_head = (vfx.trail_head + 1) % VFX_MAX_TRAILS;
    t->active = TRUE;
    t->is_beam = TRUE;
    t->y0 = y0;
    t->x0 = x0;
    t->y1 = y1;
    t->x1 = x1;
    vfx_gf_rgb(gf_type, &t->r, &t->g, &t->b);
    t->start_ms = vfx_now();
    t->dur_ms = VFX_BEAM_MS;
    vfx.active_count++;

    sdl2_vfx_sparks(y1, x1, gf_type, 10);
}

void sdl2_vfx_bowling(int y0, int x0, int y1, int x1, int dam)
{
    vfx_bowl_t *b;
    char buf[24];

    if (!sdl2_vfx_opts.vfx_enabled) return;
    if (!vfx.initialized) sdl2_vfx_init();

    b = &vfx.bowls[vfx.bowl_head];
    vfx.bowl_head = (vfx.bowl_head + 1) % VFX_MAX_BOWLS;
    b->active = TRUE;
    b->y0 = y0;
    b->x0 = x0;
    b->y1 = y1;
    b->x1 = x1;
    b->start_ms = vfx_now();
    b->dur_ms = VFX_BOWL_MS;
    vfx.active_count++;

    sdl2_vfx_sparks(y1, x1, GF_ROCK, 10);
    if (dam > 0)
    {
        strnfmt(buf, sizeof(buf), "BOWL -%d!", dam);
        sdl2_vfx_popup(y1, x1, buf, TERM_ORANGE);
    }
    if (!no_screen_flash)
    {
        vfx.shake_active = TRUE;
        vfx.shake_dx = vfx_sign(x1 - x0) * 2;
        vfx.shake_dy = vfx_sign(y1 - y0) * 2;
        vfx.shake_start_ms = vfx_now();
    }
}

void sdl2_vfx_hp_drain(int mon_id, int old_hp_pct, int new_hp_pct)
{
    vfx_hpdrain_t *slot = NULL;
    int i;

    if (!sdl2_vfx_opts.vfx_enabled || mon_id <= 0 || old_hp_pct <= new_hp_pct) return;
    if (!vfx.initialized) sdl2_vfx_init();

    for (i = 0; i < VFX_MAX_HPDRAIN; i++)
    {
        if (vfx.hpdrains[i].active && vfx.hpdrains[i].mon_id == mon_id)
        {
            slot = &vfx.hpdrains[i];
            if (old_hp_pct > slot->old_pct) slot->old_pct = old_hp_pct;
            slot->new_pct = new_hp_pct;
            slot->start_ms = vfx_now();
            slot->dur_ms = VFX_HPDRAIN_MS;
            vfx.active_count++;
            return;
        }
    }

    slot = &vfx.hpdrains[vfx.hpdrain_head];
    vfx.hpdrain_head = (vfx.hpdrain_head + 1) % VFX_MAX_HPDRAIN;
    slot->active = TRUE;
    slot->mon_id = mon_id;
    slot->old_pct = old_hp_pct;
    slot->new_pct = new_hp_pct;
    slot->start_ms = vfx_now();
    slot->dur_ms = VFX_HPDRAIN_MS;
    vfx.active_count++;
}

/* ========================================================================
 * Per-Frame Queries Used by sdl2-tiles.c & main-sdl2.c
 * ======================================================================== */

void sdl2_vfx_actor_offset(int cy, int cx, int mon_id, bool is_player,
                           int *dx_px, int *dy_px, bool *hit_flash)
{
    int ox = 0;
    int oy = 0;
    bool flash = FALSE;
    int i;
    u32b now;

    if (dx_px) *dx_px = 0;
    if (dy_px) *dy_px = 0;
    if (hit_flash) *hit_flash = FALSE;

    if (!vfx.initialized || !sdl2_vfx_opts.vfx_enabled) return;
    now = vfx.now_ms ? vfx.now_ms : vfx_now();

    for (i = 0; i < VFX_MAX_LUNGES; i++)
    {
        const vfx_lunge_t *l = &vfx.lunges[i];
        u32b el;
        int mag;

        if (!l->active) continue;
        if (is_player)
        {
            if (!l->is_player) continue;
        }
        else
        {
            if (l->is_player) continue;
            if (mon_id > 0 && l->mon_id > 0)
            {
                if (l->mon_id != mon_id) continue;
            }
            else if (l->cy != cy || l->cx != cx)
            {
                continue;
            }
        }

        el = (u32b)(now - l->start_ms);
        if (el >= l->dur_ms) continue;

        /* Fast strike peak in first 30%, smooth return over remaining 70% */
        if (el * 10u < l->dur_ms * 3u)
        {
            u32b peak_t = (l->dur_ms * 3u) / 10u;
            mag = (peak_t > 0) ? (int)((l->amp_px * (int)el) / (int)peak_t) : l->amp_px;
        }
        else
        {
            u32b rem = l->dur_ms - el;
            u32b tail = l->dur_ms - (l->dur_ms * 3u) / 10u;
            mag = (tail > 0) ? (int)((l->amp_px * (int)rem) / (int)tail) : 0;
        }

        ox += l->dir_x * mag;
        oy += l->dir_y * mag;
        if (l->is_recoil && el < 55u && !no_screen_flash)
            flash = TRUE;
    }

    if (dx_px) *dx_px = ox;
    if (dy_px) *dy_px = oy;
    if (hit_flash) *hit_flash = flash;
}

void sdl2_vfx_camera_nudge(int *dx_px, int *dy_px)
{
    if (dx_px) *dx_px = 0;
    if (dy_px) *dy_px = 0;
    if (!vfx.initialized || !sdl2_vfx_opts.vfx_enabled || !vfx.shake_active || no_screen_flash)
        return;

    if ((u32b)(vfx.now_ms - vfx.shake_start_ms) < VFX_SHAKE_MS)
    {
        if (dx_px) *dx_px = vfx.shake_dx;
        if (dy_px) *dy_px = vfx.shake_dy;
    }
}

int sdl2_vfx_hp_ghost_pct(int mon_id, int cur_hp_pct)
{
    int i;
    u32b now;

    if (!vfx.initialized || !sdl2_vfx_opts.vfx_enabled || mon_id <= 0)
        return cur_hp_pct;

    now = vfx.now_ms ? vfx.now_ms : vfx_now();
    for (i = 0; i < VFX_MAX_HPDRAIN; i++)
    {
        const vfx_hpdrain_t *h = &vfx.hpdrains[i];
        u32b el;
        int ghost;

        if (!h->active || h->mon_id != mon_id) continue;
        el = (u32b)(now - h->start_ms);
        if (el >= h->dur_ms) continue;

        ghost = h->old_pct - (int)(((h->old_pct - h->new_pct) * (int)el) / (int)h->dur_ms);
        return (ghost > cur_hp_pct) ? ghost : cur_hp_pct;
    }
    return cur_hp_pct;
}

/* ========================================================================
 * Layer 5+ Overlay Renderer (Trails, Beams, Bowling, Wind-Up, Sparks,
 * Floating Damage Popups, and Low-HP Danger Vignette)
 * ======================================================================== */

static void vfx_draw_windup_vectors(SDL_Renderer *ren,
                                    int map_px_x, int map_px_y,
                                    int cam_x, int cam_y,
                                    int tile_w, int tile_h,
                                    u32b now_ms)
{
    int i;
    if (!character_dungeon || !m_list) return;

    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);

    for (i = 1; i < m_max; i++)
    {
        monster_type *m_ptr = &m_list[i];
        int sx, sy, ex, ey;
        int steps, k;
        int phase;
        byte alpha;

        if (!m_ptr->r_idx || !m_ptr->ml) continue;
        if (!(m_ptr->mflag2 & MFLAG2_WINDUP) || m_ptr->windup_timer == 0) continue;

        sx = map_px_x + ((int)m_ptr->fx - cam_x) * tile_w + tile_w / 2;
        sy = map_px_y + ((int)m_ptr->fy - cam_y) * tile_h + tile_h / 2;
        ex = map_px_x + ((int)m_ptr->windup_x - cam_x) * tile_w + tile_w / 2;
        ey = map_px_y + ((int)m_ptr->windup_y - cam_y) * tile_h + tile_h / 2;

        phase = no_screen_flash ? 4 : (int)((now_ms / 55u) & 7u);
        alpha = (byte)(155 + (phase < 4 ? phase : (7 - phase)) * 22);

        /* Soft wide crimson vector glow */
        SDL_SetRenderDrawColor(ren, 240, 48, 48, (byte)(alpha / 2));
        SDL_RenderDrawLine(ren, sx - 1, sy, ex - 1, ey);
        SDL_RenderDrawLine(ren, sx + 1, sy, ex + 1, ey);
        SDL_RenderDrawLine(ren, sx, sy - 1, ex, ey - 1);
        SDL_RenderDrawLine(ren, sx, sy + 1, ex, ey + 1);

        /* Crisp amber-crimson core line */
        SDL_SetRenderDrawColor(ren, 255, 192, 68, alpha);
        SDL_RenderDrawLine(ren, sx, sy, ex, ey);

        /* Animated directional lock-on pulses moving toward target */
        steps = MAX(1, MAX(ABS(ex - sx), ABS(ey - sy)) / MAX(8, tile_w / 2));
        for (k = 0; k < steps; k++)
        {
            int num = (k * 8 + phase);
            int den = steps * 8;
            int px = sx + ((ex - sx) * num) / den;
            int py_pos = sy + ((ey - sy) * num) / den;
            SDL_Rect dot;
            dot.x = px - 2;
            dot.y = py_pos - 2;
            dot.w = 4;
            dot.h = 4;
            SDL_SetRenderDrawColor(ren, 255, 232, 120, alpha);
            SDL_RenderFillRect(ren, &dot);
        }
    }
}

static void vfx_draw_low_hp_vignette(SDL_Renderer *ren,
                                     int map_px_x, int map_px_y,
                                     int map_px_w, int map_px_h,
                                     u32b now_ms)
{
    int hp_pct;
    int band;
    int bands = 4;
    int base_alpha;
    int pulse = 0;

    if (!sdl2_vfx_opts.low_hp_vignette || no_screen_flash) return;
    if (!character_dungeon || !p_ptr || p_ptr->mhp <= 0 || p_ptr->chp <= 0) return;

    hp_pct = (p_ptr->chp * 100) / p_ptr->mhp;
    if (hp_pct >= 30) return;

    /* Calm breathing crimson edge pulse, stronger closer to 0% HP */
    {
        u32b ph = (now_ms / 85u) & 15u;
        int tri = (ph < 8u) ? (int)ph : (int)(15u - ph);
        pulse = tri * 4; /* 0..28 */
    }
    base_alpha = 26 + ((30 - hp_pct) * 2) + pulse;
    if (base_alpha > 96) base_alpha = 96;

    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
    for (band = 0; band < bands; band++)
    {
        int thick = 6 + band * 5;
        byte a = (byte)((base_alpha * (bands - band)) / (bands * 2));
        SDL_Rect r_top, r_bot, r_lft, r_rgt;

        if (a < 4) continue;
        SDL_SetRenderDrawColor(ren, 210, 24, 34, a);

        r_top.x = map_px_x;
        r_top.y = map_px_y + band * 5;
        r_top.w = map_px_w;
        r_top.h = MIN(thick, map_px_h / 4);
        SDL_RenderFillRect(ren, &r_top);

        r_bot.x = map_px_x;
        r_bot.y = map_px_y + map_px_h - (band * 5) - r_top.h;
        r_bot.w = map_px_w;
        r_bot.h = r_top.h;
        SDL_RenderFillRect(ren, &r_bot);

        r_lft.x = map_px_x + band * 5;
        r_lft.y = map_px_y;
        r_lft.w = MIN(thick, map_px_w / 4);
        r_lft.h = map_px_h;
        SDL_RenderFillRect(ren, &r_lft);

        r_rgt.x = map_px_x + map_px_w - (band * 5) - r_lft.w;
        r_rgt.y = map_px_y;
        r_rgt.w = r_lft.w;
        r_rgt.h = map_px_h;
        SDL_RenderFillRect(ren, &r_rgt);
    }
}

void sdl2_vfx_render_overlay(void *sdl_renderer,
                             int map_px_x, int map_px_y,
                             int map_px_w, int map_px_h,
                             int cam_x, int cam_y,
                             int tile_w, int tile_h,
                             u32b now_ms)
{
    SDL_Renderer *ren = (SDL_Renderer *)sdl_renderer;
    SDL_Rect clip;
    int i;

    if (!ren || tile_w <= 0 || tile_h <= 0 || map_px_w <= 0 || map_px_h <= 0) return;
    if (!vfx.initialized) sdl2_vfx_init();
    vfx.now_ms = now_ms;

    clip.x = map_px_x;
    clip.y = map_px_y;
    clip.w = map_px_w;
    clip.h = map_px_h;
    SDL_RenderSetClipRect(ren, &clip);
    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);

    /* 1. Pulsing Wind-Up Beam lock-on vectors */
    if (sdl2_vfx_opts.vfx_enabled)
        vfx_draw_windup_vectors(ren, map_px_x, map_px_y, cam_x, cam_y, tile_w, tile_h, now_ms);

    /* 2. Knockback-Bowling slide trails & impact dust rings */
    for (i = 0; i < VFX_MAX_BOWLS; i++)
    {
        const vfx_bowl_t *b = &vfx.bowls[i];
        u32b el;
        int sx, sy, ex, ey;
        int rad;
        byte alpha;
        SDL_Rect ring;

        if (!b->active) continue;
        el = (u32b)(now_ms - b->start_ms);
        if (el >= b->dur_ms) continue;

        sx = map_px_x + (b->x0 - cam_x) * tile_w + tile_w / 2;
        sy = map_px_y + (b->y0 - cam_y) * tile_h + tile_h / 2;
        ex = map_px_x + (b->x1 - cam_x) * tile_w + tile_w / 2;
        ey = map_px_y + (b->y1 - cam_y) * tile_h + tile_h / 2;
        alpha = (byte)(220 - (200 * (int)el) / (int)b->dur_ms);

        /* Motion streak line */
        SDL_SetRenderDrawColor(ren, 236, 206, 148, (byte)(alpha * 3 / 4));
        SDL_RenderDrawLine(ren, sx, sy, ex, ey);
        SDL_RenderDrawLine(ren, sx, sy + 1, ex, ey + 1);

        /* Expanding collision dust ring at impact tile */
        rad = 4 + ((tile_w / 2) * (int)el) / (int)b->dur_ms;
        ring.x = ex - rad;
        ring.y = ey - rad;
        ring.w = rad * 2;
        ring.h = rad * 2;
        SDL_SetRenderDrawColor(ren, 245, 224, 172, alpha);
        SDL_RenderDrawRect(ren, &ring);
    }

    /* 3. Elemental Projectile Trails & Discharge Beams */
    for (i = 0; i < VFX_MAX_TRAILS; i++)
    {
        const vfx_trail_t *t = &vfx.trails[i];
        u32b el;
        int sx, sy, ex, ey;
        byte alpha;

        if (!t->active) continue;
        el = (u32b)(now_ms - t->start_ms);
        if (el >= t->dur_ms) continue;

        sx = map_px_x + (t->x0 - cam_x) * tile_w + tile_w / 2;
        sy = map_px_y + (t->y0 - cam_y) * tile_h + tile_h / 2;
        ex = map_px_x + (t->x1 - cam_x) * tile_w + tile_w / 2;
        ey = map_px_y + (t->y1 - cam_y) * tile_h + tile_h / 2;
        alpha = (byte)(240 - (220 * (int)el) / (int)t->dur_ms);

        if (t->is_beam)
        {
            /* Wide outer beam glow + hot white core */
            SDL_SetRenderDrawColor(ren, t->r, t->g, t->b, (byte)(alpha * 2 / 3));
            SDL_RenderDrawLine(ren, sx - 2, sy, ex - 2, ey);
            SDL_RenderDrawLine(ren, sx + 2, sy, ex + 2, ey);
            SDL_RenderDrawLine(ren, sx, sy - 2, ex, ey - 2);
            SDL_RenderDrawLine(ren, sx, sy + 2, ex, ey + 2);

            SDL_SetRenderDrawColor(ren, t->r, t->g, t->b, alpha);
            SDL_RenderDrawLine(ren, sx - 1, sy, ex - 1, ey);
            SDL_RenderDrawLine(ren, sx + 1, sy, ex + 1, ey);
            SDL_RenderDrawLine(ren, sx, sy - 1, ex, ey - 1);
            SDL_RenderDrawLine(ren, sx, sy + 1, ex, ey + 1);

            SDL_SetRenderDrawColor(ren, 255, 255, 255, alpha);
            SDL_RenderDrawLine(ren, sx, sy, ex, ey);
        }
        else
        {
            /* Interpolated glowing bolt head + fading tail */
            int hx = sx + ((ex - sx) * (int)el) / (int)t->dur_ms;
            int hy = sy + ((ey - sy) * (int)el) / (int)t->dur_ms;
            int tail_el = ((int)el > 35) ? ((int)el - 35) : 0;
            int tx = sx + ((ex - sx) * tail_el) / (int)t->dur_ms;
            int ty = sy + ((ey - sy) * tail_el) / (int)t->dur_ms;
            SDL_Rect head;

            SDL_SetRenderDrawColor(ren, t->r, t->g, t->b, (byte)(alpha * 3 / 4));
            SDL_RenderDrawLine(ren, tx, ty, hx, hy);
            SDL_RenderDrawLine(ren, tx, ty + 1, hx, hy + 1);

            head.x = hx - 2;
            head.y = hy - 2;
            head.w = 5;
            head.h = 5;
            SDL_SetRenderDrawColor(ren, t->r, t->g, t->b, alpha);
            SDL_RenderFillRect(ren, &head);

            head.x = hx - 1;
            head.y = hy - 1;
            head.w = 3;
            head.h = 3;
            SDL_SetRenderDrawColor(ren, 255, 255, 255, alpha);
            SDL_RenderFillRect(ren, &head);
        }
    }

    /* 4. Clean 2x2 Elemental Hit & Death Sparks */
    for (i = 0; i < VFX_MAX_SPARKS; i++)
    {
        const vfx_spark_t *s = &vfx.sparks[i];
        u32b el;
        int bx, by;
        int dx, dy;
        byte alpha;
        SDL_Rect dot;

        if (!s->active) continue;
        el = (u32b)(now_ms - s->start_ms);
        if (el >= s->dur_ms) continue;

        bx = map_px_x + (s->cx - cam_x) * tile_w + tile_w / 2;
        by = map_px_y + (s->cy - cam_y) * tile_h + tile_h / 2;
        dx = (s->vx_fp * (int)el) / (1000 * 256);
        dy = (s->vy_fp * (int)el) / (1000 * 256) + ((int)el * (int)el) / 4800;
        alpha = (byte)(245 - (225 * (int)el) / (int)s->dur_ms);

        dot.x = bx + dx - 1;
        dot.y = by + dy - 1;
        dot.w = (tile_w >= 28) ? 3 : 2;
        dot.h = dot.w;
        SDL_SetRenderDrawColor(ren, s->r, s->g, s->b, alpha);
        SDL_RenderFillRect(ren, &dot);
    }

    /* 5. Floating Outlined Damage & Status Popups */
    for (i = 0; i < VFX_MAX_POPUPS; i++)
    {
        const vfx_popup_t *p = &vfx.popups[i];
        u32b el;
        int px_x, px_y;
        int rise;
        byte alpha = 255;
        int scale = (tile_h >= 34) ? 2 : 1;

        if (!p->active) continue;
        el = (u32b)(now_ms - p->start_ms);
        if (el >= p->dur_ms) continue;

        /* Ease-out upward float (14px) + fade during final 35% */
        rise = (14 * (int)el) / (int)p->dur_ms;
        if (el * 100u > p->dur_ms * 65u)
        {
            u32b rem = p->dur_ms - el;
            u32b fade_len = (p->dur_ms * 35u) / 100u;
            alpha = (fade_len > 0) ? (byte)((255u * rem) / fade_len) : 0;
        }

        px_x = map_px_x + (p->cx - cam_x) * tile_w + tile_w / 2 + p->x_jitter;
        px_y = map_px_y + (p->cy - cam_y) * tile_h + tile_h / 4 - rise;
        vfx_draw_outlined_text(ren, px_x, px_y, p->text, p->r, p->g, p->b, alpha, scale);
    }

    /* 6. Soft Low-HP Danger Vignette */
    vfx_draw_low_hp_vignette(ren, map_px_x, map_px_y, map_px_w, map_px_h, now_ms);

    SDL_RenderSetClipRect(ren, NULL);
}

#endif /* USE_SDL2 */
