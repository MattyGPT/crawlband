/* File: main-sdl2.c */

/*
 * CrawlBand SDL2 Desktop Client -- Milestones 1-3
 *   - HiDPI 5-Pane Docked Workstation + 5-Layer CC0 32x32 Tile Renderer
 *   - Seamless Keyboard + Mouse Hybrid (GPU Hover Tooltip, Click Move/Travel,
 *     Right-Click Inspect, Instant F10 Tiles/ASCII Toggle)
 *
 * Copyright (c) 2026 CrawlBand contributors.
 *
 * This file may be redistributed under the terms of the GNU General Public
 * License, version 2 or (at your option) any later version.
 *
 * Architecture:
 *   - Single resizable, HiDPI-aware SDL2 window sized cleanly to 85% of the
 *     usable desktop bounds on first launch (persisted in sdl2-layout.ini).
 *   - GPU-accelerated SDL_Renderer with a pre-baked SDL2_ttf blended glyph
 *     atlas tinted per 32-color angband_color_table entry via
 *     SDL_SetTextureColorMod, drawn into per-pane persistent target textures.
 *   - Seamless dual-mode framing:
 *       * Pre-dungeon (title splash, load menu, character birth): centers
 *         Term 0 in a sleek framed stage across the full window (no squished
 *         upper-left corner and no empty subwindow void).
 *       * In-dungeon (character_dungeon): fills 100% of the window with a
 *         5-pane docked workstation:
 *           Term 0 -- Main Viewport (left-top, ~70% W x ~78% H)
 *           Term 1 -- Monster List  (right-top)
 *           Term 2 -- Object List   (right-mid)
 *           Term 3 -- Equipment     (right-bottom)
 *           Term 4 -- Message Log   (bottom-left)
 *   - Auto-configures default window_flag[1..4] if all four are unset so all
 *     panes populate live out of the box while preserving custom '=' setups.
 *   - Live Ctrl+/Ctrl-/Ctrl+0 font zoom, F11 borderless fullscreen, draggable
 *     pane splitters with resize cursors, dynamic window resize reflow, and
 *     periodic signals_handle_pending() polling during SDL_WaitEventTimeout.
 *
 * Environment overrides:
 *   CRAWLBAND_FONT=/path/to/mono.ttf   CRAWLBAND_FONT_SIZE=20 (logical pt)
 */

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#endif

#include "angband.h"
#include "cb_options.h"

#ifdef USE_SDL2

#ifndef SDL_MAIN_HANDLED
#define SDL_MAIN_HANDLED
#endif
#include <SDL.h>
#include <SDL_ttf.h>
#include "message.h"
#include "ui-tile-query.h"
#include "sdl2-tiles.h"
#include "sdl2-vfx.h"
#include "sdl2-audio.h"
#include "sprint.h"

#define SDL2_NUM_PANES       5
#define SDL2_KEYQ_SIZE       1024
#define SDL2_MIN_PT          10
#define SDL2_MAX_PT          40
#define SDL2_MIN_WIN_W       960
#define SDL2_MIN_WIN_H       640

/* Glyph atlas: Latin-1 code points 32..255 laid out 16 per row (14 rows) */
#define SDL2_GLYPH_FIRST     32
#define SDL2_GLYPH_COUNT     224
#define SDL2_ATLAS_COLS      16

/* Splitter IDs */
#define SPLIT_NONE           0
#define SPLIT_MAIN_V         1  /* Vertical divider: left col vs right dock */
#define SPLIT_MAIN_H         2  /* Horizontal divider: Term 0 vs Term 4 (Messages) */
#define SPLIT_RIGHT_1        3  /* Horizontal divider: Term 1 vs Term 2 */
#define SPLIT_RIGHT_2        4  /* Horizontal divider: Term 2 vs Term 3 */

typedef struct sdl2_pane sdl2_pane;
typedef struct sdl2_state sdl2_state;

struct sdl2_pane
{
    term t;
    int idx;
    bool active;

    SDL_Texture *screen;     /* persistent target: cols*cw x rows*ch */
    SDL_Texture *title_tex;  /* cached chrome title texture */
    int title_w, title_h;
    char cached_title[64];
    SDL_Rect frame_rect;     /* full pane area in drawable pixels (header + body) */
    SDL_Rect header_rect;    /* pane title strip in drawable pixels */
    SDL_Rect body_rect;      /* cell content area in drawable pixels */

    int cols;
    int rows;
};

struct sdl2_state
{
    SDL_Window *window;
    SDL_Renderer *renderer;
    SDL_Texture *glyphs;
    SDL_Texture *hint_tex;
    int hint_w, hint_h;
    int cached_hint_pt;
    TTF_Font *font;
    TTF_Font *chrome_font;

    SDL_Cursor *cur_arrow;
    SDL_Cursor *cur_we;
    SDL_Cursor *cur_ns;

    sdl2_pane panes[SDL2_NUM_PANES];
    int active_pane_count;

    char font_path[1024];
    int default_pt;          /* DPI-aware auto default point size */
    int logical_pt;          /* current logical point size */
    int cw, ch;              /* cell size in physical (drawable) pixels */
    int header_h;            /* header strip height in physical pixels */
    int divider_px;          /* splitter thickness in physical pixels */
    float scale;             /* drawable pixels per logical window coord */

    /* Saved / live logical window geometry */
    int win_w;
    int win_h;
    bool maximized;
    bool fullscreen;

    /* Docked workstation split ratios (0.0..1.0) */
    float split_x;           /* left column width fraction (default 0.70) */
    float split_y;           /* main viewport height fraction (default 0.78) */
    float r_split1;          /* Term 1 bottom fraction of right dock (0.36) */
    float r_split2;          /* Term 2 bottom fraction of right dock (0.68) */

    /* Splitter drag / hover state (in drawable pixel space) */
    int hover_split;
    int drag_split;
    SDL_Rect split_rects[5]; /* drawable rects for SPLIT_MAIN_V..SPLIT_RIGHT_2 */

    /* Mode & re-entrancy guards */
    bool docked_mode;        /* TRUE when showing 5-pane dungeon workstation */
    bool subwindows_inited;  /* TRUE after checking default window_flag[1..4] */
    bool in_reflow;
    bool layout_dirty;

    /* M3: 5-Layer Tile Mode & Viewport Mapping */
    bool tile_mode;          /* TRUE = 32x32 CC0 tiles, FALSE = Crisp ASCII */
    bool tile_mode_pref_set; /* TRUE if explicitly loaded from sdl2-layout.ini */
    int  cached_hint_tile;   /* -1 uncached, 0 ASCII, 1 Tiles */
    SDL_Rect map_px_rect;    /* drawable pixel bounds of rendered tile grid */
    int  tile_sz;            /* square tile pixel size in tile mode */
    int  tile_cam_x0;        /* leftmost cave X in tile mode */
    int  tile_cam_y0;        /* topmost cave Y in tile mode */
    int  tile_vis_cols;      /* visible tile columns */
    int  tile_vis_rows;      /* visible tile rows */

    /* M3: Mouse Hybrid (150ms Hover Tooltip & Right-Click Inspect) */
    bool hover_in_map;
    int  hover_mx;
    int  hover_my;
    int  hover_cx;
    int  hover_cy;
    Uint32 hover_since_ms;
    bool hover_dismissed;
    bool hover_visible;
    hover_tooltip_t hover_tip;
    bool in_inspect;

    /* v1.3/v1.4: Smooth 60 FPS VFX loop, Compact Mode, Action Hint Bar, Minimap, Gamepad */
    Uint32 last_present_ms;
    bool compact_forced;
    bool compact_active;
    int  last_css_w;

    int  action_bar_h;
    SDL_Rect action_bar_rect;
    SDL_Texture *action_bar_tex;
    int  action_bar_w;
    int  action_bar_h_tex;
    char cached_action_hint[256];

    SDL_Rect minimap_rect;
    SDL_Texture *minimap_title_tex;
    int  minimap_title_w;
    int  minimap_title_h;

    SDL_GameController *pad;
    SDL_JoystickID pad_id;
    int  pad_move_dir;
    Uint32 pad_next_repeat_ms;
    bool pad_lb_held;
    bool pad_rb_held;
    int  pad_lx;
    int  pad_ly;
    int  pad_rx;
    int  pad_ry;
    bool pad_rstick_triggered;
};

static sdl2_state sdl2;


/*** Forward declarations ***/

static void sdl2_reflow_layout(bool trigger_game_redraw);
static void sdl2_present_all(void);
static void sdl2_save_layout(void);


/*** Small Helpers ***/

static int sdl2_clamp_int(int v, int lo, int hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static float sdl2_clamp_float(float v, float lo, float hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/* Always query the window backbuffer size, never a bound off-screen Term texture. */
static bool sdl2_get_output_size(int *ow, int *oh)
{
    SDL_Texture *prev;
    int rc;

    if (!sdl2.renderer) return FALSE;
    prev = SDL_GetRenderTarget(sdl2.renderer);
    if (prev) SDL_SetRenderTarget(sdl2.renderer, NULL);
    rc = SDL_GetRendererOutputSize(sdl2.renderer, ow, oh);
    if (prev) SDL_SetRenderTarget(sdl2.renderer, prev);
    return (rc == 0 && *ow > 0 && *oh > 0) ? TRUE : FALSE;
}

static int sdl2_env_int(cptr name, int def, int lo, int hi)
{
    cptr s = getenv(name);
    if (!s || !s[0]) return def;
    return sdl2_clamp_int(atoi(s), lo, hi);
}

static bool sdl2_file_readable(cptr path)
{
    FILE *fp;
    if (!path || !path[0]) return FALSE;
    fp = fopen(path, "rb");
    if (!fp) return FALSE;
    fclose(fp);
    return TRUE;
}

static bool sdl2_find_font(char *buf, size_t max)
{
    static cptr candidates[] =
    {
        "/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf",
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
        "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf",
        "/usr/share/fonts/Adwaita/AdwaitaMono-Regular.ttf",
        "/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansMono-Regular.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/Monaco.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        NULL
    };
    cptr env = getenv("CRAWLBAND_FONT");
    char dir[1024];
    char path[1024];
    int i;

    if (sdl2_file_readable(env))
    {
        my_strcpy(buf, env, max);
        return TRUE;
    }

    if (ANGBAND_DIR_XTRA)
    {
        static cptr bundled_fonts[] =
        {
            "crawlband-mono.ttf",
            "LiberationMono-Regular.ttf",
            NULL
        };
        path_build(dir, sizeof(dir), ANGBAND_DIR_XTRA, "font");
        for (i = 0; bundled_fonts[i]; i++)
        {
            path_build(path, sizeof(path), dir, bundled_fonts[i]);
            if (sdl2_file_readable(path))
            {
                my_strcpy(buf, path, max);
                return TRUE;
            }
        }
    }

    /* Portable executable-relative bundled OFL font fallback (Windows/macOS/Linux bundles) */
    {
        char *base = SDL_GetBasePath();
        if (base)
        {
            static cptr rel_paths[] =
            {
                "lib/xtra/font/LiberationMono-Regular.ttf",
                "../lib/xtra/font/LiberationMono-Regular.ttf",
                "../Resources/lib/xtra/font/LiberationMono-Regular.ttf",
                NULL
            };
            for (i = 0; rel_paths[i]; i++)
            {
                strnfmt(path, sizeof(path), "%s%s", base, rel_paths[i]);
                if (sdl2_file_readable(path))
                {
                    my_strcpy(buf, path, max);
                    SDL_free(base);
                    return TRUE;
                }
            }
            SDL_free(base);
        }
    }

    for (i = 0; candidates[i]; i++)
    {
        if (sdl2_file_readable(candidates[i]))
        {
            my_strcpy(buf, candidates[i], max);
            return TRUE;
        }
    }

#if !defined(_WIN32) && !defined(__EMSCRIPTEN__)
    {
        FILE *fp = popen("fc-match -f '%{file}' 'monospace:style=Regular' 2>/dev/null", "r");
        if (fp)
        {
            char line[1024];
            bool ok = FALSE;

            if (fgets(line, sizeof(line), fp))
            {
                size_t len = strlen(line);
                while (len && (line[len - 1] == '\n' || line[len - 1] == '\r'))
                    line[--len] = '\0';
                if (sdl2_file_readable(line))
                {
                    my_strcpy(buf, line, max);
                    ok = TRUE;
                }
            }
            pclose(fp);
            if (ok) return TRUE;
        }
    }
#endif

    return FALSE;
}

static cptr sdl2_pane_title(int idx)
{
    u32b wf;

    if (idx == 0)
#ifdef __EMSCRIPTEN__
        return sdl2.docked_mode ? "CrawlBand" : "CrawlBand -- Web Edition";
#else
        return sdl2.docked_mode ? "CrawlBand" : "CrawlBand -- Desktop Edition";
#endif

    wf = window_flag[idx];
    if (wf & PW_MONSTER_LIST) return "Monsters";
    if (wf & PW_OBJECT_LIST)  return "Objects";
    if (wf & PW_EQUIP)        return "Equipment";
    if (wf & PW_INVEN)        return "Inventory";
    if (wf & PW_MESSAGE)      return "Messages";
    if (wf & PW_MONSTER)      return "Monster Recall";
    if (wf & PW_OBJECT)       return "Object Recall";
    if (wf & PW_SPELL)        return "Spells";
    if (wf & PW_OVERHEAD)     return "Overhead Map";
    if (wf & PW_DUNGEON)      return "Dungeon View";

    switch (idx)
    {
    case 1: return "Monsters";
    case 2: return "Objects";
    case 3: return "Equipment";
    case 4: return "Messages";
    default: return "Window";
    }
}


/*** Layout Persistence (ANGBAND_DIR_USER/sdl2-layout.ini) ***/

static bool sdl2_layout_path(char *buf, size_t max)
{
    if (!ANGBAND_DIR_USER || !ANGBAND_DIR_USER[0]) return FALSE;
    path_build(buf, max, ANGBAND_DIR_USER, "sdl2-layout.ini");
    return TRUE;
}

static void sdl2_load_layout(void)
{
    char path[1024];
    char line[256];
    FILE *fp;

    if (arg_test) return;
    if (!sdl2_layout_path(path, sizeof(path))) return;

    fp = fopen(path, "r");
    if (!fp) return;

    while (fgets(line, sizeof(line), fp))
    {
        char *eq = strchr(line, '=');
        char *key = line;
        char *val;

        if (!eq || line[0] == '#' || line[0] == ';') continue;
        *eq = '\0';
        val = eq + 1;

#ifndef __EMSCRIPTEN__
        if (streq(key, "win_w"))
            sdl2.win_w = sdl2_clamp_int(atoi(val), SDL2_MIN_WIN_W, 7680);
        else if (streq(key, "win_h"))
            sdl2.win_h = sdl2_clamp_int(atoi(val), SDL2_MIN_WIN_H, 4320);
        else if (streq(key, "maximized"))
            sdl2.maximized = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "fullscreen"))
            sdl2.fullscreen = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "font_size"))
            sdl2.logical_pt = sdl2_clamp_int(atoi(val), SDL2_MIN_PT, SDL2_MAX_PT);
#else
        if (streq(key, "font_size"))
        {
            int saved_pt = atoi(val);
            /* Auto-heal returning browser sessions poisoned by earlier 30pt double-DPR default */
            if (saved_pt >= SDL2_MIN_PT && saved_pt <= 22)
                sdl2.logical_pt = saved_pt;
        }
