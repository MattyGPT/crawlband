/* File: main-sdl2.c */

/*
 * CrawlBand SDL2 desktop client -- Milestone 0 skeleton.
 *
 * Copyright (c) 2026 CrawlBand contributors.
 *
 * This file may be redistributed under the terms of the GNU General Public
 * License, version 2 or (at your option) any later version.
 *
 * Scope of this milestone:
 *   - One resizable, HiDPI-aware SDL2 window driven by an SDL_Renderer.
 *   - Anti-aliased TTF text via SDL2_ttf, using a pre-rendered glyph atlas
 *     (Latin-1, white on transparent) tinted per attr with
 *     SDL_SetTextureColorMod, drawn into a persistent render-target texture
 *     so z-term's partial updates (Term_fresh) are cheap.
 *   - angband_term[0] with text/wipe/cursor/xtra/nuke hooks, keyboard input,
 *     basic live resize, and save-on-close at the command prompt.
 *
 * Deliberately NOT here yet (later milestones): multiple docked panes,
 * PNG tiles (pict_hook), mouse input, a pref-sdl2.prf macro-trigger keymap,
 * font zoom, and layout persistence.
 *
 * Environment overrides:
 *   CRAWLBAND_FONT=/path/to/mono.ttf   CRAWLBAND_FONT_SIZE=16 (points)
 *   CRAWLBAND_COLS=100                 CRAWLBAND_ROWS=36
 */

#include "angband.h"

#ifdef USE_SDL2

#include <SDL.h>
#include <SDL_ttf.h>

#define SDL2_DEFAULT_COLS   100
#define SDL2_DEFAULT_ROWS   36
#define SDL2_MIN_COLS       80
#define SDL2_MIN_ROWS       24
#define SDL2_DEFAULT_PTSIZE 16
#define SDL2_KEYQ_SIZE      1024

/* Glyph atlas: code points 32..255 laid out 16 per row (14 rows) */
#define SDL2_GLYPH_FIRST    32
#define SDL2_GLYPH_COUNT    224
#define SDL2_ATLAS_COLS     16

typedef struct sdl2_term_data sdl2_term_data;

struct sdl2_term_data
{
    term t;

    SDL_Window *window;
    SDL_Renderer *renderer;
    SDL_Texture *screen;    /* persistent target: cols*cw x rows*ch */
    SDL_Texture *glyphs;    /* glyph atlas */
    TTF_Font *font;

    int cw, ch;             /* cell size in physical (drawable) pixels */
    int cols, rows;         /* current grid size */
    float scale;            /* drawable pixels per window coordinate */
};

static sdl2_term_data data0;

static char sdl2_font_path[1024];


/*** Small helpers ***/