#endif
        else if (streq(key, "split_x"))
            sdl2.split_x = sdl2_clamp_float((float)atof(val), 0.45f, 0.85f);
        else if (streq(key, "split_y"))
            sdl2.split_y = sdl2_clamp_float((float)atof(val), 0.55f, 0.90f);
        else if (streq(key, "r_split1"))
            sdl2.r_split1 = sdl2_clamp_float((float)atof(val), 0.15f, 0.70f);
        else if (streq(key, "r_split2"))
            sdl2.r_split2 = sdl2_clamp_float((float)atof(val), 0.30f, 0.85f);
        else if (streq(key, "tile_mode"))
        {
            sdl2.tile_mode = atoi(val) ? TRUE : FALSE;
            sdl2.tile_mode_pref_set = TRUE;
        }
        else if (streq(key, "vfx_enabled"))
            sdl2_vfx_opts.vfx_enabled = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "depth_25d"))
            sdl2_vfx_opts.depth_25d = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "idle_motion"))
            sdl2_vfx_opts.idle_motion = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "minimap_enabled"))
            sdl2_vfx_opts.minimap_enabled = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "audio_enabled"))
            sdl2_vfx_opts.audio_enabled = atoi(val) ? TRUE : FALSE;
        else if (streq(key, "audio_volume"))
            sdl2_vfx_opts.audio_volume = sdl2_clamp_int(atoi(val), 0, 100);
        else if (streq(key, "low_hp_vignette"))
            sdl2_vfx_opts.low_hp_vignette = atoi(val) ? TRUE : FALSE;
    }

    if (sdl2.r_split2 < sdl2.r_split1 + 0.15f)
        sdl2.r_split2 = sdl2_clamp_float(sdl2.r_split1 + 0.25f, 0.40f, 0.85f);

    fclose(fp);
}

static void sdl2_save_layout(void)
{
    char path[1024];
    FILE *fp;
    Uint32 flags;

    if (arg_test) return;
    if (!sdl2_layout_path(path, sizeof(path))) return;

    if (sdl2.window)
    {
        flags = SDL_GetWindowFlags(sdl2.window);
        sdl2.fullscreen = (flags & (SDL_WINDOW_FULLSCREEN | SDL_WINDOW_FULLSCREEN_DESKTOP)) ? TRUE : FALSE;
        sdl2.maximized = (flags & SDL_WINDOW_MAXIMIZED) ? TRUE : FALSE;
        if (!sdl2.fullscreen && !sdl2.maximized)
            SDL_GetWindowSize(sdl2.window, &sdl2.win_w, &sdl2.win_h);
    }

    fp = fopen(path, "w");
    if (!fp) return;

    fprintf(fp, "# CrawlBand SDL2 workstation layout\n");
    fprintf(fp, "win_w=%d\n", sdl2.win_w);
    fprintf(fp, "win_h=%d\n", sdl2.win_h);
    fprintf(fp, "maximized=%d\n", sdl2.maximized ? 1 : 0);
    fprintf(fp, "fullscreen=%d\n", sdl2.fullscreen ? 1 : 0);
    fprintf(fp, "font_size=%d\n", sdl2.logical_pt);
    fprintf(fp, "split_x=%.4f\n", sdl2.split_x);
    fprintf(fp, "split_y=%.4f\n", sdl2.split_y);
    fprintf(fp, "r_split1=%.4f\n", sdl2.r_split1);
    fprintf(fp, "r_split2=%.4f\n", sdl2.r_split2);
    fprintf(fp, "tile_mode=%d\n", sdl2.tile_mode ? 1 : 0);
    fprintf(fp, "vfx_enabled=%d\n", sdl2_vfx_opts.vfx_enabled ? 1 : 0);
    fprintf(fp, "depth_25d=%d\n", sdl2_vfx_opts.depth_25d ? 1 : 0);
    fprintf(fp, "idle_motion=%d\n", sdl2_vfx_opts.idle_motion ? 1 : 0);
    fprintf(fp, "minimap_enabled=%d\n", sdl2_vfx_opts.minimap_enabled ? 1 : 0);
    fprintf(fp, "audio_enabled=%d\n", sdl2_vfx_opts.audio_enabled ? 1 : 0);
    fprintf(fp, "audio_volume=%d\n", sdl2_vfx_opts.audio_volume);
    fprintf(fp, "low_hp_vignette=%d\n", sdl2_vfx_opts.low_hp_vignette ? 1 : 0);
    fclose(fp);
    sdl2.layout_dirty = FALSE;
#ifdef __EMSCRIPTEN__
    EM_ASM({
        if (window.crawlbandSyncSaves) window.crawlbandSyncSaves();
    });
#endif
}


/*** Fonts & Glyph Atlas ***/

static bool sdl2_load_fonts_and_atlas(void)
{
    SDL_Color white = { 255, 255, 255, 255 };
    SDL_Surface *atlas;
    int ww = 0, wh = 0, ow = 0, oh = 0;
    int px_size, chrome_px;
    int minx, maxx, miny, maxy, advance;
    int rows = (SDL2_GLYPH_COUNT + SDL2_ATLAS_COLS - 1) / SDL2_ATLAS_COLS;
    int i;

    SDL_GetWindowSize(sdl2.window, &ww, &wh);
    if (!sdl2_get_output_size(&ow, &oh) || ww <= 0) ow = ww;
    sdl2.scale = (ww > 0 && ow > 0) ? (float)ow / (float)ww : 1.0f;
    if (sdl2.scale < 1.0f) sdl2.scale = 1.0f;

    px_size = MAX(8, (int)(sdl2.logical_pt * sdl2.scale + 0.5f));
    chrome_px = MAX(10, (int)(sdl2_clamp_int((int)(sdl2.logical_pt * 0.72f), 11, 16) * sdl2.scale + 0.5f));

    if (sdl2.font) { TTF_CloseFont(sdl2.font); sdl2.font = NULL; }
    if (sdl2.chrome_font) { TTF_CloseFont(sdl2.chrome_font); sdl2.chrome_font = NULL; }

    sdl2.font = TTF_OpenFont(sdl2.font_path, px_size);
    if (!sdl2.font) return FALSE;
    TTF_SetFontHinting(sdl2.font, TTF_HINTING_LIGHT);

    sdl2.chrome_font = TTF_OpenFont(sdl2.font_path, chrome_px);
    if (sdl2.chrome_font)
        TTF_SetFontHinting(sdl2.chrome_font, TTF_HINTING_LIGHT);

    if (TTF_GlyphMetrics(sdl2.font, 'M', &minx, &maxx, &miny, &maxy, &advance) != 0)
        return FALSE;

    sdl2.cw = MAX(1, advance);
    sdl2.ch = MAX(1, TTF_FontHeight(sdl2.font));
    sdl2.divider_px = MAX(2, (int)(2.0f * sdl2.scale + 0.5f));
    sdl2.header_h = sdl2.chrome_font
        ? (TTF_FontHeight(sdl2.chrome_font) + MAX(6, (int)(6.0f * sdl2.scale + 0.5f)))
        : MAX(18, (int)(20.0f * sdl2.scale + 0.5f));

    atlas = SDL_CreateRGBSurfaceWithFormat(0, SDL2_ATLAS_COLS * sdl2.cw,
        rows * sdl2.ch, 32, SDL_PIXELFORMAT_RGBA32);
    if (!atlas) return FALSE;
    SDL_FillRect(atlas, NULL, SDL_MapRGBA(atlas->format, 0, 0, 0, 0));

    for (i = 0; i < SDL2_GLYPH_COUNT; i++)
    {
        Uint16 cp = (Uint16)(SDL2_GLYPH_FIRST + i);
        SDL_Surface *g;
        SDL_Rect src, dst;

        if (cp == 127 || (cp >= 128 && cp < 160)) continue;
        if (!TTF_GlyphIsProvided(sdl2.font, cp)) continue;

        g = TTF_RenderGlyph_Blended(sdl2.font, cp, white);
        if (!g) continue;

        src.x = 0;
        src.y = 0;
        src.w = MIN(g->w, sdl2.cw);
        src.h = MIN(g->h, sdl2.ch);
        dst.x = (i % SDL2_ATLAS_COLS) * sdl2.cw;
        dst.y = (i / SDL2_ATLAS_COLS) * sdl2.ch;
        dst.w = src.w;
        dst.h = src.h;

        SDL_SetSurfaceBlendMode(g, SDL_BLENDMODE_NONE);
        SDL_BlitSurface(g, &src, atlas, &dst);
        SDL_FreeSurface(g);
    }

    if (sdl2.glyphs) SDL_DestroyTexture(sdl2.glyphs);
    sdl2.glyphs = SDL_CreateTextureFromSurface(sdl2.renderer, atlas);
    SDL_FreeSurface(atlas);
    if (!sdl2.glyphs) return FALSE;
    SDL_SetTextureBlendMode(sdl2.glyphs, SDL_BLENDMODE_BLEND);

    /* Invalidate cached chrome textures so they re-rasterize at new DPI/pt */
    if (sdl2.hint_tex) { SDL_DestroyTexture(sdl2.hint_tex); sdl2.hint_tex = NULL; }
    sdl2.cached_hint_pt = 0;
    sdl2.cached_hint_tile = -1;
    for (i = 0; i < SDL2_NUM_PANES; i++)
    {
        if (sdl2.panes[i].title_tex)
        {
            SDL_DestroyTexture(sdl2.panes[i].title_tex);
            sdl2.panes[i].title_tex = NULL;
        }
        sdl2.panes[i].cached_title[0] = '\0';
    }
    return TRUE;
}


/*** Pane Target Textures & Rendering ***/

static bool sdl2_create_pane_screen(sdl2_pane *p, int cols, int rows)
{
    SDL_Texture *tex;
    int tex_w, tex_h;

    cols = sdl2_clamp_int(cols, 1, TERM_MAX_DIM);
    rows = sdl2_clamp_int(rows, 1, TERM_MAX_DIM);
    tex_w = MAX(1, cols * sdl2.cw);
    tex_h = MAX(1, rows * sdl2.ch);

    tex = SDL_CreateTexture(sdl2.renderer, SDL_PIXELFORMAT_RGBA8888,
        SDL_TEXTUREACCESS_TARGET, tex_w, tex_h);
    if (!tex) return FALSE;

    if (p->screen) SDL_DestroyTexture(p->screen);
    p->screen = tex;
    p->cols = cols;
    p->rows = rows;

    SDL_SetRenderTarget(sdl2.renderer, p->screen);
    SDL_SetRenderDrawColor(sdl2.renderer, 0, 0, 0, 255);
    SDL_RenderClear(sdl2.renderer);
    SDL_SetRenderTarget(sdl2.renderer, NULL);
    return TRUE;
}

static void sdl2_fill_cells(sdl2_pane *p, int x, int y, int w, int h)
{
    SDL_Rect r;

    if (!p->screen) return;
    r.x = x * sdl2.cw;
    r.y = y * sdl2.ch;
    r.w = w * sdl2.cw;
    r.h = h * sdl2.ch;

    SDL_SetRenderTarget(sdl2.renderer, p->screen);
    SDL_SetRenderDrawColor(sdl2.renderer, 0, 0, 0, 255);
    SDL_RenderFillRect(sdl2.renderer, &r);
}

static SDL_Texture *sdl2_make_chrome_tex(cptr text, SDL_Color col, int *out_w, int *out_h)
{
    SDL_Surface *surf;
    SDL_Texture *tex;

    if (!sdl2.chrome_font || !text || !text[0]) return NULL;
    surf = TTF_RenderUTF8_Blended(sdl2.chrome_font, text, col);
    if (!surf) return NULL;

    tex = SDL_CreateTextureFromSurface(sdl2.renderer, surf);
    if (tex)
    {
        *out_w = surf->w;
        *out_h = surf->h;
    }
    SDL_FreeSurface(surf);
    return tex;
}

static void sdl2_draw_pane(sdl2_pane *p)
{
    SDL_Rect dst;
    int pad = MAX(6, (int)(7.0f * sdl2.scale + 0.5f));

    /* Pane body background */
    SDL_SetRenderDrawColor(sdl2.renderer, 0, 0, 0, 255);
    SDL_RenderFillRect(sdl2.renderer, &p->body_rect);

    /* Pane header bar */
    SDL_SetRenderDrawColor(sdl2.renderer, 20, 25, 35, 255);
    SDL_RenderFillRect(sdl2.renderer, &p->header_rect);

    /* Subtle 1px bottom line under header */
    SDL_SetRenderDrawColor(sdl2.renderer, 42, 51, 68, 255);
    SDL_RenderDrawLine(sdl2.renderer,
        p->header_rect.x,
        p->header_rect.y + p->header_rect.h - 1,
        p->header_rect.x + p->header_rect.w - 1,
        p->header_rect.y + p->header_rect.h - 1);

    /* Cached header title label (zero per-frame allocations) */
    if (sdl2.chrome_font)
    {
        cptr title = sdl2_pane_title(p->idx);
        int text_y = p->header_rect.y + MAX(1, (p->header_rect.h - TTF_FontHeight(sdl2.chrome_font)) / 2);
        int max_w = p->header_rect.w - 2 * pad;

        if (!p->title_tex || !streq(p->cached_title, title))
        {
            SDL_Color title_col;
            title_col.r = (p->idx == 0) ? 222 : 160;
            title_col.g = (p->idx == 0) ? 232 : 178;
            title_col.b = (p->idx == 0) ? 248 : 204;
            title_col.a = 255;

            if (p->title_tex) SDL_DestroyTexture(p->title_tex);
            p->title_tex = sdl2_make_chrome_tex(title, title_col, &p->title_w, &p->title_h);
            my_strcpy(p->cached_title, title, sizeof(p->cached_title));
        }

        if (p->title_tex && max_w > 0)
        {
            SDL_Rect src, tdst;
            src.x = 0;
            src.y = 0;
            src.w = MIN(p->title_w, max_w);
            src.h = p->title_h;
            tdst.x = p->header_rect.x + pad;
            tdst.y = text_y;
            tdst.w = src.w;
            tdst.h = src.h;
            SDL_RenderCopy(sdl2.renderer, p->title_tex, &src, &tdst);
        }

        /* Right-aligned compact shortcut/zoom/tile badge on Term 0 */
        if (p->idx == 0)
        {
            int cur_tile_flag = (sdl2.tile_mode && sdl2_tiles_available()) ? 1 : 0;
            if (!sdl2.hint_tex || sdl2.cached_hint_pt != sdl2.logical_pt ||
                sdl2.cached_hint_tile != cur_tile_flag)
            {
                char hint[128];
                SDL_Color hint_col = { 112, 128, 152, 255 };

                strnfmt(hint, sizeof(hint), "%dpt  %s (F10)  Ctrl+/- Zoom  F11 Fullscreen",
                    sdl2.logical_pt, cur_tile_flag ? "Tiles" : "ASCII");
                if (sdl2.hint_tex) SDL_DestroyTexture(sdl2.hint_tex);
                sdl2.hint_tex = sdl2_make_chrome_tex(hint, hint_col, &sdl2.hint_w, &sdl2.hint_h);
                sdl2.cached_hint_pt = sdl2.logical_pt;
                sdl2.cached_hint_tile = cur_tile_flag;
            }
            if (sdl2.hint_tex && sdl2.hint_w + p->title_w + 3 * pad < p->header_rect.w)
            {
                SDL_Rect hdst;
                hdst.x = p->header_rect.x + p->header_rect.w - sdl2.hint_w - pad;
                hdst.y = text_y;
                hdst.w = sdl2.hint_w;
                hdst.h = sdl2.hint_h;
                SDL_RenderCopy(sdl2.renderer, sdl2.hint_tex, NULL, &hdst);
            }
        }
    }

    /* Blit pane cell texture crisp 1:1 into body_rect */
    if (p->screen)
    {
        dst.x = p->body_rect.x;
        dst.y = p->body_rect.y;
        dst.w = MIN(p->body_rect.w, p->cols * sdl2.cw);
        dst.h = MIN(p->body_rect.h, p->rows * sdl2.ch);
        SDL_RenderCopy(sdl2.renderer, p->screen, NULL, &dst);
    }
}

static bool sdl2_pixel_to_term0(int mx_px, int my_px, int *out_col, int *out_row)
{
    sdl2_pane *p0 = &sdl2.panes[0];

    if (sdl2.cw <= 0 || sdl2.ch <= 0) return FALSE;
    if (mx_px < p0->body_rect.x || mx_px >= p0->body_rect.x + p0->body_rect.w) return FALSE;
    if (my_px < p0->body_rect.y || my_px >= p0->body_rect.y + p0->body_rect.h) return FALSE;
    *out_col = (mx_px - p0->body_rect.x) / sdl2.cw;
    *out_row = (my_px - p0->body_rect.y) / sdl2.ch;
    return TRUE;
}

static bool sdl2_pixel_to_cave(int mx_px, int my_px, int *out_cy, int *out_cx)
{
    sdl2_pane *p0 = &sdl2.panes[0];
    int cx, cy;

    if (!map_viewport_active()) return FALSE;

    if (sdl2.tile_mode && sdl2_tiles_available() && sdl2.tile_sz > 0)
    {
        SDL_Rect mr = sdl2.map_px_rect;
        if (mx_px < mr.x || mx_px >= mr.x + mr.w) return FALSE;
        if (my_px < mr.y || my_px >= mr.y + mr.h) return FALSE;

        cx = sdl2.tile_cam_x0 + (mx_px - mr.x) / sdl2.tile_sz;
        cy = sdl2.tile_cam_y0 + (my_px - mr.y) / sdl2.tile_sz;
    }
    else
    {
        rect_t mr = ui_main_map_rect();
        int scol, srow;

        if (sdl2.cw <= 0 || sdl2.ch <= 0) return FALSE;
        if (mx_px < p0->body_rect.x || my_px < p0->body_rect.y) return FALSE;

        scol = (mx_px - p0->body_rect.x) / sdl2.cw;
        srow = (my_px - p0->body_rect.y) / sdl2.ch;
        if (scol < mr.x || scol >= mr.x + mr.cx) return FALSE;
        if (srow < mr.y || srow >= mr.y + mr.cy) return FALSE;

        cx = viewport_origin.x + (scol - mr.x);
        cy = viewport_origin.y + (srow - mr.y);
    }

    if (!in_bounds2(cy, cx)) return FALSE;
    *out_cy = cy;
    *out_cx = cx;
    return TRUE;
}

static void sdl2_draw_tile_map(sdl2_pane *p)
{
    rect_t mr;
    SDL_Rect map_px;
    int tile_sz;
    int vis_cols, vis_rows;
    int ox, oy;
    int focus_x, focus_y;
    int cam_x0, cam_y0;
    int curs_cx = -1, curs_cy = -1;
    bool curs_in_map = FALSE;
    int rx, ry;

    if (!p || p->idx != 0 || !sdl2.tile_mode || !sdl2_tiles_available()) return;
    if (!map_viewport_active()) return;

    mr = ui_main_map_rect();
    map_px.x = p->body_rect.x + mr.x * sdl2.cw;
    map_px.y = p->body_rect.y + mr.y * sdl2.ch;
    map_px.w = MIN(p->body_rect.w - mr.x * sdl2.cw, mr.cx * sdl2.cw);
    map_px.h = MIN(p->body_rect.h - mr.y * sdl2.ch, mr.cy * sdl2.ch);
    if (map_px.w < 16 || map_px.h < 16) return;

    /* Crisp square tile size scaled with font zoom & HiDPI; snap near 32/64 for 1:1 / 2:1 pixel art */
    tile_sz = sdl2_clamp_int((int)(sdl2.ch * 1.45f + 0.5f), 24, 96);
    if (tile_sz >= 29 && tile_sz <= 35) tile_sz = 32;
    else if (tile_sz >= 60 && tile_sz <= 68) tile_sz = 64;

    vis_cols = MAX(1, map_px.w / tile_sz);
    vis_rows = MAX(1, map_px.h / tile_sz);
    ox = map_px.x + (map_px.w - vis_cols * tile_sz) / 2;
    oy = map_px.y + (map_px.h - vis_rows * tile_sz) / 2;

    focus_x = px;
    focus_y = py;

    /* Follow look/targeting cursor cleanly when active inside Term 0 map */
    if (p->t.scr && p->t.scr->cv)
    {
        int sx = p->t.scr->cx;
        int sy = p->t.scr->cy;
        if (sx >= mr.x && sx < mr.x + mr.cx && sy >= mr.y && sy < mr.y + mr.cy)
        {
            curs_cx = viewport_origin.x + (sx - mr.x);
            curs_cy = viewport_origin.y + (sy - mr.y);
            if (in_bounds2(curs_cy, curs_cx))
            {
                curs_in_map = TRUE;
                if (curs_cx != px || curs_cy != py)
                {
                    focus_x = curs_cx;
                    focus_y = curs_cy;
                }
            }
        }
    }

    cam_x0 = focus_x - vis_cols / 2;
    cam_y0 = focus_y - vis_rows / 2;
    if (cur_wid <= vis_cols)
        cam_x0 = 0;
    else
        cam_x0 = sdl2_clamp_int(cam_x0, 0, cur_wid - vis_cols);

    if (cur_hgt <= vis_rows)
        cam_y0 = 0;
    else
        cam_y0 = sdl2_clamp_int(cam_y0, 0, cur_hgt - vis_rows);

    {
        int nudge_x = 0, nudge_y = 0;
        sdl2_vfx_camera_nudge(&nudge_x, &nudge_y);
        ox += nudge_x;
        oy += nudge_y;
    }

    sdl2.map_px_rect.x = ox;
    sdl2.map_px_rect.y = oy;
    sdl2.map_px_rect.w = vis_cols * tile_sz;
    sdl2.map_px_rect.h = vis_rows * tile_sz;
    sdl2.tile_sz = tile_sz;
    sdl2.tile_cam_x0 = cam_x0;
    sdl2.tile_cam_y0 = cam_y0;
    sdl2.tile_vis_cols = vis_cols;
    sdl2.tile_vis_rows = vis_rows;

    /* Clear ASCII map area cleanly while preserving top messages, right sidebar & bottom status bar */
    SDL_SetRenderDrawBlendMode(sdl2.renderer, SDL_BLENDMODE_NONE);
    SDL_SetRenderDrawColor(sdl2.renderer, 0, 0, 0, 255);
    SDL_RenderFillRect(sdl2.renderer, &map_px);

    SDL_RenderSetClipRect(sdl2.renderer, &map_px);

    for (ry = 0; ry < vis_rows; ry++)
    {
        int cy = cam_y0 + ry;
        if (cy < 0 || cy >= cur_hgt) continue;

        for (rx = 0; rx < vis_cols; rx++)
        {
            int cx = cam_x0 + rx;
            tile_cell_t cell;
            SDL_Rect dst;

            if (cx < 0 || cx >= cur_wid) continue;
            if (!map_tile_query_cave(cy, cx, &cell)) continue;

            dst.x = ox + rx * tile_sz;
            dst.y = oy + ry * tile_sz;
            dst.w = tile_sz;
            dst.h = tile_sz;

            /* Layers 1..4 */
            sdl2_tiles_draw_cell(sdl2.renderer, &cell, &dst);

            /* Layer 5: Active spell projectile/ball VFX from Term 0 buffer */
            if (p->t.scr && p->t.scr->c && p->t.scr->a &&
                cell.actor_kind == TILE_ACTOR_NONE && !cell.has_item)
            {
                int sx = mr.x + (cx - viewport_origin.x);
                int sy = mr.y + (cy - viewport_origin.y);
                if (sx >= mr.x && sx < mr.x + mr.cx && sy >= mr.y && sy < mr.y + mr.cy &&
                    sx < p->t.wid && sy < p->t.hgt)
                {
                    char tc = p->t.scr->c[sy][sx];
                    byte ta = p->t.scr->a[sy][sx];
                    if (tc == '*' || tc == '/' || tc == '\\' || tc == '|' || tc == '-')
                    {
                        feature_type *f_ptr = &f_info[cell.feat];
                        if (!have_flag(f_ptr->flags, FF_WALL) &&
                            !have_flag(f_ptr->flags, FF_DOOR) &&
                            !have_flag(f_ptr->flags, FF_TRAP) &&
                            !have_flag(f_ptr->flags, FF_STAIRS))
                        {
                            sdl2_tiles_draw_fx(sdl2.renderer, &dst, ta, tc);
                        }
                    }
                }
            }

            /* Layer 5: Live look/target cursor or subtle mouse hover reticle */
            if (curs_in_map && curs_cx == cx && curs_cy == cy && (cx != px || cy != py))
                sdl2_tiles_draw_cursor(sdl2.renderer, &dst, (target_who != 0), FALSE);
            else if (inkey_flag && sdl2.hover_in_map && sdl2.hover_cx == cx && sdl2.hover_cy == cy)
                sdl2_tiles_draw_cursor(sdl2.renderer, &dst, FALSE, TRUE);
        }
    }

    /* Layer 5b: Non-blocking Combat Juice & Vignette Overlay */
    sdl2_vfx_render_overlay(sdl2.renderer,
        sdl2.map_px_rect.x, sdl2.map_px_rect.y,
        sdl2.map_px_rect.w, sdl2.map_px_rect.h,
        sdl2.tile_cam_x0, sdl2.tile_cam_y0,
        sdl2.tile_sz, sdl2.tile_sz,
        SDL_GetTicks());

    SDL_RenderSetClipRect(sdl2.renderer, NULL);

    /* Preserve multi-line message dropdowns on top of tile map */
    if (p->screen && !msg_line_is_empty())
    {
        rect_t msgr = msg_line_rect();
        if (msgr.cy > 1)
        {
            SDL_Rect msrc, mdst;
            int mw = MIN(msgr.cx, p->cols - msgr.x) * sdl2.cw;
            int mh = MIN(msgr.cy, p->rows - msgr.y) * sdl2.ch;
            if (mw > 0 && mh > 0)
            {
                msrc.x = msgr.x * sdl2.cw;
                msrc.y = msgr.y * sdl2.ch;
                msrc.w = mw;
                msrc.h = mh;
                mdst.x = p->body_rect.x + msrc.x;
                mdst.y = p->body_rect.y + msrc.y;
                mdst.w = mw;
                mdst.h = mh;
                SDL_RenderCopy(sdl2.renderer, p->screen, &msrc, &mdst);
            }
        }
    }
}