static int sdl2_env_int(cptr name, int def, int lo, int hi)
{
    cptr s = getenv(name);
    int v;

    if (!s || !s[0]) return def;
    v = atoi(s);
    if (v < lo) v = lo;
    if (v > hi) v = hi;
    return v;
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

/*
 * Find a monospace TTF: $CRAWLBAND_FONT, then a bundled
 * lib/xtra/font/crawlband-mono.ttf, then common system locations, then
 * (on Unix) a fontconfig query.
 */
static bool sdl2_find_font(char *buf, size_t max)
{
    static cptr candidates[] =
    {
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
        "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf",
        "/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf",
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf",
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
        path_build(dir, sizeof(dir), ANGBAND_DIR_XTRA, "font");
        path_build(path, sizeof(path), dir, "crawlband-mono.ttf");
        if (sdl2_file_readable(path))
        {
            my_strcpy(buf, path, max);
            return TRUE;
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

#if !defined(_WIN32)
    {
        FILE *fp = popen("fc-match -f '%{file}' 'monospace:style=Regular' 2>/dev/null", "r");

        if (fp)
        {
            char line[1024];
            bool ok = FALSE;

            if (fgets(line, sizeof(line), fp))
            {
                size_t len = strlen(line);

                while (len && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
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


/*** Rendering ***/

static void sdl2_set_color(sdl2_term_data *td, byte a)
{
    SDL_SetRenderDrawColor(td->renderer, angband_color_table[a][1],
        angband_color_table[a][2], angband_color_table[a][3], 255);
}

static void sdl2_fill_cells(sdl2_term_data *td, int x, int y, int w, int h)
{
    SDL_Rect r;

    r.x = x * td->cw;
    r.y = y * td->ch;
    r.w = w * td->cw;
    r.h = h * td->ch;
    SDL_SetRenderTarget(td->renderer, td->screen);
    SDL_SetRenderDrawColor(td->renderer, 0, 0, 0, 255);
    SDL_RenderFillRect(td->renderer, &r);
}

static void sdl2_present(sdl2_term_data *td)
{
    SDL_Rect dst;

    dst.x = 0;
    dst.y = 0;
    dst.w = td->cols * td->cw;
    dst.h = td->rows * td->ch;

    SDL_SetRenderTarget(td->renderer, NULL);
    SDL_SetRenderDrawColor(td->renderer, 0, 0, 0, 255);
    SDL_RenderClear(td->renderer);
    SDL_RenderCopy(td->renderer, td->screen, NULL, &dst);
    SDL_RenderPresent(td->renderer);
    SDL_SetRenderTarget(td->renderer, td->screen);
}

/* Measure the font and (re)build the glyph atlas texture */
static bool sdl2_build_glyphs(sdl2_term_data *td)
{
    SDL_Color white = { 255, 255, 255, 255 };
    SDL_Surface *atlas;
    int minx, maxx, miny, maxy, advance;
    int rows = (SDL2_GLYPH_COUNT + SDL2_ATLAS_COLS - 1) / SDL2_ATLAS_COLS;
    int i;

    if (TTF_GlyphMetrics(td->font, 'M', &minx, &maxx, &miny, &maxy, &advance) != 0)
        return FALSE;

    td->cw = MAX(1, advance);
    td->ch = MAX(1, TTF_FontHeight(td->font));

    atlas = SDL_CreateRGBSurfaceWithFormat(0, SDL2_ATLAS_COLS * td->cw,
        rows * td->ch, 32, SDL_PIXELFORMAT_RGBA32);
    if (!atlas) return FALSE;
    SDL_FillRect(atlas, NULL, SDL_MapRGBA(atlas->format, 0, 0, 0, 0));

    for (i = 0; i < SDL2_GLYPH_COUNT; i++)
    {
        Uint16 cp = (Uint16)(SDL2_GLYPH_FIRST + i); /* Latin-1 == Unicode here */
        SDL_Surface *g;
        SDL_Rect src, dst;

        if (cp == 127 || (cp >= 128 && cp < 160)) continue;
        if (!TTF_GlyphIsProvided(td->font, cp)) continue;

        g = TTF_RenderGlyph_Blended(td->font, cp, white);
        if (!g) continue;

        src.x = 0;
        src.y = 0;
        src.w = MIN(g->w, td->cw);
        src.h = MIN(g->h, td->ch);
        dst.x = (i % SDL2_ATLAS_COLS) * td->cw;
        dst.y = (i / SDL2_ATLAS_COLS) * td->ch;
        dst.w = src.w;
        dst.h = src.h;

        /* Copy RGBA straight through (no blending into the clear atlas) */
        SDL_SetSurfaceBlendMode(g, SDL_BLENDMODE_NONE);
        SDL_BlitSurface(g, &src, atlas, &dst);
        SDL_FreeSurface(g);
    }

    if (td->glyphs) SDL_DestroyTexture(td->glyphs);
    td->glyphs = SDL_CreateTextureFromSurface(td->renderer, atlas);
    SDL_FreeSurface(atlas);
    if (!td->glyphs) return FALSE;
    SDL_SetTextureBlendMode(td->glyphs, SDL_BLENDMODE_BLEND);
    return TRUE;
}

/* (Re)create the persistent screen texture for a cols x rows grid */
static bool sdl2_create_screen(sdl2_term_data *td, int cols, int rows)
{
    SDL_Texture *tex = SDL_CreateTexture(td->renderer, SDL_PIXELFORMAT_RGBA8888,
        SDL_TEXTUREACCESS_TARGET, cols * td->cw, rows * td->ch);

    if (!tex) return FALSE;
    if (td->screen) SDL_DestroyTexture(td->screen);
    td->screen = tex;
    td->cols = cols;
    td->rows = rows;

    SDL_SetRenderTarget(td->renderer, td->screen);
    SDL_SetRenderDrawColor(td->renderer, 0, 0, 0, 255);
    SDL_RenderClear(td->renderer);
    return TRUE;
}


/*** z-term hooks ***/

static errr Term_text_sdl2(int x, int y, int n, byte a, cptr s)
{
    sdl2_term_data *td = (sdl2_term_data*)(Term->data);
    int i;

    sdl2_fill_cells(td, x, y, n, 1);
    SDL_SetTextureColorMod(td->glyphs, angband_color_table[a][1],
        angband_color_table[a][2], angband_color_table[a][3]);

    for (i = 0; i < n && s[i]; i++)
    {
        int c = (byte)s[i];
        int idx = c - SDL2_GLYPH_FIRST;
        SDL_Rect src, dst;

        if (idx < 0 || idx >= SDL2_GLYPH_COUNT || c == ' ') continue;

        src.x = (idx % SDL2_ATLAS_COLS) * td->cw;
        src.y = (idx / SDL2_ATLAS_COLS) * td->ch;
        src.w = td->cw;
        src.h = td->ch;
        dst.x = (x + i) * td->cw;
        dst.y = y * td->ch;
        dst.w = td->cw;
        dst.h = td->ch;
        SDL_RenderCopy(td->renderer, td->glyphs, &src, &dst);
    }
    return 0;
}

static errr Term_wipe_sdl2(int x, int y, int n)
{
    sdl2_fill_cells((sdl2_term_data*)(Term->data), x, y, n, 1);
    return 0;
}

static errr sdl2_draw_cursor(int x, int y, int w)
{
    sdl2_term_data *td = (sdl2_term_data*)(Term->data);
    SDL_Rect r;

    r.x = x * td->cw;
    r.y = y * td->ch;
    r.w = w * td->cw;
    r.h = td->ch;
    SDL_SetRenderTarget(td->renderer, td->screen);
    sdl2_set_color(td, TERM_YELLOW);
    SDL_RenderDrawRect(td->renderer, &r);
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

/* Handle a resize of the drawable area: recompute the grid */
static void sdl2_handle_resize(sdl2_term_data *td)
{
    int ow, oh, cols, rows;
    term *old = Term;

    if (SDL_GetRendererOutputSize(td->renderer, &ow, &oh) != 0) return;

    cols = MAX(SDL2_MIN_COLS, MIN(TERM_MAX_DIM, ow / td->cw));
    rows = MAX(SDL2_MIN_ROWS, MIN(TERM_MAX_DIM, oh / td->ch));

    if (cols != td->cols || rows != td->rows)
    {
        if (!sdl2_create_screen(td, cols, rows)) return;
        Term_activate(&td->t);
        Term_resize(cols, rows);
        Term_redraw();
        Term_activate(old);
    }
    sdl2_present(td);
}

/* Map a non-text key press to the classic keyset characters */
static void sdl2_handle_keydown(const SDL_KeyboardEvent *key)
{
    SDL_Keycode sym = key->keysym.sym;
    Uint16 mod = key->keysym.mod;
    bool numlock = (mod & KMOD_NUM) ? TRUE : FALSE;
    int ch = 0;

    switch (sym)
    {
    case SDLK_RETURN: case SDLK_KP_ENTER: ch = '\r'; break;
    case SDLK_ESCAPE:    ch = ESCAPE; break;
    case SDLK_BACKSPACE: ch = '\b'; break;
    case SDLK_TAB:       ch = '\t'; break;
    case SDLK_DELETE:    ch = 0x7F; break;

    /* Cursor block -> direction digits (pref-sdl2.prf triggers come in M1) */
    case SDLK_UP:       ch = '8'; break;
    case SDLK_DOWN:     ch = '2'; break;
    case SDLK_LEFT:     ch = '4'; break;
    case SDLK_RIGHT:    ch = '6'; break;
    case SDLK_HOME:     ch = '7'; break;
    case SDLK_END:      ch = '1'; break;
    case SDLK_PAGEUP:   ch = '9'; break;
    case SDLK_PAGEDOWN: ch = '3'; break;

    /* Keypad with NumLock off produces no text event; with it on,
     * SDL_TEXTINPUT delivers the digit instead. */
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
        /* Ctrl+letter does not generate SDL_TEXTINPUT */
        if ((mod & KMOD_CTRL) && sym >= SDLK_a && sym <= SDLK_z)
            ch = KTRL((int)sym);
        break;
    }

    if (ch) Term_keypress(ch);
}

static void sdl2_handle_event(sdl2_term_data *td, const SDL_Event *ev)
{
    switch (ev->type)
    {
    case SDL_QUIT:
        /* Mirror main-win.c: only save+quit from a safe point */
        if (!character_generated)
        {
            quit(NULL);
        }
        else if (inkey_flag)
        {
            do_cmd_save_game(FALSE);
            quit(NULL);
        }
        else
        {
            /* Mid-prompt: refuse rather than risk an inconsistent save */
            Term_xtra(TERM_XTRA_NOISE, 0);
        }
        break;

    case SDL_TEXTINPUT:
    {
        cptr s = ev->text.text;

        for (; *s; s++)
        {
            byte c = (byte)*s;

            /* ASCII only for now; UTF-8 input arrives with the u32 cell work */
            if (c >= 32 && c < 127) Term_keypress(c);
        }
        break;
    }

    case SDL_KEYDOWN:
        sdl2_handle_keydown(&ev->key);
        break;

    case SDL_WINDOWEVENT:
        switch (ev->window.event)
        {
        case SDL_WINDOWEVENT_SIZE_CHANGED:
            sdl2_handle_resize(td);
            break;
        case SDL_WINDOWEVENT_EXPOSED:
            sdl2_present(td);
            break;
        }
        break;

    case SDL_RENDER_TARGETS_RESET:
    case SDL_RENDER_DEVICE_RESET:
    {
        term *old = Term;

        /* Target contents were lost: rebuild and repaint everything */
        sdl2_build_glyphs(td);
        sdl2_create_screen(td, td->cols, td->rows);
        Term_activate(&td->t);
        Term_redraw();
        Term_activate(old);
        sdl2_present(td);
        break;
    }
    }
}

/* Process one event; return 0 if one was handled, 1 if none was pending */
static errr sdl2_check_event(bool wait)
{
    SDL_Event ev;

    if (wait)
    {
        if (!SDL_WaitEvent(&ev)) return 1;
    }
    else
    {
        if (!SDL_PollEvent(&ev)) return 1;
    }

    sdl2_handle_event(&data0, &ev);
    return 0;
}

static errr Term_xtra_sdl2(int n, int v)
{
    sdl2_term_data *td = (sdl2_term_data*)(Term->data);

    switch (n)
    {
    case TERM_XTRA_EVENT:
        return sdl2_check_event(v ? TRUE : FALSE);

    case TERM_XTRA_FLUSH:
        while (!sdl2_check_event(FALSE)) /* drain */;
        return 0;

    case TERM_XTRA_CLEAR:
        sdl2_fill_cells(td, 0, 0, td->cols, td->rows);
        return 0;

    case TERM_XTRA_FRESH:
        sdl2_present(td);
        return 0;

    case TERM_XTRA_DELAY:
        if (v > 0)
        {
            sdl2_present(td);
            SDL_Delay((Uint32)v);
        }
        return 0;

    case TERM_XTRA_SHAPE:
    case TERM_XTRA_NOISE:
    case TERM_XTRA_REACT:
    case TERM_XTRA_LEVEL:
    case TERM_XTRA_ALIVE:
        return 0;
    }

    return 1;
}

static void Term_nuke_sdl2(term *t)
{
    sdl2_term_data *td = (sdl2_term_data*)(t->data);

    if (!td) return;
    if (td->glyphs) SDL_DestroyTexture(td->glyphs);
    if (td->screen) SDL_DestroyTexture(td->screen);
    if (td->font) TTF_CloseFont(td->font);
    if (td->renderer) SDL_DestroyRenderer(td->renderer);
    if (td->window) SDL_DestroyWindow(td->window);
    td->glyphs = NULL;
    td->screen = NULL;
    td->font = NULL;
    td->renderer = NULL;
    td->window = NULL;
    TTF_Quit();
    SDL_Quit();
}


/*** Initialisation ***/

static void sdl2_fail_cleanup(sdl2_term_data *td)
{
    if (td->glyphs) SDL_DestroyTexture(td->glyphs);
    if (td->screen) SDL_DestroyTexture(td->screen);
    if (td->font) TTF_CloseFont(td->font);
    if (td->renderer) SDL_DestroyRenderer(td->renderer);
    if (td->window) SDL_DestroyWindow(td->window);
    (void)WIPE(td, sdl2_term_data);
    if (TTF_WasInit()) TTF_Quit();
    SDL_Quit();
}

errr init_sdl2(int argc, char **argv)
{
    sdl2_term_data *td = &data0;
    term *t = &td->t;
    int want_cols = sdl2_env_int("CRAWLBAND_COLS", SDL2_DEFAULT_COLS, SDL2_MIN_COLS, TERM_MAX_DIM);
    int want_rows = sdl2_env_int("CRAWLBAND_ROWS", SDL2_DEFAULT_ROWS, SDL2_MIN_ROWS, TERM_MAX_DIM);
    int ptsize = sdl2_env_int("CRAWLBAND_FONT_SIZE", SDL2_DEFAULT_PTSIZE, 6, 96);
    int ww, wh, ow, oh;
    char title[128];

    (void)argc;
    (void)argv;

    (void)WIPE(td, sdl2_term_data);

    SDL_SetMainReady();
    if (SDL_Init(SDL_INIT_VIDEO) != 0)
    {
        fprintf(stderr, "CrawlBand: SDL2 video init failed (%s); trying other frontends.\n", SDL_GetError());
        return -1;
    }
    if (TTF_Init() != 0)
    {
        fprintf(stderr, "CrawlBand: SDL2_ttf init failed (%s).\n", TTF_GetError());
        SDL_Quit();
        return -1;
    }
    if (!sdl2_find_font(sdl2_font_path, sizeof(sdl2_font_path)))
    {
        fprintf(stderr, "CrawlBand: no monospace TTF font found; set CRAWLBAND_FONT=/path/to/font.ttf\n");
        sdl2_fail_cleanup(td);
        return -1;
    }

    strnfmt(title, sizeof(title), "%s %d.%d.%s", VERSION_NAME, VER_MAJOR, VER_MINOR, VER_PATCH);

    td->window = SDL_CreateWindow(title, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        800, 600, SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI | SDL_WINDOW_HIDDEN);
    if (!td->window)
    {
        fprintf(stderr, "CrawlBand: SDL_CreateWindow failed (%s).\n", SDL_GetError());
        sdl2_fail_cleanup(td);
        return -1;
    }

    td->renderer = SDL_CreateRenderer(td->window, -1,
        SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC | SDL_RENDERER_TARGETTEXTURE);
    if (!td->renderer)
        td->renderer = SDL_CreateRenderer(td->window, -1, SDL_RENDERER_SOFTWARE | SDL_RENDERER_TARGETTEXTURE);
    if (!td->renderer)
    {
        fprintf(stderr, "CrawlBand: SDL_CreateRenderer failed (%s).\n", SDL_GetError());
        sdl2_fail_cleanup(td);
        return -1;
    }

    /* HiDPI: rasterise the font at drawable-pixel resolution */
    SDL_GetWindowSize(td->window, &ww, &wh);
    if (SDL_GetRendererOutputSize(td->renderer, &ow, &oh) != 0 || ww <= 0) ow = ww;
    td->scale = (ww > 0 && ow > 0) ? (float)ow / (float)ww : 1.0f;
    if (td->scale < 1.0f) td->scale = 1.0f;

    td->font = TTF_OpenFont(sdl2_font_path, (int)(ptsize * td->scale + 0.5f));
    if (!td->font)
    {
        fprintf(stderr, "CrawlBand: cannot open font '%s' (%s).\n", sdl2_font_path, TTF_GetError());
        sdl2_fail_cleanup(td);
        return -1;
    }
    TTF_SetFontHinting(td->font, TTF_HINTING_LIGHT);

    if (!sdl2_build_glyphs(td) || !sdl2_create_screen(td, want_cols, want_rows))
    {
        fprintf(stderr, "CrawlBand: SDL2 texture setup failed (%s).\n", SDL_GetError());
        sdl2_fail_cleanup(td);
        return -1;
    }

    /* Size the window (in window coordinates) to fit the grid exactly */
    SDL_SetWindowMinimumSize(td->window,
        (int)(SDL2_MIN_COLS * td->cw / td->scale + 0.5f),
        (int)(SDL2_MIN_ROWS * td->ch / td->scale + 0.5f));
    SDL_SetWindowSize(td->window,
        (int)(want_cols * td->cw / td->scale + 0.5f),
        (int)(want_rows * td->ch / td->scale + 0.5f));
    SDL_SetWindowPosition(td->window, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED);
    SDL_ShowWindow(td->window);
    SDL_StartTextInput();

    /* Hook up angband_term[0] */
    term_init(t, td->cols, td->rows, SDL2_KEYQ_SIZE);
    t->soft_cursor = TRUE;
    t->attr_blank = TERM_WHITE;
    t->char_blank = ' ';
    t->text_hook = Term_text_sdl2;
    t->wipe_hook = Term_wipe_sdl2;
    t->curs_hook = Term_curs_sdl2;
    t->bigcurs_hook = Term_bigcurs_sdl2;
    t->xtra_hook = Term_xtra_sdl2;
    t->nuke_hook = Term_nuke_sdl2;
    t->data = td;

    Term_activate(t);
    angband_term[0] = t;

    sdl2_present(td);
    return 0;
}

#endif /* USE_SDL2 */