static void sdl2_draw_hover_tooltip(void)
{
    hover_tooltip_t tip;
    int ow = 0, oh = 0;
    int pad_x, pad_y, line_h, gap_y;
    int max_w = 0;
    int card_w, card_h, card_x, card_y;
    int i;
    SDL_Rect card;

    if (!sdl2.hover_visible || !sdl2.chrome_font || !inkey_flag ||
        !map_viewport_active() || sdl2.in_inspect)
        return;

    if (!ui_hover_inspect_cave(sdl2.hover_cy, sdl2.hover_cx, &tip) || tip.line_count <= 0)
    {
        sdl2.hover_visible = FALSE;
        return;
    }

    if (!sdl2_get_output_size(&ow, &oh))
        return;

    pad_x = MAX(8, (int)(9.0f * sdl2.scale + 0.5f));
    pad_y = MAX(6, (int)(7.0f * sdl2.scale + 0.5f));
    line_h = TTF_FontHeight(sdl2.chrome_font);
    gap_y = MAX(2, (int)(2.0f * sdl2.scale + 0.5f));

    for (i = 0; i < tip.line_count; i++)
    {
        int tw = 0, th = 0;
        if (TTF_SizeUTF8(sdl2.chrome_font, tip.lines[i], &tw, &th) == 0 && tw > max_w)
            max_w = tw;
    }

    card_w = MIN(ow - 16, max_w + 2 * pad_x);
    card_h = tip.line_count * line_h + MAX(0, tip.line_count - 1) * gap_y + 2 * pad_y;

    card_x = sdl2.hover_mx + MAX(16, (int)(18.0f * sdl2.scale + 0.5f));
    card_y = sdl2.hover_my + MAX(16, (int)(18.0f * sdl2.scale + 0.5f));

    if (card_x + card_w > ow - 8)
        card_x = sdl2.hover_mx - card_w - MAX(12, (int)(14.0f * sdl2.scale + 0.5f));
    if (card_y + card_h > oh - 8)
        card_y = sdl2.hover_my - card_h - MAX(12, (int)(14.0f * sdl2.scale + 0.5f));

    card_x = sdl2_clamp_int(card_x, 8, MAX(8, ow - card_w - 8));
    card_y = sdl2_clamp_int(card_y, 8, MAX(8, oh - card_h - 8));

    card.x = card_x;
    card.y = card_y;
    card.w = card_w;
    card.h = card_h;

    SDL_SetRenderDrawBlendMode(sdl2.renderer, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(sdl2.renderer, 14, 18, 28, 234);
    SDL_RenderFillRect(sdl2.renderer, &card);

    SDL_SetRenderDrawColor(sdl2.renderer, 92, 120, 166, 238);
    SDL_RenderDrawRect(sdl2.renderer, &card);

    for (i = 0; i < tip.line_count; i++)
    {
        byte a = tip.colors[i] & 0x1F;
        SDL_Color col;
        int tw = 0, th = 0;
        SDL_Texture *ltex;

        col.r = angband_color_table[a][1];
        col.g = angband_color_table[a][2];
        col.b = angband_color_table[a][3];
        col.a = 255;

        ltex = sdl2_make_chrome_tex(tip.lines[i], col, &tw, &th);
        if (ltex)
        {
            SDL_Rect src, ldst;
            src.x = 0;
            src.y = 0;
            src.w = MIN(tw, card_w - 2 * pad_x);
            src.h = th;
            ldst.x = card_x + pad_x;
            ldst.y = card_y + pad_y + i * (line_h + gap_y);
            ldst.w = src.w;
            ldst.h = src.h;
            SDL_RenderCopy(sdl2.renderer, ltex, &src, &ldst);
            SDL_DestroyTexture(ltex);
        }
    }
}

static void sdl2_draw_ascii_windup_overlay(sdl2_pane *p)
{
    rect_t mr;
    int sx, sy;

    if (!p || p->idx != 0) return;
    if (sdl2.tile_mode && sdl2_tiles_available()) return;
    if (!map_viewport_active()) return;

    mr = ui_main_map_rect();
    for (sy = mr.y; sy < mr.y + mr.cy; sy++)
    {
        int cy = viewport_origin.y + (sy - mr.y);
        if (cy < 0 || cy >= cur_hgt) continue;

        for (sx = mr.x; sx < mr.x + mr.cx; sx++)
        {
            int cx = viewport_origin.x + (sx - mr.x);
            SDL_Rect r;

            if (cx < 0 || cx >= cur_wid) continue;
            if (!ui_tile_has_windup_danger(cy, cx)) continue;

            r.x = p->body_rect.x + sx * sdl2.cw;
            r.y = p->body_rect.y + sy * sdl2.ch;
            r.w = sdl2.cw;
            r.h = sdl2.ch;

            SDL_SetRenderDrawBlendMode(sdl2.renderer, SDL_BLENDMODE_BLEND);
            SDL_SetRenderDrawColor(sdl2.renderer, 235, 36, 36, no_screen_flash ? 88 : 112);
            SDL_RenderFillRect(sdl2.renderer, &r);
            SDL_SetRenderDrawColor(sdl2.renderer, 255, 200, 68, 225);
            SDL_RenderDrawRect(sdl2.renderer, &r);
        }
    }
}

static void sdl2_draw_minimap(void)
{
    SDL_Rect frame, hdr, body;
    int hh, pad, inner_w, inner_h;
    int map_w, map_h, ox, oy;
    int cy, cx;
    Uint32 now_ms;

    if (!sdl2.docked_mode || sdl2.compact_active || !sdl2_vfx_opts.minimap_enabled)
        return;
    if (!character_dungeon || cur_wid <= 0 || cur_hgt <= 0)
        return;
    if (sdl2.minimap_rect.w < 32 || sdl2.minimap_rect.h < 32)
        return;

    frame = sdl2.minimap_rect;
    hh = MIN(sdl2.header_h, MAX(0, frame.h - 16));
    hdr.x = frame.x;
    hdr.y = frame.y;
    hdr.w = frame.w;
    hdr.h = hh;
    body.x = frame.x;
    body.y = frame.y + hh;
    body.w = frame.w;
    body.h = MAX(1, frame.h - hh);

    /* Header strip */
    SDL_SetRenderDrawBlendMode(sdl2.renderer, SDL_BLENDMODE_NONE);
    SDL_SetRenderDrawColor(sdl2.renderer, 20, 25, 35, 255);
    SDL_RenderFillRect(sdl2.renderer, &hdr);
    SDL_SetRenderDrawColor(sdl2.renderer, 42, 51, 68, 255);
    SDL_RenderDrawLine(sdl2.renderer, hdr.x, hdr.y + hdr.h - 1, hdr.x + hdr.w - 1, hdr.y + hdr.h - 1);

    if (sdl2.chrome_font)
    {
        pad = MAX(6, (int)(7.0f * sdl2.scale + 0.5f));
        if (!sdl2.minimap_title_tex)
        {
            SDL_Color tc = { 160, 178, 204, 255 };
            sdl2.minimap_title_tex = sdl2_make_chrome_tex("Minimap (Alt+M)", tc,
                &sdl2.minimap_title_w, &sdl2.minimap_title_h);
        }
        if (sdl2.minimap_title_tex && hdr.w > 2 * pad)
        {
            SDL_Rect src, tdst;
            src.x = 0;
            src.y = 0;
            src.w = MIN(sdl2.minimap_title_w, hdr.w - 2 * pad);
            src.h = sdl2.minimap_title_h;
            tdst.x = hdr.x + pad;
            tdst.y = hdr.y + MAX(1, (hdr.h - TTF_FontHeight(sdl2.chrome_font)) / 2);
            tdst.w = src.w;
            tdst.h = src.h;
            SDL_RenderCopy(sdl2.renderer, sdl2.minimap_title_tex, &src, &tdst);
        }
    }

    /* Map body backdrop */
    SDL_SetRenderDrawColor(sdl2.renderer, 8, 11, 17, 255);
    SDL_RenderFillRect(sdl2.renderer, &body);

    pad = 4;
    inner_w = MAX(1, body.w - 2 * pad);
    inner_h = MAX(1, body.h - 2 * pad);
    map_w = inner_w;
    map_h = inner_h;
    if (cur_wid * inner_h > cur_hgt * inner_w)
        map_h = MAX(1, (inner_w * cur_hgt) / cur_wid);
    else
        map_w = MAX(1, (inner_h * cur_wid) / cur_hgt);

    ox = body.x + (body.w - map_w) / 2;
    oy = body.y + (body.h - map_h) / 2;

    for (cy = 0; cy < cur_hgt; cy++)
    {
        int py0 = oy + (cy * map_h) / cur_hgt;
        int py1 = oy + ((cy + 1) * map_h) / cur_hgt;
        int ph = MAX(1, py1 - py0);

        for (cx = 0; cx < cur_wid; cx++)
        {
            cave_type *c_ptr = &cave[cy][cx];
            bool seen = (c_ptr->info & (CAVE_MARK | CAVE_AWARE)) ? TRUE : FALSE;
            bool in_los = player_can_see_bold(cy, cx) ? TRUE : FALSE;
            feature_type *f_ptr;
            Uint8 r, g, b;
            int px0, px1;
            SDL_Rect cell_r;

            if (!seen && !in_los) continue;

            f_ptr = &f_info[c_ptr->feat];
            if (c_ptr->m_idx > 0 && m_list[c_ptr->m_idx].ml)
            {
                r = 238; g = 74; b = 74;
            }
            else if (have_flag(f_ptr->flags, FF_STAIRS) || have_flag(f_ptr->flags, FF_SHAFT))
            {
                r = 86; g = 228; b = 255;
            }
            else if (have_flag(f_ptr->flags, FF_STORE) || have_flag(f_ptr->flags, FF_BLDG))
            {
                r = 244; g = 198; b = 72;
            }
            else if (have_flag(f_ptr->flags, FF_WATER))
            {
                r = 46; g = 108; b = 186;
            }
            else if (have_flag(f_ptr->flags, FF_LAVA))
            {
                r = 216; g = 88; b = 42;
            }
            else if (have_flag(f_ptr->flags, FF_WALL))
            {
                r = in_los ? 118 : 84;
                g = in_los ? 134 : 98;
                b = in_los ? 164 : 122;
            }
            else
            {
                r = in_los ? 52 : 32;
                g = in_los ? 62 : 40;
                b = in_los ? 82 : 54;
            }

            px0 = ox + (cx * map_w) / cur_wid;
            px1 = ox + ((cx + 1) * map_w) / cur_wid;
            cell_r.x = px0;
            cell_r.y = py0;
            cell_r.w = MAX(1, px1 - px0);
            cell_r.h = ph;
            SDL_SetRenderDrawColor(sdl2.renderer, r, g, b, 255);
            SDL_RenderFillRect(sdl2.renderer, &cell_r);
        }
    }

    /* Live camera viewport rectangle */
    if (sdl2.tile_mode && sdl2_tiles_available() && sdl2.tile_vis_cols > 0 && sdl2.tile_vis_rows > 0)
    {
        SDL_Rect vr;
        vr.x = ox + (sdl2.tile_cam_x0 * map_w) / cur_wid;
        vr.y = oy + (sdl2.tile_cam_y0 * map_h) / cur_hgt;
        vr.w = MAX(4, (sdl2.tile_vis_cols * map_w) / cur_wid);
        vr.h = MAX(4, (sdl2.tile_vis_rows * map_h) / cur_hgt);
        SDL_SetRenderDrawBlendMode(sdl2.renderer, SDL_BLENDMODE_BLEND);
        SDL_SetRenderDrawColor(sdl2.renderer, 96, 192, 255, 195);
        SDL_RenderDrawRect(sdl2.renderer, &vr);
    }

    /* Player @ pulsing marker */
    if (in_bounds2(py, px))
    {
        SDL_Rect pr;
        now_ms = SDL_GetTicks();
        pr.x = ox + (px * map_w) / cur_wid - 1;
        pr.y = oy + (py * map_h) / cur_hgt - 1;
        pr.w = 3;
        pr.h = 3;
        if ((now_ms / 320) & 1)
            SDL_SetRenderDrawColor(sdl2.renderer, 255, 255, 255, 255);
        else
            SDL_SetRenderDrawColor(sdl2.renderer, 255, 214, 72, 255);
        SDL_RenderFillRect(sdl2.renderer, &pr);
    }
}

static void sdl2_build_action_hint(char *buf, size_t max_len)
{
    int mode = sdl2_vfx_opts.input_mode;
    bool on_stairs_up = FALSE;
    bool on_stairs_dn = FALSE;
    bool on_item = FALSE;
    bool on_shop = FALSE;
    bool targeting = (target_who != 0) ? TRUE : FALSE;

    if (character_dungeon && in_bounds2(py, px))
    {
        feature_type *f_ptr = &f_info[cave[py][px].feat];
        if (have_flag(f_ptr->flags, FF_LESS)) on_stairs_up = TRUE;
        if (have_flag(f_ptr->flags, FF_MORE)) on_stairs_dn = TRUE;
        if (have_flag(f_ptr->flags, FF_STORE) || have_flag(f_ptr->flags, FF_BLDG)) on_shop = TRUE;
        if (cave[py][px].o_idx) on_item = TRUE;
    }

    if (mode == INPUT_MODE_GAMEPAD)
    {
        if (targeting)
            strnfmt(buf, max_len, "[Pad] Stick:Aim  A:Fire/Confirm  B:Cancel  Y:Cycle  Start:Sheet");
        else if (on_stairs_up || on_stairs_dn)
            strnfmt(buf, max_len, "[Pad] A:Use Stairs  X:Explore  LB+X:Rest  Y:Evoke  RB+A:Inv  Back:F10");
        else if (on_item)
            strnfmt(buf, max_len, "[Pad] A:Pick Up  X:Explore  Y:Evoke  RB+A:Inv  RB+Y:Stash  Back:F10");
        else if (sprint_active())
            strnfmt(buf, max_len, "[Pad Sprint] Stick:Move  LB:Run  X:Explore  Y:Evoke  RB+A:Inv  RB+B:Swap  Back:F10");
        else
            strnfmt(buf, max_len, "[Pad] Stick:Move  LB:Run  X:Explore  LB+X:Rest  Y:Evoke  RB+A:Inv  RB+X:Atlas  Back:F10");
    }
    else if (mode == INPUT_MODE_TOUCH)
    {
        if (targeting)
            strnfmt(buf, max_len, "Touch: Tap tile to aim/fire  |  Enter:Confirm  Esc:Cancel");
        else if (on_stairs_up || on_stairs_dn)
            strnfmt(buf, max_len, "On Stairs: Tap Stairs (</>)  |  Explore  Rest  Inv  Evoke");
        else if (on_item)
            strnfmt(buf, max_len, "Item here: Tap Grab (g)  |  Explore  Rest  Inv  Evoke");
        else
            strnfmt(buf, max_len, "Touch: Compass Move  |  Tap Map Travel  |  Pinch Zoom  |  F10 Tiles");
    }
    else
    {
        if (targeting)
            strnfmt(buf, max_len, "Target: Arrows/Click Aim  Enter/t:Fire  *:Next  o:Free  Esc:Cancel");
        else if (on_stairs_up)
            strnfmt(buf, max_len, "Stairs Up: <:Ascend  |  ^O:Explore  R&:Rest  i:Inv  h:Evoke  Alt+M:Map  F10:Tiles");
        else if (on_stairs_dn)
            strnfmt(buf, max_len, "Stairs Down: >:Descend  |  ^O:Explore  R&:Rest  i:Inv  h:Evoke  Alt+M:Map  F10:Tiles");
        else if (on_shop)
            strnfmt(buf, max_len, "Entrance: >:Enter  |  ^O:Explore  i:Inv  |:Atlas  ^F:Stash  Alt+M:Map  F10:Tiles");
        else if (on_item)
            strnfmt(buf, max_len, "Item on floor: g:Grab  |  ^O:Explore  R&:Rest  i:Inv  h:Evoke  Alt+M:Map  F10:Tiles");
        else if (sprint_active())
            strnfmt(buf, max_len, "Sprint: ^O:Explore  R&:Rest  h:Evoke  i:Inv  K:Swap  ^S:Save  Alt+M:Map  Alt+A:Audio  F10:Tiles");
        else
            strnfmt(buf, max_len, "^O:Explore  R&:Rest  i:Inv  h:Evoke  |:Atlas  ^F:Stash  Alt+M:Map  Alt+A:Audio  F10:Tiles");
    }
}

static void sdl2_draw_action_hint_bar(void)
{
    char hint[256];
    int pad;

    if (!sdl2.docked_mode || sdl2.action_bar_rect.h <= 0 || !sdl2.chrome_font)
        return;

    SDL_SetRenderDrawBlendMode(sdl2.renderer, SDL_BLENDMODE_NONE);
    SDL_SetRenderDrawColor(sdl2.renderer, 16, 20, 29, 255);
    SDL_RenderFillRect(sdl2.renderer, &sdl2.action_bar_rect);
    SDL_SetRenderDrawColor(sdl2.renderer, 42, 51, 68, 255);
    SDL_RenderDrawLine(sdl2.renderer,
        sdl2.action_bar_rect.x, sdl2.action_bar_rect.y,
        sdl2.action_bar_rect.x + sdl2.action_bar_rect.w - 1, sdl2.action_bar_rect.y);

    sdl2_build_action_hint(hint, sizeof(hint));
    if (!sdl2.action_bar_tex || !streq(sdl2.cached_action_hint, hint))
    {
        SDL_Color hc = { 164, 184, 212, 255 };
        if (sdl2.action_bar_tex) SDL_DestroyTexture(sdl2.action_bar_tex);
        sdl2.action_bar_tex = sdl2_make_chrome_tex(hint, hc, &sdl2.action_bar_w, &sdl2.action_bar_h_tex);
        my_strcpy(sdl2.cached_action_hint, hint, sizeof(sdl2.cached_action_hint));
    }

    pad = MAX(8, (int)(9.0f * sdl2.scale + 0.5f));
    if (sdl2.action_bar_tex && sdl2.action_bar_rect.w > 2 * pad)
    {
        SDL_Rect src, dst;
        src.x = 0;
        src.y = 0;
        src.w = MIN(sdl2.action_bar_w, sdl2.action_bar_rect.w - 2 * pad);
        src.h = sdl2.action_bar_h_tex;
        dst.x = sdl2.action_bar_rect.x + pad;
        dst.y = sdl2.action_bar_rect.y + MAX(1, (sdl2.action_bar_rect.h - TTF_FontHeight(sdl2.chrome_font)) / 2);
        dst.w = src.w;
        dst.h = src.h;
        SDL_RenderCopy(sdl2.renderer, sdl2.action_bar_tex, &src, &dst);
    }
}

static void sdl2_present_all(void)
{
    int i;
    Uint32 now_ms;

    if (!sdl2.renderer || sdl2.in_reflow) return;

    now_ms = SDL_GetTicks();
    sdl2.last_present_ms = now_ms;
    sdl2_vfx_tick(now_ms);

    SDL_SetRenderTarget(sdl2.renderer, NULL);
    /* Deep charcoal backdrop */
    SDL_SetRenderDrawColor(sdl2.renderer, 11, 14, 20, 255);
    SDL_RenderClear(sdl2.renderer);

    if (sdl2.docked_mode && sdl2.compact_active)
    {
        sdl2_draw_pane(&sdl2.panes[0]);
        sdl2_draw_tile_map(&sdl2.panes[0]);
        sdl2_draw_ascii_windup_overlay(&sdl2.panes[0]);
        sdl2_draw_action_hint_bar();
    }
    else if (sdl2.docked_mode)
    {
        for (i = 0; i < SDL2_NUM_PANES; i++)
        {
            sdl2_draw_pane(&sdl2.panes[i]);
            if (i == 0)
            {
                sdl2_draw_tile_map(&sdl2.panes[0]);
                sdl2_draw_ascii_windup_overlay(&sdl2.panes[0]);
            }
        }

        sdl2_draw_minimap();

        /* Draw splitters / dividers */
        for (i = SPLIT_MAIN_V; i <= SPLIT_RIGHT_2; i++)
        {
            if (sdl2.drag_split == i)
                SDL_SetRenderDrawColor(sdl2.renderer, 96, 156, 232, 255);
            else if (sdl2.hover_split == i)
                SDL_SetRenderDrawColor(sdl2.renderer, 74, 124, 190, 255);
            else
                SDL_SetRenderDrawColor(sdl2.renderer, 42, 51, 68, 255);

            SDL_RenderFillRect(sdl2.renderer, &sdl2.split_rects[i]);
        }

        sdl2_draw_action_hint_bar();
    }
    else
    {
        /* Pre-dungeon centered framed stage for Term 0 */
        SDL_Rect border = sdl2.panes[0].frame_rect;

        sdl2_draw_pane(&sdl2.panes[0]);

        border.x -= 1;
        border.y -= 1;
        border.w += 2;
        border.h += 2;
        SDL_SetRenderDrawColor(sdl2.renderer, 52, 64, 86, 255);
        SDL_RenderDrawRect(sdl2.renderer, &border);
    }

    sdl2_draw_hover_tooltip();
    SDL_RenderPresent(sdl2.renderer);
}


/*** Layout Computation & Reflow ***/

static void sdl2_set_pane_rects(sdl2_pane *p, int x, int y, int w, int h)
{
    int hh = MIN(sdl2.header_h, MAX(0, h - sdl2.ch));

    p->frame_rect.x = x;
    p->frame_rect.y = y;
    p->frame_rect.w = MAX(1, w);
    p->frame_rect.h = MAX(1, h);

    p->header_rect.x = x;
    p->header_rect.y = y;
    p->header_rect.w = MAX(1, w);
    p->header_rect.h = hh;

    p->body_rect.x = x;
    p->body_rect.y = y + hh;
    p->body_rect.w = MAX(1, w);
    p->body_rect.h = MAX(1, h - hh);
}

static void sdl2_ensure_default_subwindows(void)
{
    if (sdl2.subwindows_inited) return;
    if (!character_dungeon) return;

    sdl2.subwindows_inited = TRUE;

    /* Populate live out-of-the-box workstation only if user has no custom subwindows */
    if (!window_flag[1] && !window_flag[2] && !window_flag[3] && !window_flag[4])
    {
        window_flag[1] = PW_MONSTER_LIST;
        window_flag[2] = PW_OBJECT_LIST;
        window_flag[3] = PW_EQUIP;
        window_flag[4] = PW_MESSAGE;
        p_ptr->window |= (PW_MONSTER_LIST | PW_OBJECT_LIST | PW_EQUIP | PW_MESSAGE);
    }
}

static void sdl2_reflow_layout(bool trigger_game_redraw)
{
    int ow = 0, oh = 0;
    int work_h;
    int action_h;
    int div = sdl2.divider_px;
    int i;
    term *old_term = Term;
    bool any_resized = FALSE;
    float logical_w;

    if (sdl2.in_reflow || !sdl2.renderer) return;
    sdl2.in_reflow = TRUE;

    /* Detach any pane texture before querying backbuffer size or recreating textures */
    SDL_SetRenderTarget(sdl2.renderer, NULL);
    if (!sdl2_get_output_size(&ow, &oh))
    {
        sdl2.in_reflow = FALSE;
        return;
    }

    logical_w = (sdl2.last_css_w > 0) ? (float)sdl2.last_css_w : ((float)ow / MAX(1.0f, sdl2.scale));
    sdl2.compact_active = (sdl2.compact_forced || logical_w <= 820.0f) ? TRUE : FALSE;

    action_h = sdl2.docked_mode ? MAX(22, (int)(22.0f * sdl2.scale + 0.5f)) : 0;
    work_h = MAX(1, oh - action_h);
    sdl2.action_bar_h = action_h;
    sdl2.action_bar_rect.x = 0;
    sdl2.action_bar_rect.y = work_h;
    sdl2.action_bar_rect.w = ow;
    sdl2.action_bar_rect.h = action_h;

    sdl2.minimap_rect.x = 0;
    sdl2.minimap_rect.y = 0;
    sdl2.minimap_rect.w = 0;
    sdl2.minimap_rect.h = 0;

    if (sdl2.docked_mode && sdl2.compact_active)
    {
        for (i = SPLIT_MAIN_V; i <= SPLIT_RIGHT_2; i++)
        {
            sdl2.split_rects[i].x = 0;
            sdl2.split_rects[i].y = 0;
            sdl2.split_rects[i].w = 0;
            sdl2.split_rects[i].h = 0;
        }
        sdl2_set_pane_rects(&sdl2.panes[0], 0, 0, ow, work_h);
        for (i = 1; i < SDL2_NUM_PANES; i++)
            sdl2_set_pane_rects(&sdl2.panes[i], 0, 0, 40 * sdl2.cw, sdl2.header_h + 12 * sdl2.ch);
    }
    else if (sdl2.docked_mode)
    {
        int min_left_w = MIN(ow - div - 16 * sdl2.cw, MAX(80 * sdl2.cw, ow / 2));
        int max_left_w = MAX(min_left_w, ow - div - 22 * sdl2.cw);
        int left_w = sdl2_clamp_int((int)(ow * sdl2.split_x + 0.5f), min_left_w, max_left_w);
        int right_x = left_w + div;
        int right_w = MAX(1, ow - right_x);

        int min_top_h = sdl2.header_h + 24 * sdl2.ch;
        int max_top_h = MAX(min_top_h, work_h - div - (sdl2.header_h + 4 * sdl2.ch));
        int top_h = sdl2_clamp_int((int)(work_h * sdl2.split_y + 0.5f), min_top_h, max_top_h);
        int bot_y = top_h + div;
        int bot_h = MAX(1, work_h - bot_y);

        int r_top_y = 0;
        int r_avail_h = work_h;
        int min_rh, r1_h, r2_y, r2_end, r2_h, r3_y, r3_h;

        if (sdl2_vfx_opts.minimap_enabled && work_h >= 340)
        {
            int mm_h = sdl2_clamp_int((int)(work_h * 0.22f + 0.5f), 110, 210);
            sdl2.minimap_rect.x = right_x;
            sdl2.minimap_rect.y = 0;
            sdl2.minimap_rect.w = right_w;
            sdl2.minimap_rect.h = mm_h;
            r_top_y = mm_h + div;
            r_avail_h = MAX(1, work_h - r_top_y);
        }

        min_rh = sdl2.header_h + 4 * sdl2.ch;
        r1_h = sdl2_clamp_int((int)(r_avail_h * sdl2.r_split1 + 0.5f), min_rh, MAX(min_rh, r_avail_h - 2 * div - 2 * min_rh));
        r2_y = r_top_y + r1_h + div;
        r2_end = sdl2_clamp_int(r_top_y + (int)(r_avail_h * sdl2.r_split2 + 0.5f), r2_y + min_rh, MAX(r2_y + min_rh, work_h - div - min_rh));
        r2_h = MAX(1, r2_end - r2_y);
        r3_y = r2_end + div;
        r3_h = MAX(1, work_h - r3_y);

        /* Record splitter rects for rendering and mouse hit-testing */
        sdl2.split_rects[SPLIT_MAIN_V].x = left_w;
        sdl2.split_rects[SPLIT_MAIN_V].y = 0;
        sdl2.split_rects[SPLIT_MAIN_V].w = div;
        sdl2.split_rects[SPLIT_MAIN_V].h = work_h;

        sdl2.split_rects[SPLIT_MAIN_H].x = 0;
        sdl2.split_rects[SPLIT_MAIN_H].y = top_h;
        sdl2.split_rects[SPLIT_MAIN_H].w = left_w;
        sdl2.split_rects[SPLIT_MAIN_H].h = div;

        sdl2.split_rects[SPLIT_RIGHT_1].x = right_x;
        sdl2.split_rects[SPLIT_RIGHT_1].y = r_top_y + r1_h;
        sdl2.split_rects[SPLIT_RIGHT_1].w = right_w;
        sdl2.split_rects[SPLIT_RIGHT_1].h = div;

        sdl2.split_rects[SPLIT_RIGHT_2].x = right_x;
        sdl2.split_rects[SPLIT_RIGHT_2].y = r2_end;
        sdl2.split_rects[SPLIT_RIGHT_2].w = right_w;
        sdl2.split_rects[SPLIT_RIGHT_2].h = div;

        sdl2_set_pane_rects(&sdl2.panes[0], 0, 0, left_w, top_h);
        sdl2_set_pane_rects(&sdl2.panes[1], right_x, r_top_y, right_w, r1_h);
        sdl2_set_pane_rects(&sdl2.panes[2], right_x, r2_y, right_w, r2_h);
        sdl2_set_pane_rects(&sdl2.panes[3], right_x, r3_y, right_w, r3_h);
        sdl2_set_pane_rects(&sdl2.panes[4], 0, bot_y, left_w, bot_h);
    }
    else
    {
        /* Pre-dungeon centered stage: generous centered frame for splash & birth */
        int full_cols = MAX(80, ow / sdl2.cw);
        int full_rows = MAX(24, (oh - sdl2.header_h) / sdl2.ch);
        int stage_cols = sdl2_clamp_int(full_cols, 80, 96);
        int stage_rows = sdl2_clamp_int(full_rows, 24, 42);
        int frame_w = MIN(ow, stage_cols * sdl2.cw);
        int frame_h = MIN(oh, stage_rows * sdl2.ch + sdl2.header_h);
        int fx = MAX(0, (ow - frame_w) / 2);
        int fy = MAX(0, (oh - frame_h) / 2);

        for (i = SPLIT_MAIN_V; i <= SPLIT_RIGHT_2; i++)
        {
            sdl2.split_rects[i].x = 0;
            sdl2.split_rects[i].y = 0;
            sdl2.split_rects[i].w = 0;
            sdl2.split_rects[i].h = 0;
        }

        sdl2_set_pane_rects(&sdl2.panes[0], fx, fy, frame_w, frame_h);
        /* Keep hidden panes valid with small textures so Term pointers stay live */
        for (i = 1; i < SDL2_NUM_PANES; i++)
            sdl2_set_pane_rects(&sdl2.panes[i], 0, 0, 40 * sdl2.cw, sdl2.header_h + 12 * sdl2.ch);
    }

    for (i = 0; i < SDL2_NUM_PANES; i++)
    {
        sdl2_pane *p = &sdl2.panes[i];
        int cols = sdl2_clamp_int(p->body_rect.w / sdl2.cw, (i == 0) ? 80 : 10, TERM_MAX_DIM);
        int rows = sdl2_clamp_int(p->body_rect.h / sdl2.ch, (i == 0) ? 24 : 3, TERM_MAX_DIM);

        if (!p->screen || cols != p->cols || rows != p->rows)
        {
            if (sdl2_create_pane_screen(p, cols, rows) && p->active)
            {
                Term_activate(&p->t);
                Term_resize(cols, rows);
                Term_redraw();
                any_resized = TRUE;
            }
        }
    }

    if (old_term) Term_activate(old_term);
    sdl2.in_reflow = FALSE;

    if (trigger_game_redraw && character_dungeon && any_resized)
    {
        do_cmd_redraw();
        p_ptr->window |= (PW_MONSTER_LIST | PW_OBJECT_LIST | PW_EQUIP | PW_INVEN | PW_MESSAGE);
        window_stuff();
    }

    sdl2_present_all();
}

static void sdl2_check_mode_transition(void)
{
    bool want_docked = character_dungeon ? TRUE : FALSE;

    if (want_docked)
        sdl2_ensure_default_subwindows();
    else
        sdl2.subwindows_inited = FALSE;

    if (want_docked != sdl2.docked_mode)
    {
        sdl2.docked_mode = want_docked;
        sdl2_reflow_layout(want_docked);
    }
}

static void sdl2_change_font_size(int new_pt)
{
    int i;
    term *old_term = Term;

    new_pt = sdl2_clamp_int(new_pt, SDL2_MIN_PT, SDL2_MAX_PT);
    if (new_pt == sdl2.logical_pt) return;

    sdl2.logical_pt = new_pt;
    if (!sdl2_load_fonts_and_atlas()) return;

    /* Force texture rebuild on all panes at the new cell pitch */
    for (i = 0; i < SDL2_NUM_PANES; i++)
    {
        if (sdl2.panes[i].screen)
        {
            SDL_DestroyTexture(sdl2.panes[i].screen);
            sdl2.panes[i].screen = NULL;
        }
    }

    sdl2_reflow_layout(TRUE);
    if (old_term) Term_activate(old_term);
    sdl2_save_layout();
}

static void sdl2_toggle_tiles(void)
{
    if (!sdl2_tiles_available())
    {
        if (!sdl2_tiles_init(sdl2.renderer))
            return;
    }

    sdl2_check_mode_transition();
    sdl2.tile_mode = !sdl2.tile_mode;
    sdl2.tile_mode_pref_set = TRUE;
    sdl2.cached_hint_tile = -1;
    sdl2.hover_visible = FALSE;
    sdl2_save_layout();
    sdl2_present_all();
}

static void sdl2_toggle_fullscreen(void)
{
    Uint32 flags = SDL_GetWindowFlags(sdl2.window);
    bool is_fs = (flags & (SDL_WINDOW_FULLSCREEN | SDL_WINDOW_FULLSCREEN_DESKTOP)) ? TRUE : FALSE;

    if (is_fs)
    {
        SDL_SetWindowFullscreen(sdl2.window, 0);
        sdl2.fullscreen = FALSE;
    }
    else
    {
        SDL_SetWindowFullscreen(sdl2.window, SDL_WINDOW_FULLSCREEN_DESKTOP);
        sdl2.fullscreen = TRUE;
    }
    sdl2_reflow_layout(TRUE);
    sdl2_save_layout();
}


/*** Mouse Splitter Dragging ***/

static int sdl2_hit_test_splitter(int mx_px, int my_px)
{
    int pad = MAX(5, (int)(5.0f * sdl2.scale + 0.5f));
    int i;

    if (!sdl2.docked_mode) return SPLIT_NONE;

    for (i = SPLIT_MAIN_V; i <= SPLIT_RIGHT_2; i++)
    {
        SDL_Rect r = sdl2.split_rects[i];
        if (r.w <= 0 || r.h <= 0) continue;
        if (mx_px >= r.x - pad && mx_px <= r.x + r.w + pad &&
            my_px >= r.y - pad && my_px <= r.y + r.h + pad)
        {
            return i;
        }
    }
    return SPLIT_NONE;
}

static void sdl2_update_cursor(int split_id)
{
    if (split_id == SPLIT_MAIN_V && sdl2.cur_we)
        SDL_SetCursor(sdl2.cur_we);
    else if ((split_id == SPLIT_MAIN_H || split_id == SPLIT_RIGHT_1 || split_id == SPLIT_RIGHT_2) && sdl2.cur_ns)
        SDL_SetCursor(sdl2.cur_ns);
    else if (sdl2.cur_arrow)
        SDL_SetCursor(sdl2.cur_arrow);
}

static void sdl2_apply_splitter_drag(int mx_px, int my_px)
{
    int ow = 0, oh = 0;

    if (sdl2.drag_split == SPLIT_NONE) return;
    if (!sdl2_get_output_size(&ow, &oh)) return;

    switch (sdl2.drag_split)
    {
    case SPLIT_MAIN_V:
        sdl2.split_x = sdl2_clamp_float((float)mx_px / (float)ow, 0.45f, 0.85f);
        break;
    case SPLIT_MAIN_H:
        sdl2.split_y = sdl2_clamp_float((float)my_px / (float)oh, 0.55f, 0.90f);
        break;
    case SPLIT_RIGHT_1:
        sdl2.r_split1 = sdl2_clamp_float((float)my_px / (float)oh, 0.15f, sdl2.r_split2 - 0.15f);
        break;
    case SPLIT_RIGHT_2:
        sdl2.r_split2 = sdl2_clamp_float((float)my_px / (float)oh, sdl2.r_split1 + 0.15f, 0.85f);
        break;
    }

    sdl2.layout_dirty = TRUE;
    sdl2_reflow_layout(TRUE);
}


/*** z-term Hooks ***/

static errr Term_text_sdl2(int x, int y, int n, byte a, cptr s)
{
    sdl2_pane *p = (sdl2_pane *)(Term->data);
    int i;

    if (!p || !p->screen || !sdl2.glyphs) return 0;

    sdl2_fill_cells(p, x, y, n, 1);
    SDL_SetTextureColorMod(sdl2.glyphs, angband_color_table[a][1],
        angband_color_table[a][2], angband_color_table[a][3]);

    for (i = 0; i < n && s[i]; i++)
    {
        int c = (byte)s[i];
        int idx = c - SDL2_GLYPH_FIRST;
        SDL_Rect src, dst;

        if (idx < 0 || idx >= SDL2_GLYPH_COUNT || c == ' ') continue;

        src.x = (idx % SDL2_ATLAS_COLS) * sdl2.cw;
        src.y = (idx / SDL2_ATLAS_COLS) * sdl2.ch;
        src.w = sdl2.cw;
        src.h = sdl2.ch;
        dst.x = (x + i) * sdl2.cw;
        dst.y = y * sdl2.ch;
        dst.w = sdl2.cw;
        dst.h = sdl2.ch;
        SDL_RenderCopy(sdl2.renderer, sdl2.glyphs, &src, &dst);
    }
    return 0;
}

static errr Term_wipe_sdl2(int x, int y, int n)
{
    sdl2_pane *p = (sdl2_pane *)(Term->data);
    if (!p) return 0;
    sdl2_fill_cells(p, x, y, n, 1);
    return 0;
}

static errr sdl2_draw_cursor(int x, int y, int w)
{
    sdl2_pane *p = (sdl2_pane *)(Term->data);
    SDL_Rect r;

    if (!p || !p->screen) return 0;
    r.x = x * sdl2.cw;
    r.y = y * sdl2.ch;
    r.w = w * sdl2.cw;
    r.h = sdl2.ch;

    SDL_SetRenderTarget(sdl2.renderer, p->screen);
    SDL_SetRenderDrawColor(sdl2.renderer,
        angband_color_table[TERM_YELLOW][1],
        angband_color_table[TERM_YELLOW][2],
        angband_color_table[TERM_YELLOW][3], 255);
    SDL_RenderDrawRect(sdl2.renderer, &r);
    return 0;
}

static errr Term_curs_sdl2(int x, int y)
{
    return sdl2_draw_cursor(x, y, 1);
}

static errr Term_bigcurs_sdl2(int x, int y)
{
    return sdl2_draw_cursor(x, y, 2);
}

static void sdl2_dismiss_hover(void)
{
    sdl2.hover_dismissed = TRUE;
    if (sdl2.hover_visible)
    {
        sdl2.hover_visible = FALSE;
        sdl2_present_all();
    }
}

static void sdl2_poll_hover_dwell(void)
{
    if (!sdl2.hover_in_map || sdl2.hover_visible || sdl2.hover_dismissed || sdl2.in_inspect)
        return;
    if (!inkey_flag || !map_viewport_active())
        return;

    if ((SDL_GetTicks() - sdl2.hover_since_ms) >= 150u)
    {
        if (ui_hover_inspect_cave(sdl2.hover_cy, sdl2.hover_cx, &sdl2.hover_tip) &&
            sdl2.hover_tip.line_count > 0)
        {
            sdl2.hover_visible = TRUE;
            sdl2_present_all();
        }
        else
        {
            sdl2.hover_dismissed = TRUE;
        }
    }
}

#ifdef __EMSCRIPTEN__
static int web_kd_synth_ch = 0;
static Uint32 web_kd_synth_ms = 0;
#endif

static void sdl2_handle_keydown(const SDL_KeyboardEvent *key)
{
    SDL_Keycode sym = key->keysym.sym;
    Uint16 mod = key->keysym.mod;
    bool ctrl = (mod & KMOD_CTRL) ? TRUE : FALSE;
    bool numlock = (mod & KMOD_NUM) ? TRUE : FALSE;
    int ch = 0;

    /* Auto-dismiss hover tooltip immediately on any keypress */
    sdl2_dismiss_hover();
    sdl2_vfx_opts.input_mode = INPUT_MODE_KEYBOARD;

    /* Global desktop workstation shortcuts */
    if (sym == SDLK_F10)
    {
        sdl2_toggle_tiles();
        return;
    }
    if (sym == SDLK_F11)
    {
        sdl2_toggle_fullscreen();
        return;
    }
    if ((mod & KMOD_ALT) && !ctrl)
    {
        if (sym == SDLK_m)
        {
            sdl2_vfx_opts.minimap_enabled = !sdl2_vfx_opts.minimap_enabled;
            sdl2_reflow_layout(TRUE);
            sdl2_save_layout();
            return;
        }
        if (sym == SDLK_a)
        {
            sdl2_vfx_opts.audio_enabled = !sdl2_vfx_opts.audio_enabled;
            sdl2_audio_set_enabled(sdl2_vfx_opts.audio_enabled);
            sdl2_present_all();
            sdl2_save_layout();
            return;
        }
        if (sym == SDLK_j)
        {
            bool any_on = (sdl2_vfx_opts.vfx_enabled || sdl2_vfx_opts.depth_25d ||
                           sdl2_vfx_opts.idle_motion || sdl2_vfx_opts.low_hp_vignette) ? TRUE : FALSE;
            bool next = any_on ? FALSE : TRUE;
            sdl2_vfx_opts.vfx_enabled = next;
            sdl2_vfx_opts.depth_25d = next;
            sdl2_vfx_opts.idle_motion = next;
            sdl2_vfx_opts.low_hp_vignette = next;
            sdl2_vfx_reset();
            sdl2_present_all();
            sdl2_save_layout();
#ifdef __EMSCRIPTEN__
            EM_ASM({
                if (typeof window !== 'undefined' && typeof window.crawlbandSetJuice === 'function') {
                    window.crawlbandSetJuice($0 ? true : false);
                }
            }, next ? 1 : 0);
#endif
            return;
        }
        if (sym == SDLK_v)
        {
            sdl2_vfx_opts.vfx_enabled = !sdl2_vfx_opts.vfx_enabled;
            sdl2_present_all();
            sdl2_save_layout();
            return;
        }
        if (sym == SDLK_2)
        {
            sdl2_vfx_opts.depth_25d = !sdl2_vfx_opts.depth_25d;
            sdl2_present_all();
            sdl2_save_layout();
            return;
        }
    }
    if (ctrl)
    {
        if (sym == SDLK_EQUALS || sym == SDLK_PLUS || sym == SDLK_KP_PLUS)
        {
            sdl2_change_font_size(sdl2.logical_pt + 1);
            return;
        }
        if (sym == SDLK_MINUS || sym == SDLK_KP_MINUS)
        {
            sdl2_change_font_size(sdl2.logical_pt - 1);
            return;
        }
        if (sym == SDLK_0 || sym == SDLK_KP_0)
        {
            sdl2_change_font_size(sdl2.default_pt);
            return;
        }
    }

    switch (sym)
    {
    case SDLK_RETURN: case SDLK_KP_ENTER: ch = '\r'; break;
    case SDLK_ESCAPE:    ch = ESCAPE; break;
    case SDLK_BACKSPACE: ch = '\b'; break;
    case SDLK_TAB:       ch = '\t'; break;
    case SDLK_DELETE:    ch = 0x7F; break;
#ifdef __EMSCRIPTEN__
    /* Browser play.js calls preventDefault() on keydown for Space, /, and '
     * to block page scroll and quick-find, which suppresses DOM keypress
     * (SDL_TEXTINPUT). Synthesize them here with same-tick dedup below. */
    case SDLK_SPACE:
        if (!ctrl && !(mod & (KMOD_ALT | KMOD_GUI)))
        {
            ch = ' ';
            web_kd_synth_ch = ch;
            web_kd_synth_ms = SDL_GetTicks();
        }
        break;
    case SDLK_SLASH:
        if (!ctrl && !(mod & (KMOD_ALT | KMOD_GUI | KMOD_SHIFT)))
        {
            ch = '/';
            web_kd_synth_ch = ch;
            web_kd_synth_ms = SDL_GetTicks();
        }
        break;
    case SDLK_QUOTE:
        if (!ctrl && !(mod & (KMOD_ALT | KMOD_GUI | KMOD_SHIFT)))
        {
            ch = '\'';
            web_kd_synth_ch = ch;
            web_kd_synth_ms = SDL_GetTicks();
        }
        break;
#endif

    case SDLK_UP:       ch = '8'; break;
    case SDLK_DOWN:     ch = '2'; break;
    case SDLK_LEFT:     ch = '4'; break;
    case SDLK_RIGHT:    ch = '6'; break;
    case SDLK_HOME:     ch = '7'; break;
    case SDLK_END:      ch = '1'; break;
    case SDLK_PAGEUP:   ch = '9'; break;
    case SDLK_PAGEDOWN: ch = '3'; break;

    case SDLK_KP_1: if (!numlock) ch = '1'; break;
    case SDLK_KP_2: if (!numlock) ch = '2'; break;
    case SDLK_KP_3: if (!numlock) ch = '3'; break;
    case SDLK_KP_4: if (!numlock) ch = '4'; break;
    case SDLK_KP_5: if (!numlock) ch = '5'; break;
    case SDLK_KP_6: if (!numlock) ch = '6'; break;
    case SDLK_KP_7: if (!numlock) ch = '7'; break;
    case SDLK_KP_8: if (!numlock) ch = '8'; break;
    case SDLK_KP_9: if (!numlock) ch = '9'; break;
    case SDLK_KP_0: if (!numlock) ch = '0'; break;

    default:
        if (ctrl && sym >= SDLK_a && sym <= SDLK_z)
            ch = KTRL((int)sym);
        break;
    }

    if (ch) Term_keypress(ch);
}

/*** Native SDL_GameController Support (Steam Deck / Linux / Win / macOS) ***/

static void sdl2_open_first_pad(void)
{
    int i, count;

    if (sdl2.pad) return;
    count = SDL_NumJoysticks();
    for (i = 0; i < count; i++)
    {
        if (SDL_IsGameController(i))
        {
            SDL_GameController *c = SDL_GameControllerOpen(i);
            if (c)
            {
                SDL_Joystick *j = SDL_GameControllerGetJoystick(c);
                sdl2.pad = c;
                sdl2.pad_id = j ? SDL_JoystickInstanceID(j) : -1;
                break;
            }
        }
    }
}

static void sdl2_pad_emit_move(int dir_ch)
{
    if (!dir_ch) return;
    if (sdl2.pad_lb_held && inkey_flag)
        Term_keypress('.');
    Term_keypress(dir_ch);
}

static int sdl2_pad_compute_dir(void)
{
    int dx = 0, dy = 0;

    if (sdl2.pad)
    {
        if (SDL_GameControllerGetButton(sdl2.pad, SDL_CONTROLLER_BUTTON_DPAD_LEFT))  dx -= 1;
        if (SDL_GameControllerGetButton(sdl2.pad, SDL_CONTROLLER_BUTTON_DPAD_RIGHT)) dx += 1;
        if (SDL_GameControllerGetButton(sdl2.pad, SDL_CONTROLLER_BUTTON_DPAD_UP))    dy -= 1;
        if (SDL_GameControllerGetButton(sdl2.pad, SDL_CONTROLLER_BUTTON_DPAD_DOWN))  dy += 1;
    }

    if (dx == 0 && dy == 0)
    {
        const int dz = 11000;
        int ax = sdl2.pad_lx;
        int ay = sdl2.pad_ly;
        int absx = ax < 0 ? -ax : ax;
        int absy = ay < 0 ? -ay : ay;

        if (absx > dz || absy > dz)
        {
            if (ax < -dz && absx * 2 >= absy) dx = -1;
            else if (ax > dz && absx * 2 >= absy) dx = 1;
            if (ay < -dz && absy * 2 >= absx) dy = -1;
            else if (ay > dz && absy * 2 >= absx) dy = 1;
        }
    }

    if (dx == -1 && dy == -1) return '7';
    if (dx ==  0 && dy == -1) return '8';
    if (dx ==  1 && dy == -1) return '9';
    if (dx == -1 && dy ==  0) return '4';
    if (dx ==  1 && dy ==  0) return '6';
    if (dx == -1 && dy ==  1) return '1';
    if (dx ==  0 && dy ==  1) return '2';
    if (dx ==  1 && dy ==  1) return '3';
    return 0;
}

static void sdl2_pad_update_move(void)
{
    int dir = sdl2_pad_compute_dir();

    if (dir != sdl2.pad_move_dir)
    {
        sdl2.pad_move_dir = dir;
        if (dir)
        {
            sdl2_vfx_opts.input_mode = INPUT_MODE_GAMEPAD;
            sdl2_pad_emit_move(dir);
            sdl2.pad_next_repeat_ms = SDL_GetTicks() + 220;
        }
    }
}

static void sdl2_poll_gamepad_repeat(void)
{
    Uint32 now;

    if (!sdl2.pad || !sdl2.pad_move_dir) return;
    now = SDL_GetTicks();
    if (now >= sdl2.pad_next_repeat_ms)
    {
        sdl2_pad_emit_move(sdl2.pad_move_dir);
        sdl2.pad_next_repeat_ms = now + 95;
    }
}

static void sdl2_handle_controller_button(Uint8 btn, bool pressed)
{
    if (pressed)
    {
        sdl2_dismiss_hover();
        sdl2_vfx_opts.input_mode = INPUT_MODE_GAMEPAD;
    }

    if (btn == SDL_CONTROLLER_BUTTON_LEFTSHOULDER)
    {
        sdl2.pad_lb_held = pressed;
        return;
    }
    if (btn == SDL_CONTROLLER_BUTTON_RIGHTSHOULDER)
    {
        sdl2.pad_rb_held = pressed;
        return;
    }
    if (btn == SDL_CONTROLLER_BUTTON_DPAD_UP ||
        btn == SDL_CONTROLLER_BUTTON_DPAD_DOWN ||
        btn == SDL_CONTROLLER_BUTTON_DPAD_LEFT ||
        btn == SDL_CONTROLLER_BUTTON_DPAD_RIGHT)
    {
        sdl2_pad_update_move();
        return;
    }

    if (!pressed) return;

    switch (btn)
    {
    case SDL_CONTROLLER_BUTTON_A:
        if (!inkey_flag)
            Term_keypress('\r');
        else if (sdl2.pad_rb_held)
            Term_keypress('i');
        else if (character_dungeon && in_bounds2(py, px))
        {
            feature_type *f_ptr = &f_info[cave[py][px].feat];
            if (have_flag(f_ptr->flags, FF_LESS))
                Term_keypress('<');
            else if (have_flag(f_ptr->flags, FF_MORE) ||
                     have_flag(f_ptr->flags, FF_STORE) ||
                     have_flag(f_ptr->flags, FF_BLDG))
                Term_keypress('>');
            else if (cave[py][px].o_idx)
                Term_keypress('g');
            else
                Term_keypress('\r');
        }
        else
            Term_keypress('\r');
        break;

    case SDL_CONTROLLER_BUTTON_B:
        if (sdl2.pad_rb_held && inkey_flag)
            Term_keypress('K');
        else
            Term_keypress(ESCAPE);
        break;

    case SDL_CONTROLLER_BUTTON_X:
        if (!inkey_flag)
            Term_keypress(' ');
        else if (sdl2.pad_rb_held)
            Term_keypress('|');
        else if (sdl2.pad_lb_held)
        {
            Term_keypress('R');
            Term_keypress('&');
            Term_keypress('\r');
        }
        else
            Term_keypress(KTRL('O'));
        break;

    case SDL_CONTROLLER_BUTTON_Y:
        if (!inkey_flag)
            Term_keypress('\t');
        else if (sdl2.pad_rb_held)
            Term_keypress(KTRL('F'));
        else
            Term_keypress('h');
        break;

    case SDL_CONTROLLER_BUTTON_BACK:
        sdl2_toggle_tiles();
        break;

    case SDL_CONTROLLER_BUTTON_START:
        if (inkey_flag)
            Term_keypress('C');
        else
            Term_keypress('\r');
        break;

    default:
        break;
    }
}

static void sdl2_handle_controller_axis(Uint8 axis, Sint16 val)
{
    if (axis == SDL_CONTROLLER_AXIS_LEFTX)
    {
        sdl2.pad_lx = val;
        sdl2_pad_update_move();
    }
    else if (axis == SDL_CONTROLLER_AXIS_LEFTY)
    {
        sdl2.pad_ly = val;
        sdl2_pad_update_move();
    }
    else if (axis == SDL_CONTROLLER_AXIS_RIGHTX || axis == SDL_CONTROLLER_AXIS_RIGHTY)
    {
        int ax, ay;
        if (axis == SDL_CONTROLLER_AXIS_RIGHTX) sdl2.pad_rx = val;
        else sdl2.pad_ry = val;
        ax = sdl2.pad_rx < 0 ? -sdl2.pad_rx : sdl2.pad_rx;
        ay = sdl2.pad_ry < 0 ? -sdl2.pad_ry : sdl2.pad_ry;
        if (ax > 16000 || ay > 16000)
        {
            if (!sdl2.pad_rstick_triggered)
            {
                sdl2.pad_rstick_triggered = TRUE;
                sdl2_vfx_opts.input_mode = INPUT_MODE_GAMEPAD;
                if (inkey_flag) Term_keypress('*');
            }
        }
        else if (ax < 8000 && ay < 8000)
        {
            sdl2.pad_rstick_triggered = FALSE;
        }
    }
}

static void sdl2_handle_event(const SDL_Event *ev)
{
    switch (ev->type)
    {
    case SDL_QUIT:
        if (!character_generated)
        {
            sdl2_save_layout();
            quit(NULL);
        }
        else if (inkey_flag)
        {
            sdl2_save_layout();
            do_cmd_save_game(FALSE);
            quit(NULL);
        }
        else
        {
            Term_xtra(TERM_XTRA_NOISE, 0);
        }
        break;

    case SDL_TEXTINPUT:
    {
        cptr s = ev->text.text;
        sdl2_dismiss_hover();
        if (SDL_GetModState() & KMOD_CTRL) break;
        for (; *s; s++)
        {
            byte c = (byte)*s;
#ifdef __EMSCRIPTEN__
            if (web_kd_synth_ch && c == (byte)web_kd_synth_ch &&
                (SDL_GetTicks() - web_kd_synth_ms) < 50)
            {
                web_kd_synth_ch = 0;
                continue;
            }
#endif
            if (c >= 32 && c < 127) Term_keypress(c);
        }
        break;
    }

    case SDL_KEYDOWN:
        sdl2_handle_keydown(&ev->key);
        break;

    case SDL_MOUSEMOTION:
    {
        int mx = (int)(ev->motion.x * sdl2.scale + 0.5f);
        int my = (int)(ev->motion.y * sdl2.scale + 0.5f);

        if (cb_options_ui_active)
        {
            static int last_opt_row = -1;
            int col = 0, row = 0;
            if (sdl2_pixel_to_term0(mx, my, &col, &row) && row != last_opt_row)
            {
                last_opt_row = row;
                cb_options_push_mouse(col, row, 0, TRUE);
                Term_keypress(CB_OPT_MOUSE_KEY);
            }
            break;
        }

        if (sdl2.drag_split != SPLIT_NONE)
        {
            sdl2_apply_splitter_drag(mx, my);
        }
        else
        {
            int hit = sdl2_hit_test_splitter(mx, my);
            bool need_present = FALSE;

            if (hit != sdl2.hover_split)
            {
                sdl2.hover_split = hit;
                sdl2_update_cursor(hit);
                need_present = TRUE;
            }

            if (hit == SPLIT_NONE && inkey_flag && map_viewport_active() && !sdl2.in_inspect)
            {
                int cy = 0, cx = 0;
                if (sdl2_pixel_to_cave(mx, my, &cy, &cx))
                {
                    sdl2.hover_mx = mx;
                    sdl2.hover_my = my;
                    if (!sdl2.hover_in_map || cx != sdl2.hover_cx || cy != sdl2.hover_cy)
                    {
                        sdl2.hover_in_map = TRUE;
                        sdl2.hover_cx = cx;
                        sdl2.hover_cy = cy;
                        sdl2.hover_since_ms = SDL_GetTicks();
                        sdl2.hover_dismissed = FALSE;
                        sdl2.hover_visible = FALSE;
                        need_present = TRUE;
                    }
                }
                else if (sdl2.hover_in_map)
                {
                    sdl2.hover_in_map = FALSE;
                    sdl2.hover_visible = FALSE;
                    need_present = TRUE;
                }
            }
            else if (sdl2.hover_in_map)
            {
                sdl2.hover_in_map = FALSE;
                sdl2.hover_visible = FALSE;
                need_present = TRUE;
            }

            if (need_present) sdl2_present_all();
        }
        break;
    }

    case SDL_MOUSEBUTTONDOWN:
    {
        int mx = (int)(ev->button.x * sdl2.scale + 0.5f);
        int my = (int)(ev->button.y * sdl2.scale + 0.5f);

        if (cb_options_ui_active)
        {
            int col = 0, row = 0;
            if (sdl2_pixel_to_term0(mx, my, &col, &row))
            {
                int btn = (ev->button.button == SDL_BUTTON_LEFT) ? 1 :
                          (ev->button.button == SDL_BUTTON_RIGHT) ? 3 : 0;
                if (btn != 0)
                {
                    cb_options_push_mouse(col, row, btn, FALSE);
                    Term_keypress(CB_OPT_MOUSE_KEY);
                }
            }
            break;
        }

        if (ev->button.button == SDL_BUTTON_LEFT)
        {
            int hit = sdl2_hit_test_splitter(mx, my);

            if (hit != SPLIT_NONE)
            {
                sdl2_dismiss_hover();
                sdl2.drag_split = hit;
                sdl2.hover_split = hit;
                sdl2_update_cursor(hit);
                sdl2_present_all();
                break;
            }

            /* Click-to-Move (adjacent) or Click-to-Travel (distant known/visible tile) */
            sdl2_dismiss_hover();
            if (inkey_flag && !sdl2.in_inspect && map_viewport_active())
            {
                int cy = 0, cx = 0;
                if (sdl2_pixel_to_cave(mx, my, &cy, &cx))
                {
                    int dx = cx - px;
                    int dy = cy - py;

                    if (dx == 0 && dy == 0)
                    {
                        /* Ignore accidental self-click */
                    }
                    else if (dx >= -1 && dx <= 1 && dy >= -1 && dy <= 1)
                    {
                        static const char dir_tbl[3][3] =
                        {
                            { '7', '8', '9' },
                            { '4', '5', '6' },
                            { '1', '2', '3' }
                        };
                        Term_keypress(dir_tbl[dy + 1][dx + 1]);
                    }
                    else if (cave[cy][cx].info & (CAVE_MARK | CAVE_VIEW | CAVE_LITE | CAVE_MNLT))
                    {
                        travel_begin(TRAVEL_MODE_NORMAL, cx, cy);
                        if (travel.run > 0)
                            Term_keypress(ESCAPE);
                    }
                }
            }
        }
        else if (ev->button.button == SDL_BUTTON_RIGHT)
        {
            /* Right-click full inspect (monster recall or floor item inspect) */
            sdl2_dismiss_hover();
            if (inkey_flag && !sdl2.in_inspect && map_viewport_active())
            {
                int cy = 0, cx = 0;
                if (sdl2_pixel_to_cave(mx, my, &cy, &cx))
                {
                    bool saved_inkey_flag = inkey_flag;
                    term *saved_term = Term;

                    inkey_flag = FALSE;
                    sdl2.in_inspect = TRUE;
                    Term_activate(angband_term[0]);
                    (void)ui_inspect_cave_tile(cy, cx);
                    Term_activate(saved_term ? saved_term : angband_term[0]);
                    inkey_flag = saved_inkey_flag;
                    sdl2.in_inspect = FALSE;
                    sdl2_present_all();
                }
            }
        }
        break;
    }

    case SDL_MOUSEBUTTONUP:
        if (ev->button.button == SDL_BUTTON_LEFT && sdl2.drag_split != SPLIT_NONE)
        {
            sdl2.drag_split = SPLIT_NONE;
            sdl2_update_cursor(sdl2.hover_split);
            if (sdl2.layout_dirty) sdl2_save_layout();
            sdl2_present_all();
        }
        break;

    case SDL_MOUSEWHEEL:
    {
        int dy = ev->wheel.y;
        Uint16 mod = SDL_GetModState();

        if (ev->wheel.direction == SDL_MOUSEWHEEL_FLIPPED)
            dy = -dy;
        if (dy == 0) break;

        if (mod & KMOD_CTRL)
        {
            sdl2_change_font_size(sdl2.logical_pt + ((dy > 0) ? 1 : -1));
        }
        else if (character_icky > 0 || cb_options_ui_active)
        {
            /* Scroll overlays/menus/docs (z-doc, help, stash search, world atlas)
             * cleanly without ever moving the player on the dungeon map. */
            if (mod & KMOD_SHIFT)
            {
                Term_keypress((dy > 0) ? '-' : ' ');
            }
            else
            {
                int steps = 3;
                int ch = (dy > 0) ? '8' : '2';
                int k;
                for (k = 0; k < steps; k++)
                    Term_keypress(ch);
            }
        }
        break;
    }

    case SDL_WINDOWEVENT:
        switch (ev->window.event)
        {
        case SDL_WINDOWEVENT_SIZE_CHANGED:
        case SDL_WINDOWEVENT_RESIZED:
        case SDL_WINDOWEVENT_MAXIMIZED:
        case SDL_WINDOWEVENT_RESTORED:
        {
            int ww = 0, wh = 0, ow = 0, oh = 0;
            float new_scale;

            SDL_GetWindowSize(sdl2.window, &ww, &wh);
            if (!sdl2_get_output_size(&ow, &oh) || ww <= 0) ow = ww;
            new_scale = (ww > 0 && ow > 0) ? (float)ow / (float)ww : 1.0f;
            if (new_scale < 1.0f) new_scale = 1.0f;

            /* Rebuild crisp glyph atlas if moved across displays with different DPI */
            if (new_scale - sdl2.scale > 0.05f || sdl2.scale - new_scale > 0.05f)
            {
                int i;
                sdl2_load_fonts_and_atlas();
                for (i = 0; i < SDL2_NUM_PANES; i++)
                {
                    if (sdl2.panes[i].screen)
                    {
                        SDL_DestroyTexture(sdl2.panes[i].screen);
                        sdl2.panes[i].screen = NULL;
                    }
                }
            }

            sdl2_reflow_layout(TRUE);
            sdl2.layout_dirty = TRUE;
            break;
        }
        case SDL_WINDOWEVENT_EXPOSED:
            sdl2_present_all();
            break;
        }
        break;

    case SDL_CONTROLLERDEVICEADDED:
        sdl2_open_first_pad();
        break;

    case SDL_CONTROLLERDEVICEREMOVED:
        if (sdl2.pad && ev->cdevice.which == sdl2.pad_id)
        {
            SDL_GameControllerClose(sdl2.pad);
            sdl2.pad = NULL;
            sdl2.pad_id = -1;
            sdl2.pad_move_dir = 0;
            sdl2.pad_lb_held = FALSE;
            sdl2.pad_rb_held = FALSE;
            sdl2_open_first_pad();
        }
        break;

    case SDL_CONTROLLERBUTTONDOWN:
        sdl2_handle_controller_button(ev->cbutton.button, TRUE);
        break;

    case SDL_CONTROLLERBUTTONUP:
        sdl2_handle_controller_button(ev->cbutton.button, FALSE);
        break;

    case SDL_CONTROLLERAXISMOTION:
        sdl2_handle_controller_axis(ev->caxis.axis, ev->caxis.value);
        break;

    case SDL_RENDER_TARGETS_RESET:
    case SDL_RENDER_DEVICE_RESET:
    {
        int i;
        term *old_term = Term;

        sdl2_load_fonts_and_atlas();
        (void)sdl2_tiles_init(sdl2.renderer);
        for (i = 0; i < SDL2_NUM_PANES; i++)
        {
            if (sdl2.panes[i].screen)
            {
                SDL_DestroyTexture(sdl2.panes[i].screen);
                sdl2.panes[i].screen = NULL;
            }
        }
        sdl2_reflow_layout(TRUE);
        if (old_term) Term_activate(old_term);
        break;
    }
    }
}

#ifdef __EMSCRIPTEN__
#define WEB_KEYQ_CAP 64
static int web_tiles_avail = 0;
static int web_pending_toggle_tiles = 0;
static int web_pending_resize = 0;
static int web_pending_resize_w = 0;
static int web_pending_resize_h = 0;
static float web_pending_resize_dpr = 1.0f;
static int web_key_q[WEB_KEYQ_CAP];
static int web_key_head = 0;
static int web_key_tail = 0;
static int web_pending_vfx_dirty = 0;
static int web_pending_vfx_en = 1;
static int web_pending_depth25d = 1;
static int web_pending_idle = 1;
static int web_pending_minimap = 0;
static int web_pending_audio_dirty = 0;
static int web_pending_audio_en = 0;
static int web_pending_audio_vol = 35;
static int web_pending_compact_dirty = 0;
static int web_pending_compact_val = 0;
static int web_pending_input_mode_dirty = 0;
static int web_pending_input_mode_val = 0;

static void sdl2_process_web_pending(void)
{
    bool need_reflow = FALSE;
    bool need_present = FALSE;
    bool need_save = FALSE;

    if (web_pending_compact_dirty)
    {
        bool c = web_pending_compact_val ? TRUE : FALSE;
        web_pending_compact_dirty = 0;
        if (sdl2.compact_forced != c)
        {
            sdl2.compact_forced = c;
            need_reflow = TRUE;
        }
    }
    if (web_pending_vfx_dirty)
    {
        bool old_mm = sdl2_vfx_opts.minimap_enabled;
        web_pending_vfx_dirty = 0;
        sdl2_vfx_opts.vfx_enabled = web_pending_vfx_en ? TRUE : FALSE;
        sdl2_vfx_opts.depth_25d = web_pending_depth25d ? TRUE : FALSE;
        sdl2_vfx_opts.idle_motion = web_pending_idle ? TRUE : FALSE;
        sdl2_vfx_opts.low_hp_vignette = web_pending_vfx_en ? TRUE : FALSE;
        sdl2_vfx_opts.minimap_enabled = web_pending_minimap ? TRUE : FALSE;
        if (!sdl2_vfx_opts.vfx_enabled)
            sdl2_vfx_reset();
        if (old_mm != sdl2_vfx_opts.minimap_enabled) need_reflow = TRUE;
        need_present = TRUE;
        need_save = TRUE;
    }
    if (web_pending_audio_dirty)
    {
        web_pending_audio_dirty = 0;
        sdl2_vfx_opts.audio_enabled = web_pending_audio_en ? TRUE : FALSE;
        sdl2_vfx_opts.audio_volume = sdl2_clamp_int(web_pending_audio_vol, 0, 100);
        sdl2_audio_set_volume(sdl2_vfx_opts.audio_volume);
        sdl2_audio_set_enabled(sdl2_vfx_opts.audio_enabled);
        need_save = TRUE;
    }
    if (web_pending_input_mode_dirty)
    {
        int m = sdl2_clamp_int(web_pending_input_mode_val, INPUT_MODE_KEYBOARD, INPUT_MODE_TOUCH);
        web_pending_input_mode_dirty = 0;
        if (sdl2_vfx_opts.input_mode != m)
        {
            sdl2_vfx_opts.input_mode = m;
            need_present = TRUE;
        }
    }
    if (web_pending_resize)
    {
        int cw, ch;
        int css_w = web_pending_resize_w;
        int css_h = web_pending_resize_h;
        (void)web_pending_resize_dpr;
        web_pending_resize = 0;
        sdl2.last_css_w = css_w;
        if (sdl2.window && sdl2.renderer)
        {
            int ww = 0, wh = 0, ow = 0, oh = 0;
            float new_scale = sdl2.scale;
            /* Pass CSS logical pixels to SDL_SetWindowSize; SDL_WINDOW_ALLOW_HIGHDPI
             * scales the backing canvas by devicePixelRatio once cleanly. */
            cw = sdl2_clamp_int(css_w, 320, 3840);
            ch = sdl2_clamp_int(css_h, 240, 2160);
            if (cw != sdl2.win_w || ch != sdl2.win_h)
            {
                sdl2.win_w = cw;
                sdl2.win_h = ch;
                SDL_SetWindowSize(sdl2.window, cw, ch);
                need_reflow = TRUE;
            }
            SDL_GetWindowSize(sdl2.window, &ww, &wh);
            if (sdl2_get_output_size(&ow, &oh) && ww > 0 && ow > 0)
            {
                new_scale = (float)ow / (float)ww;
                if (new_scale < 1.0f) new_scale = 1.0f;
            }
            if ((new_scale - sdl2.scale > 0.02f) || (sdl2.scale - new_scale > 0.02f))
            {
                sdl2_load_fonts_and_atlas();
                need_reflow = TRUE;
            }
        }
    }
    if (need_reflow)
        sdl2_reflow_layout(TRUE);
    else if (need_present)
        sdl2_present_all();
    if (need_save)
        sdl2_save_layout();

    if (web_pending_toggle_tiles)
    {
        web_pending_toggle_tiles = 0;
        if (sdl2.renderer)
            sdl2_toggle_tiles();
    }

    while (web_key_tail != web_key_head)
    {
        int ch = web_key_q[web_key_tail];
        web_key_tail = (web_key_tail + 1) % WEB_KEYQ_CAP;
        if (ch > 0 && ch < 128)
            Term_keypress((char)ch);
    }
}
#endif

static void sdl2_maybe_present_anim(void)
{
    bool vfx_active;
    Uint32 now_ms;
    Uint32 interval;

    if (!sdl2.docked_mode || !sdl2.tile_mode || !sdl2_tiles_available())
        return;

    now_ms = SDL_GetTicks();
    vfx_active = (sdl2_vfx_is_active() || sdl2_tiles_has_active_fade(now_ms)) ? TRUE : FALSE;
    if (!vfx_active && !sdl2_vfx_opts.idle_motion)
        return;

    interval = vfx_active ? 16 : 33;
    if (now_ms - sdl2.last_present_ms >= interval)
        sdl2_present_all();
}

static errr sdl2_check_event(bool wait)
{
    SDL_Event ev;

#ifdef __EMSCRIPTEN__
    sdl2_process_web_pending();
#endif
    sdl2_check_mode_transition();
    signals_handle_pending();
    sdl2_poll_gamepad_repeat();

    if (wait)
    {
        for (;;)
        {
#ifdef __EMSCRIPTEN__
            sdl2_process_web_pending();
            if (SDL_PollEvent(&ev))
            {
                sdl2_handle_event(&ev);
                return 0;
            }
            signals_handle_pending();
            sdl2_check_mode_transition();
            sdl2_poll_hover_dwell();
            sdl2_poll_gamepad_repeat();
            sdl2_maybe_present_anim();
            emscripten_sleep(16);
#else
            bool anim_on = (sdl2.docked_mode && sdl2.tile_mode && sdl2_tiles_available() &&
                            (sdl2_vfx_is_active() || sdl2_tiles_has_active_fade(SDL_GetTicks()) ||
                             sdl2_vfx_opts.idle_motion)) ? TRUE : FALSE;
            int wait_ms = anim_on ? 16 :
                ((sdl2.hover_in_map && !sdl2.hover_visible && !sdl2.hover_dismissed) ? 50 : 100);
            if (sdl2.pad_move_dir) wait_ms = MIN(wait_ms, 16);
            if (SDL_WaitEventTimeout(&ev, wait_ms))
            {
                sdl2_handle_event(&ev);
                return 0;
            }
            signals_handle_pending();
            sdl2_check_mode_transition();
            sdl2_poll_hover_dwell();
            sdl2_poll_gamepad_repeat();
            sdl2_maybe_present_anim();
#endif
        }
    }

    if (!SDL_PollEvent(&ev))
    {
#ifdef __EMSCRIPTEN__
        emscripten_sleep(0);
#endif
        return 1;
    }
    sdl2_handle_event(&ev);
    return 0;
}

static errr Term_xtra_sdl2(int n, int v)
{
    sdl2_pane *p = (sdl2_pane *)(Term->data);

    switch (n)
    {
    case TERM_XTRA_EVENT:
        return sdl2_check_event(v ? TRUE : FALSE);

    case TERM_XTRA_FLUSH:
        while (!sdl2_check_event(FALSE)) /* drain */;
        return 0;

    case TERM_XTRA_CLEAR:
        if (p) sdl2_fill_cells(p, 0, 0, p->cols, p->rows);
        return 0;

    case TERM_XTRA_FRESH:
        if (!sdl2.in_reflow) sdl2_check_mode_transition();
        sdl2_present_all();
        return 0;

    case TERM_XTRA_DELAY:
        if (v > 0)
        {
            sdl2_present_all();
#ifdef __EMSCRIPTEN__
            emscripten_sleep((unsigned int)v);
#else
            SDL_Delay((Uint32)v);
#endif
        }
        return 0;

    case TERM_XTRA_REACT:
    {
        int i;
        term *old_term = Term;

        /* Repaint all panes on color palette / option updates */
        for (i = 0; i < SDL2_NUM_PANES; i++)
        {
            if (sdl2.panes[i].active)
            {
                Term_activate(&sdl2.panes[i].t);
                Term_redraw();
            }
        }
        if (old_term) Term_activate(old_term);
        sdl2_present_all();
        return 0;
    }

    case TERM_XTRA_SHAPE:
    case TERM_XTRA_NOISE:
    case TERM_XTRA_LEVEL:
    case TERM_XTRA_ALIVE:
        return 0;
    }

    return 1;
}

static void sdl2_shutdown_shared(void)
{
    sdl2_audio_quit();
    sdl2_tiles_shutdown();
    if (sdl2.pad) { SDL_GameControllerClose(sdl2.pad); sdl2.pad = NULL; }
    if (sdl2.cur_arrow) { SDL_FreeCursor(sdl2.cur_arrow); sdl2.cur_arrow = NULL; }
    if (sdl2.cur_we)    { SDL_FreeCursor(sdl2.cur_we);    sdl2.cur_we = NULL; }
    if (sdl2.cur_ns)    { SDL_FreeCursor(sdl2.cur_ns);    sdl2.cur_ns = NULL; }
    if (sdl2.action_bar_tex) { SDL_DestroyTexture(sdl2.action_bar_tex); sdl2.action_bar_tex = NULL; }
    if (sdl2.minimap_title_tex) { SDL_DestroyTexture(sdl2.minimap_title_tex); sdl2.minimap_title_tex = NULL; }
    if (sdl2.hint_tex)  { SDL_DestroyTexture(sdl2.hint_tex); sdl2.hint_tex = NULL; }
    if (sdl2.glyphs)    { SDL_DestroyTexture(sdl2.glyphs); sdl2.glyphs = NULL; }
    if (sdl2.chrome_font) { TTF_CloseFont(sdl2.chrome_font); sdl2.chrome_font = NULL; }
    if (sdl2.font)      { TTF_CloseFont(sdl2.font);       sdl2.font = NULL; }
    if (sdl2.renderer)  { SDL_DestroyRenderer(sdl2.renderer); sdl2.renderer = NULL; }
    if (sdl2.window)    { SDL_DestroyWindow(sdl2.window); sdl2.window = NULL; }
    if (TTF_WasInit()) TTF_Quit();
    SDL_Quit();
}

static void Term_nuke_sdl2(term *t)
{
    sdl2_pane *p = (sdl2_pane *)(t->data);

    if (!p) return;
    if (p->screen)
    {
        SDL_DestroyTexture(p->screen);
        p->screen = NULL;
    }
    if (p->title_tex)
    {
        SDL_DestroyTexture(p->title_tex);
        p->title_tex = NULL;
    }
    p->active = FALSE;
    t->data = NULL;

    if (sdl2.active_pane_count > 0)
        sdl2.active_pane_count--;

    if (sdl2.active_pane_count == 0)
    {
        sdl2_save_layout();
        sdl2_shutdown_shared();
    }
}


/*** Initialisation ***/

errr init_sdl2(int argc, char **argv)
{
    SDL_Rect usable;
    Uint32 win_flags;
    char title[128];
    int i;

    (void)argc;
    (void)argv;

    (void)WIPE(&sdl2, sdl2_state);
    sdl2.split_x = 0.70f;
    sdl2.split_y = 0.78f;
    sdl2.r_split1 = 0.36f;
    sdl2.r_split2 = 0.68f;

    SDL_SetMainReady();
    /* Match share/crawlband.desktop StartupWMClass & Hyprland/Wayland app_id */
#ifdef SDL_HINT_APP_NAME
    SDL_SetHint(SDL_HINT_APP_NAME, "crawlband");
#endif
    SDL_SetHint("SDL_VIDEO_WAYLAND_APP_ID", "crawlband");
    SDL_SetHint("SDL_VIDEO_X11_WMCLASS", "crawlband");
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER) != 0)
    {
        if (SDL_Init(SDL_INIT_VIDEO) != 0)
        {
            fprintf(stderr, "CrawlBand: SDL2 video init failed (%s); trying other frontends.\n", SDL_GetError());
            return -1;
        }
    }
    sdl2_vfx_init();
    sdl2_open_first_pad();
    if (TTF_Init() != 0)
    {
        fprintf(stderr, "CrawlBand: SDL2_ttf init failed (%s).\n", TTF_GetError());
        SDL_Quit();
        return -1;
    }
    if (!sdl2_find_font(sdl2.font_path, sizeof(sdl2.font_path)))
    {
        fprintf(stderr, "CrawlBand: no monospace TTF font found; set CRAWLBAND_FONT=/path/to/font.ttf\n");
        sdl2_shutdown_shared();
        return -1;
    }

#ifdef __EMSCRIPTEN__
    /* Size SDL2 window in CSS logical pixels; SDL_WINDOW_ALLOW_HIGHDPI applies
     * devicePixelRatio once to the backing canvas so fonts/tiles never double-scale. */
    {
        int css_w = EM_ASM_INT({
            var c = document.getElementById('canvas');
            var st = document.getElementById('play-stage');
            var w = (st && st.clientWidth > 0) ? st.clientWidth :
                    ((c && c.clientWidth > 0) ? c.clientWidth : window.innerWidth);
            return Math.max(320, Math.round(w));
        });
        int css_h = EM_ASM_INT({
            var c = document.getElementById('canvas');
            var st = document.getElementById('play-stage');
            var h = (st && st.clientHeight > 0) ? st.clientHeight :
                    ((c && c.clientHeight > 0) ? c.clientHeight : (window.innerHeight - 44));
            return Math.max(240, Math.round(h));
        });
        sdl2.last_css_w = css_w;
        sdl2.win_w = sdl2_clamp_int(css_w, 320, 3840);
        sdl2.win_h = sdl2_clamp_int(css_h, 240, 2160);
        sdl2.default_pt = sdl2_clamp_int(sdl2.win_h / 48, 13, 20);
        sdl2.logical_pt = sdl2.default_pt;
        (void)usable;
    }
#else
    /* Generous default size: 85% of usable desktop bounds */
    if (SDL_GetDisplayUsableBounds(0, &usable) != 0 || usable.w < 640 || usable.h < 480)
    {
        usable.x = 0;
        usable.y = 0;
        usable.w = 1440;
        usable.h = 900;
    }

    sdl2.win_w = sdl2_clamp_int((int)(usable.w * 0.85f), SDL2_MIN_WIN_W, usable.w);
    sdl2.win_h = sdl2_clamp_int((int)(usable.h * 0.85f), SDL2_MIN_WIN_H, usable.h);
    sdl2.default_pt = sdl2_clamp_int(usable.h / 46, 16, 24);
    sdl2.logical_pt = sdl2.default_pt;
#endif

    /* Load saved user preferences (if any), then honor explicit env override */
    sdl2_load_layout();
    sdl2_audio_init();
#ifndef __EMSCRIPTEN__
    sdl2_audio_set_volume(sdl2_vfx_opts.audio_volume);
    sdl2_audio_set_enabled(sdl2_vfx_opts.audio_enabled);
#endif
    sdl2.logical_pt = sdl2_env_int("CRAWLBAND_FONT_SIZE", sdl2.logical_pt, SDL2_MIN_PT, SDL2_MAX_PT);

    strnfmt(title, sizeof(title), "%s %d.%d.%s", VERSION_NAME, VER_MAJOR, VER_MINOR, VER_PATCH);

    win_flags = SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI;
#ifndef __EMSCRIPTEN__
    if (sdl2.maximized && !sdl2.fullscreen)
        win_flags |= SDL_WINDOW_MAXIMIZED;
    if (sdl2.fullscreen)
        win_flags |= SDL_WINDOW_FULLSCREEN_DESKTOP;
#endif

    sdl2.window = SDL_CreateWindow(title, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        sdl2.win_w, sdl2.win_h, win_flags);
    if (!sdl2.window)
    {
        fprintf(stderr, "CrawlBand: SDL_CreateWindow failed (%s).\n", SDL_GetError());
        sdl2_shutdown_shared();
        return -1;
    }

#ifdef __EMSCRIPTEN__
    SDL_SetWindowMinimumSize(sdl2.window, 320, 240);
#else
    SDL_SetWindowMinimumSize(sdl2.window, SDL2_MIN_WIN_W, SDL2_MIN_WIN_H);
#endif

    sdl2.renderer = SDL_CreateRenderer(sdl2.window, -1,
        SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC | SDL_RENDERER_TARGETTEXTURE);
    if (!sdl2.renderer)
        sdl2.renderer = SDL_CreateRenderer(sdl2.window, -1, SDL_RENDERER_SOFTWARE | SDL_RENDERER_TARGETTEXTURE);
    if (!sdl2.renderer)
    {
        fprintf(stderr, "CrawlBand: SDL_CreateRenderer failed (%s).\n", SDL_GetError());
        sdl2_shutdown_shared();
        return -1;
    }

    sdl2.cur_arrow = SDL_CreateSystemCursor(SDL_SYSTEM_CURSOR_ARROW);
    sdl2.cur_we = SDL_CreateSystemCursor(SDL_SYSTEM_CURSOR_SIZEWE);
    sdl2.cur_ns = SDL_CreateSystemCursor(SDL_SYSTEM_CURSOR_SIZENS);

    if (!sdl2_load_fonts_and_atlas())
    {
        fprintf(stderr, "CrawlBand: cannot open/rasterize font '%s' (%s).\n", sdl2.font_path, TTF_GetError());
        sdl2_shutdown_shared();
        return -1;
    }

    /* Load 5-layer CC0 32x32 tile atlases (graceful fallback to crisp ASCII if missing) */
    (void)sdl2_tiles_init(sdl2.renderer);
#ifdef __EMSCRIPTEN__
    web_tiles_avail = sdl2_tiles_available() ? 1 : 0;
#endif
    if (!sdl2.tile_mode_pref_set)
        sdl2.tile_mode = sdl2_tiles_available() ? TRUE : FALSE;
    sdl2.cached_hint_tile = -1;

    /* Initialize all 5 docked angband_term[] panes */
    sdl2.docked_mode = FALSE;
    sdl2.active_pane_count = 0;

    for (i = 0; i < SDL2_NUM_PANES; i++)
    {
        sdl2_pane *p = &sdl2.panes[i];
        term *t = &p->t;
        int init_cols = (i == 0) ? 80 : 40;
        int init_rows = (i == 0) ? 24 : 12;

        p->idx = i;
        p->active = TRUE;
        sdl2.active_pane_count++;

        term_init(t, init_cols, init_rows, (i == 0) ? SDL2_KEYQ_SIZE : 16);
        t->soft_cursor = TRUE;
        t->attr_blank = TERM_WHITE;
        t->char_blank = ' ';
        t->text_hook = Term_text_sdl2;
        t->wipe_hook = Term_wipe_sdl2;
        t->curs_hook = Term_curs_sdl2;
        t->bigcurs_hook = Term_bigcurs_sdl2;
        t->xtra_hook = Term_xtra_sdl2;
        t->nuke_hook = Term_nuke_sdl2;
        t->data = p;

        angband_term[i] = t;
    }

    Term_activate(&sdl2.panes[0].t);
    SDL_StartTextInput();

    /* Compute initial layout and create pane textures */
    sdl2_reflow_layout(FALSE);
#ifdef __EMSCRIPTEN__
    EM_ASM({
        if (window.crawlbandOnReady) window.crawlbandOnReady();
    });
#endif
    return 0;
}

#ifdef __EMSCRIPTEN__
/*
 * Pure leaf exports safe to call from JS DOM handlers even while Asyncify is
 * suspended inside emscripten_sleep(). Actual SDL2 work is drained on the
 * main C stack by sdl2_process_web_pending() inside sdl2_check_event().
 */
EMSCRIPTEN_KEEPALIVE void crawlband_web_toggle_tiles(void)
{
    if (!web_tiles_avail) return;
    web_pending_toggle_tiles ^= 1;
}

EMSCRIPTEN_KEEPALIVE int crawlband_web_get_tile_mode(void)
{
    int cur;
    if (!web_tiles_avail) return 0;
    cur = sdl2.tile_mode ? 1 : 0;
    return cur ^ web_pending_toggle_tiles;
}

EMSCRIPTEN_KEEPALIVE void crawlband_web_resize(int css_w, int css_h, float dpr)
{
    web_pending_resize_w = css_w;
    web_pending_resize_h = css_h;
    web_pending_resize_dpr = dpr;
    web_pending_resize = 1;
}

EMSCRIPTEN_KEEPALIVE void crawlband_web_send_key(int ch)
{
    int next = (web_key_head + 1) % WEB_KEYQ_CAP;
    if (next == web_key_tail) return;
    web_key_q[web_key_head] = ch;
    web_key_head = next;
}

EMSCRIPTEN_KEEPALIVE void crawlband_web_set_vfx(int vfx, int depth25d, int idle, int minimap)
{
    web_pending_vfx_en = vfx ? 1 : 0;
    web_pending_depth25d = depth25d ? 1 : 0;
    web_pending_idle = idle ? 1 : 0;
    web_pending_minimap = minimap ? 1 : 0;
    web_pending_vfx_dirty = 1;
}

EMSCRIPTEN_KEEPALIVE void crawlband_web_set_audio(int enabled, int vol)
{
    web_pending_audio_en = enabled ? 1 : 0;
    web_pending_audio_vol = vol;
    web_pending_audio_dirty = 1;
}

EMSCRIPTEN_KEEPALIVE void crawlband_web_set_compact(int compact)
{
    web_pending_compact_val = compact ? 1 : 0;
    web_pending_compact_dirty = 1;
}

EMSCRIPTEN_KEEPALIVE void crawlband_web_set_input_mode(int mode)
{
    web_pending_input_mode_val = mode;
    web_pending_input_mode_dirty = 1;
}
#endif /* __EMSCRIPTEN__ */

#endif /* USE_SDL2 */
