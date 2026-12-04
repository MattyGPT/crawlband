#!/usr/bin/env python3
"""
CrawlBand Offscreen SDL2 Screenshot Generator (Milestone 5)

Renders three pixel-authentic 1280x720 PNG screenshots completely offscreen
(SDL_VIDEODRIVER=dummy SDL_RENDER_DRIVER=software -- never opens a desktop
window) using CrawlBand's real bundled OFL font (LiberationMono-Regular.ttf)
and real DCSS 0.35.0 CC0 32x32 PNG atlases (lib/xtra/dcss32/atlas_*.png):

  1. crawlband-tiles.png     -- 5-pane HiDPI SDL2 workstation in 32x32 CC0 Tile Mode
  2. crawlband-ascii.png     -- Exact same scene toggled to Crisp HiDPI ASCII (F10)
  3. crawlband-gear-diff.png -- Live equip_sim_diff + Golem Mech-Panoply Set Card

Writes identical copies into site/assets/screenshots/ and docs/screenshots/.
"""

import os
import shutil
import subprocess
import sys
import tempfile

C_RENDERER = r'''
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <SDL_ttf.h>
#include <png.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WIN_W 1280
#define WIN_H 720
#define TILE_PX 32

typedef struct { unsigned char r, g, b; } rgb_t;

/* CrawlBand 32-color palette (subset matching angband_color_table) */
enum {
    C_DARK = 0, C_WHITE, C_SLATE, C_ORANGE, C_RED, C_GREEN, C_BLUE, C_UMBER,
    C_LDARK, C_LWHITE, C_VIOLET, C_YELLOW, C_LRED, C_LGREEN, C_LBLUE, C_LUMBER,
    C_COUNT
};

static const rgb_t PAL[C_COUNT] = {
    {  0,   0,   0}, /* DARK */
    {255, 255, 255}, /* WHITE */
    {136, 148, 168}, /* SLATE */
    {255, 148,  32}, /* ORANGE */
    {208,  36,  36}, /* RED */
    { 36, 168,  72}, /* GREEN */
    { 48, 118, 224}, /* BLUE */
    {168, 110,  56}, /* UMBER */
    { 82,  94, 114}, /* L_DARK */
    {216, 224, 238}, /* L_WHITE */
    {198,  96, 255}, /* VIOLET */
    {255, 224,  72}, /* YELLOW */
    {255,  86,  86}, /* L_RED */
    { 76, 232, 120}, /* L_GREEN */
    { 96, 196, 255}, /* L_BLUE */
    {226, 178, 118}, /* L_UMBER */
};

typedef struct {
    char key[64];
    int atlas, col, row;
} idx_entry_t;

static idx_entry_t *g_idx = NULL;
static int g_idx_count = 0;
static SDL_Texture *g_atlas[5] = {0};

static SDL_Texture *load_png(SDL_Renderer *ren, const char *path)
{
    FILE *fp = fopen(path, "rb");
    png_structp png;
    png_infop info;
    png_uint_32 w, h, y;
    int depth, ctype;
    unsigned char *pix;
    png_bytep *rows;
    SDL_Surface *surf;
    SDL_Texture *tex;

    if (!fp) { fprintf(stderr, "Missing PNG: %s\n", path); return NULL; }
    png = png_create_read_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    info = png_create_info_struct(png);
    if (setjmp(png_jmpbuf(png))) { fclose(fp); return NULL; }
    png_init_io(png, fp);
    png_read_info(png, info);
    w = png_get_image_width(png, info);
    h = png_get_image_height(png, info);
    depth = png_get_bit_depth(png, info);
    ctype = png_get_color_type(png, info);
    if (depth == 16) png_set_strip_16(png);
    if (ctype == PNG_COLOR_TYPE_PALETTE) png_set_palette_to_rgb(png);
    if (ctype == PNG_COLOR_TYPE_GRAY && depth < 8) png_set_expand_gray_1_2_4_to_8(png);
    if (png_get_valid(png, info, PNG_INFO_tRNS)) png_set_tRNS_to_alpha(png);
    if (ctype == PNG_COLOR_TYPE_RGB || ctype == PNG_COLOR_TYPE_GRAY || ctype == PNG_COLOR_TYPE_PALETTE)
        png_set_filler(png, 0xFF, PNG_FILLER_AFTER);
    if (ctype == PNG_COLOR_TYPE_GRAY || ctype == PNG_COLOR_TYPE_GRAY_ALPHA)
        png_set_gray_to_rgb(png);
    png_read_update_info(png, info);
    pix = (unsigned char *)malloc((size_t)w * h * 4);
    rows = (png_bytep *)malloc((size_t)h * sizeof(png_bytep));
    for (y = 0; y < h; y++) rows[y] = pix + (size_t)y * w * 4;
    png_read_image(png, rows);
    png_destroy_read_struct(&png, &info, NULL);
    fclose(fp);
    surf = SDL_CreateRGBSurfaceWithFormatFrom(pix, (int)w, (int)h, 32, (int)w * 4, SDL_PIXELFORMAT_RGBA32);
    tex = SDL_CreateTextureFromSurface(ren, surf);
    SDL_SetTextureBlendMode(tex, SDL_BLENDMODE_BLEND);
#if SDL_VERSION_ATLEAST(2, 0, 12)
    SDL_SetTextureScaleMode(tex, SDL_ScaleModeNearest);
#endif
    SDL_FreeSurface(surf);
    free(rows);
    free(pix);
    return tex;
}

static int save_png(SDL_Renderer *ren, const char *path)
{
    unsigned char *pix = (unsigned char *)malloc((size_t)WIN_W * WIN_H * 4);
    png_bytep *rows = (png_bytep *)malloc((size_t)WIN_H * sizeof(png_bytep));
    FILE *fp;
    png_structp png;
    png_infop info;
    int y;

    if (SDL_RenderReadPixels(ren, NULL, SDL_PIXELFORMAT_RGBA32, pix, WIN_W * 4) != 0)
    {
        fprintf(stderr, "SDL_RenderReadPixels failed: %s\n", SDL_GetError());
        free(rows); free(pix); return 1;
    }
    fp = fopen(path, "wb");
    if (!fp) { free(rows); free(pix); return 1; }
    png = png_create_write_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    info = png_create_info_struct(png);
    if (setjmp(png_jmpbuf(png))) { fclose(fp); free(rows); free(pix); return 1; }
    png_init_io(png, fp);
    png_set_IHDR(png, info, WIN_W, WIN_H, 8, PNG_COLOR_TYPE_RGBA,
                 PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_DEFAULT, PNG_FILTER_TYPE_DEFAULT);
    png_write_info(png, info);
    for (y = 0; y < WIN_H; y++) rows[y] = pix + (size_t)y * WIN_W * 4;
    png_write_image(png, rows);
    png_write_end(png, NULL);
    png_destroy_write_struct(&png, &info);
    fclose(fp);
    free(rows);
    free(pix);
    return 0;
}

static void load_index(const char *path)
{
    FILE *fp = fopen(path, "r");
    char line[256];
    int cap = 4096;
    if (!fp) { fprintf(stderr, "Missing index: %s\n", path); exit(1); }
    g_idx = (idx_entry_t *)calloc((size_t)cap, sizeof(idx_entry_t));
    while (fgets(line, sizeof(line), fp))
    {
        char k[64];
        int a, c, r;
        if (line[0] == '#' || line[0] == '\n' || line[0] == '\r') continue;
        if (sscanf(line, "%63s %d %d %d", k, &a, &c, &r) == 4 && g_idx_count < cap)
        {
            strcpy(g_idx[g_idx_count].key, k);
            g_idx[g_idx_count].atlas = a;
            g_idx[g_idx_count].col = c;
            g_idx[g_idx_count].row = r;
            g_idx_count++;
        }
    }
    fclose(fp);
}

static const idx_entry_t *find_tile(const char *key)
{
    int i;
    for (i = 0; i < g_idx_count; i++)
        if (strcmp(g_idx[i].key, key) == 0) return &g_idx[i];
    fprintf(stderr, "WARN: tile not found: %s\n", key);
    return NULL;
}

static void blit_key(SDL_Renderer *ren, const char *key, const SDL_Rect *dst,
                     unsigned char r, unsigned char g, unsigned char b, unsigned char a)
{
    const idx_entry_t *e = find_tile(key);
    SDL_Rect src;
    if (!e || !g_atlas[e->atlas]) return;
    src.x = e->col * TILE_PX;
    src.y = e->row * TILE_PX;
    src.w = TILE_PX;
    src.h = TILE_PX;
    SDL_SetTextureColorMod(g_atlas[e->atlas], r, g, b);
    SDL_SetTextureAlphaMod(g_atlas[e->atlas], a);
    SDL_RenderCopy(ren, g_atlas[e->atlas], &src, dst);
}

static void draw_text(SDL_Renderer *ren, TTF_Font *font, int x, int y, int col_idx, const char *txt)
{
    SDL_Color c;
    SDL_Surface *s;
    SDL_Texture *t;
    SDL_Rect dst;
    if (!txt || !txt[0]) return;
    c.r = PAL[col_idx].r; c.g = PAL[col_idx].g; c.b = PAL[col_idx].b; c.a = 255;
    s = TTF_RenderUTF8_Blended(font, txt, c);
    if (!s) return;
    t = SDL_CreateTextureFromSurface(ren, s);
    dst.x = x; dst.y = y; dst.w = s->w; dst.h = s->h;
    SDL_RenderCopy(ren, t, NULL, &dst);
    SDL_DestroyTexture(t);
    SDL_FreeSurface(s);
}

static void draw_pane_chrome(SDL_Renderer *ren, TTF_Font *chrome,
                             SDL_Rect frame, const char *title, const char *hint)
{
    int hh = 24;
    SDL_Rect hdr = { frame.x, frame.y, frame.w, hh };
    SDL_Rect body = { frame.x, frame.y + hh, frame.w, frame.h - hh };
    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_NONE);
    SDL_SetRenderDrawColor(ren, 0, 0, 0, 255);
    SDL_RenderFillRect(ren, &body);
    SDL_SetRenderDrawColor(ren, 20, 25, 35, 255);
    SDL_RenderFillRect(ren, &hdr);
    SDL_SetRenderDrawColor(ren, 42, 51, 68, 255);
    SDL_RenderDrawLine(ren, hdr.x, hdr.y + hh - 1, hdr.x + hdr.w - 1, hdr.y + hh - 1);
    draw_text(ren, chrome, hdr.x + 8, hdr.y + 4, (hint != NULL) ? C_LWHITE : C_SLATE, title);
    if (hint)
    {
        int hw = 0, hh2 = 0;
        TTF_SizeUTF8(chrome, hint, &hw, &hh2);
        draw_text(ren, chrome, hdr.x + hdr.w - hw - 8, hdr.y + 4, C_LDARK, hint);
    }
}

/* Shared 5-pane docked layout matching main-sdl2.c exact defaults */
static void draw_shared_workstation(SDL_Renderer *ren, TTF_Font *font, TTF_Font *chrome,
                                    const char *mode_hint, SDL_Rect *out_t0_body)
{
    int left_w = 896;
    int div = 2;
    int right_x = left_w + div;
    int right_w = WIN_W - right_x;
    int top_h = 560;
    int bot_y = top_h + div;
    int bot_h = WIN_H - bot_y;
    int r1_h = 258;
    int r2_y = r1_h + div;
    int r2_h = 228;
    int r3_y = r2_y + r2_h + div;
    int r3_h = WIN_H - r3_y;
    int lh = TTF_FontHeight(font);
    int y;

    SDL_Rect p0 = { 0, 0, left_w, top_h };
    SDL_Rect p1 = { right_x, 0, right_w, r1_h };
    SDL_Rect p2 = { right_x, r2_y, right_w, r2_h };
    SDL_Rect p3 = { right_x, r3_y, right_w, r3_h };
    SDL_Rect p4 = { 0, bot_y, left_w, bot_h };
    SDL_Rect s_v  = { left_w, 0, div, WIN_H };
    SDL_Rect s_h  = { 0, top_h, left_w, div };
    SDL_Rect s_r1 = { right_x, r1_h, right_w, div };
    SDL_Rect s_r2 = { right_x, r2_y + r2_h, right_w, div };

    SDL_SetRenderDrawColor(ren, 11, 14, 20, 255);
    SDL_RenderClear(ren);

    draw_pane_chrome(ren, chrome, p0, "CrawlBand", mode_hint);
    draw_pane_chrome(ren, chrome, p1, "Monsters", NULL);
    draw_pane_chrome(ren, chrome, p2, "Objects", NULL);
    draw_pane_chrome(ren, chrome, p3, "Equipment", NULL);
    draw_pane_chrome(ren, chrome, p4, "Messages", NULL);

    /* Splitters */
    SDL_SetRenderDrawColor(ren, 42, 51, 68, 255);
    SDL_RenderFillRect(ren, &s_v);
    SDL_RenderFillRect(ren, &s_h);
    SDL_RenderFillRect(ren, &s_r1);
    SDL_RenderFillRect(ren, &s_r2);

    /* Term 1: Monsters pane */
    y = p1.y + 28;
    draw_text(ren, font, p1.x + 8, y, C_LRED,    "D  Ancient Fire Dragon  [42% HP]"); y += lh + 2;
    draw_text(ren, font, p1.x + 8, y, C_YELLOW,  "p  Rift Lancer     [WINDUP BEAM!]"); y += lh + 2;
    draw_text(ren, font, p1.x + 8, y, C_YELLOW,  "g  Golem Forgemaster     [Unique]"); y += lh + 2;
    draw_text(ren, font, p1.x + 8, y, C_LGREEN,  "R  Venom-Shred Basilisk  [Shred2]"); y += lh + 2;
    draw_text(ren, font, p1.x + 8, y, C_SLATE,   "L  Master Lich           [Asleep]"); y += lh + 2;
    draw_text(ren, font, p1.x + 8, y, C_VIOLET,  "e  Null-Weave Orb    [Suppressor]"); y += lh + 4;
    draw_text(ren, font, p1.x + 8, y, C_LDARK,   "6 visible foes (2 lethal burst)");

    /* Term 2: Objects pane */
    y = p2.y + 28;
    draw_text(ren, font, p2.x + 8, y, C_YELLOW,  "[  Golem Plate 'Iron Bastion' (+)"); y += lh + 2;
    draw_text(ren, font, p2.x + 8, y, C_VIOLET,  "=  Ring of Starlight (+4,+12)    "); y += lh + 2;
    draw_text(ren, font, p2.x + 8, y, C_LBLUE,   "\\  Wizardstaff of the Archmage   "); y += lh + 2;
    draw_text(ren, font, p2.x + 8, y, C_LWHITE,  "!  Potion of Healing (x2)        "); y += lh + 2;
    draw_text(ren, font, p2.x + 8, y, C_LUMBER,  "?  Scroll of Warding             "); y += lh + 4;
    draw_text(ren, font, p2.x + 8, y, C_LDARK,   "Ctrl+F: Global Stash Search");

    /* Term 3: Equipment pane */
    y = p3.y + 28;
    draw_text(ren, font, p3.x + 8, y, C_YELLOW,  "a) Long Sword 'Ringil' (+22,+25) "); y += lh + 2;
    draw_text(ren, font, p3.x + 8, y, C_LBLUE,   "b) Shield of Bunkering [12,+16]  "); y += lh + 2;
    draw_text(ren, font, p3.x + 8, y, C_LWHITE,  "c) Chain Mail of Elvenkind [14]  "); y += lh + 2;
    draw_text(ren, font, p3.x + 8, y, C_YELLOW,  "d) Golem Helm 'Aegis Core' [Set] "); y += lh + 2;
    draw_text(ren, font, p3.x + 8, y, C_YELLOW,  "e) Golem Gauntlets 'Piston Fist' "); y += lh + 2;
    draw_text(ren, font, p3.x + 8, y, C_YELLOW,  "f) Golem Greaves 'Treadplate'    "); y += lh + 2;
    draw_text(ren, font, p3.x + 8, y, C_LGREEN,  "Set: Golem Panoply (3/4 Active)  ");

    /* Term 4: Messages pane */
    y = p4.y + 28;
    draw_text(ren, font, p4.x + 10, y, C_YELLOW, "Rift Lancer charges a devastating beam aimed at your square! Sidestep to dodge!"); y += lh + 2;
    draw_text(ren, font, p4.x + 10, y, C_LGREEN, "Your venomous strike shreds Venom-Shred Basilisk's poison resistance (x2)!"); y += lh + 2;
    draw_text(ren, font, p4.x + 10, y, C_LWHITE, "You hit the Ancient Fire Dragon for 142 damage. It looks badly wounded."); y += lh + 2;
    draw_text(ren, font, p4.x + 10, y, C_LBLUE,  "You feel the Golem Mech-Panoply (3/4) resonating (+25 AC, +3 STR/CON, Free Action)."); y += lh + 2;
    draw_text(ren, font, p4.x + 10, y, C_SLATE,  "Auto-pickup ignored 2 junk items. Press '!' in inventory to tune rules.");

    out_t0_body->x = p0.x;
    out_t0_body->y = p0.y + 24;
    out_t0_body->w = p0.w;
    out_t0_body->h = p0.h - 24;
}

static void draw_term0_hud(SDL_Renderer *ren, TTF_Font *font, SDL_Rect t0, const char *top_msg)
{
    int cw = 10;
    int ch = TTF_FontHeight(font);
    int sx = t0.x + t0.w - 132;
    int y = t0.y + ch + 4;

    /* Top message line */
    draw_text(ren, font, t0.x + 6, t0.y + 2, C_YELLOW, top_msg);

    /* Right 12-col Character Info sidebar */
    SDL_SetRenderDrawColor(ren, 28, 34, 48, 255);
    SDL_RenderDrawLine(ren, sx - 6, t0.y + ch + 2, sx - 6, t0.y + t0.h - ch - 4);

    draw_text(ren, font, sx, y, C_LBLUE,  "Torin"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LWHITE, "Dwarf"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LWHITE, "Warrior"); y += ch + 6;
    draw_text(ren, font, sx, y, C_SLATE,  "LEVEL    38"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LWHITE, "AU   184250"); y += ch + 6;
    draw_text(ren, font, sx, y, C_LGREEN, "STR:  18/140"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LWHITE, "INT:      15"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LWHITE, "WIS:      17"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LGREEN, "DEX:   18/90"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LGREEN, "CON:  18/160"); y += ch + 1;
    draw_text(ren, font, sx, y, C_SLATE,  "CHR:      14"); y += ch + 6;
    draw_text(ren, font, sx, y, C_LBLUE,  "AC:      148"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LGREEN, "HP:  782/810"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LBLUE,  "SP:    64/80"); y += ch + 6;
    draw_text(ren, font, sx, y, C_YELLOW, "Sustain:   2"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LGREEN, "Set:     3/4"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LRED,   "WINDUP ALERT"); y += ch + 6;
    draw_text(ren, font, sx, y, C_SLATE,  "Anti-Magic"); y += ch + 1;
    draw_text(ren, font, sx, y, C_LWHITE, "Depth: L45");

    /* Bottom status bar */
    (void)cw;
    draw_text(ren, font, t0.x + 8, t0.y + t0.h - ch - 2, C_LGREEN,
              "Fast (+12)   Hero   rFire:75%  rCold:75%  rAcid:50%  rPois:50%   [F10:Tiles]  [|:Atlas]  [^O:Explore]");
}

/* 23x15 tactical dungeon arena map */
static const char *DUN_MAP[15] = {
    "#######################",
    "#.......#..~~~..#.....#",
    "#.......#..~~~..#..>..#",
    "#..###..+.......+.....#",
    "#..#....#.......#.....#",
    "#..+....#.......###+###",
    "#.......#.............#",
    "###+#####.............#",
    "#.......+.............#",
    "#..,,,..#.....===.....#",
    "#..,,,..#.....===.....#",
    "#.......#.............#",
    "#.......#.............#",
    "#.......#.............#",
    "#######################"
};

static void draw_hover_card(SDL_Renderer *ren, TTF_Font *chrome, int x, int y)
{
    static const char *lines[6] = {
        "Rift Lancer",
        "HP: 640/640 (100%)   Speed: +10 (same)",
        "Status: VenomShred:2",
        "CHARGING WIND-UP BEAM! Sidestep to dodge!",
        "Max burst vs resists: 185 dmg (Caution)",
        "Right-click: Monster recall"
    };
    static const int cols[6] = { C_LRED, C_LWHITE, C_LUMBER, C_LRED, C_YELLOW, C_LDARK };
    SDL_Rect card = { x, y, 316, 128 };
    int i, lh = TTF_FontHeight(chrome) + 3;

    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(ren, 14, 18, 28, 238);
    SDL_RenderFillRect(ren, &card);
    SDL_SetRenderDrawColor(ren, 92, 120, 166, 240);
    SDL_RenderDrawRect(ren, &card);
    for (i = 0; i < 6; i++)
        draw_text(ren, chrome, card.x + 10, card.y + 8 + i * lh, cols[i], lines[i]);
}

static void render_scene_tiles_or_ascii(SDL_Renderer *ren, TTF_Font *font, TTF_Font *chrome,
                                        int tile_mode, const char *out_path)
{
    SDL_Rect t0;
    int ch = TTF_FontHeight(font);
    SDL_Rect map_px;
    int rx, ry;
    int tile_sz = 32;
    int ox, oy;

    draw_shared_workstation(ren, font, chrome,
        tile_mode ? "16pt  Tiles (F10)  Ctrl+/- Zoom  F11 Fullscreen"
                  : "16pt  ASCII (F10)  Ctrl+/- Zoom  F11 Fullscreen",
        &t0);

    draw_term0_hud(ren, font, t0,
        "Target: Ancient Fire Dragon [HP:42%  Fast+10  Burst~410 LETHAL!]  (Press * or click)");

    map_px.x = t0.x + 4;
    map_px.y = t0.y + ch + 4;
    map_px.w = t0.w - 146;
    map_px.h = t0.h - 2 * ch - 10;

    ox = map_px.x + (map_px.w - 23 * tile_sz) / 2;
    oy = map_px.y + (map_px.h - 15 * tile_sz) / 2;

    if (tile_mode)
    {
        for (ry = 0; ry < 15; ry++)
        {
            for (rx = 0; rx < 23; rx++)
            {
                char ch_m = DUN_MAP[ry][rx];
                SDL_Rect dst = { ox + rx * tile_sz, oy + ry * tile_sz, tile_sz, tile_sz };
                int dim = (rx < 8 && ry >= 8) ? 1 : 0; /* fog-of-war southwest room */
                unsigned char lr = dim ? 105 : 235;
                unsigned char lg = dim ? 115 : 235;
                unsigned char lb = dim ? 148 : 242;

                /* Layer 1: Terrain */
                if (ch_m == '#')
                    blit_key(ren, "dngn/wall_crypt", &dst, lr, lg, lb, 255);
                else if (ch_m == '+')
                    blit_key(ren, "dngn/door_open", &dst, lr, lg, lb, 255);
                else if (ch_m == '>')
                    blit_key(ren, "dngn/stair_down", &dst, lr, lg, lb, 255);
                else if (ch_m == '~')
                {
                    blit_key(ren, "dngn/floor_crypt", &dst, lr, lg, lb, 255);
                    blit_key(ren, "dngn/water_deep", &dst, lr, lg, lb, 205);
                    blit_key(ren, "misc/water_mask", &dst, lr, lg, lb, 72);
                }
                else if (ch_m == '=')
                {
                    blit_key(ren, "dngn/floor_crypt", &dst, lr, lg, lb, 255);
                    blit_key(ren, "dngn/lava_deep", &dst, 255, 220, 200, 232);
                    blit_key(ren, "misc/lava_mask", &dst, 255, 190, 140, 84);
                }
                else if (ch_m == ',')
                    blit_key(ren, "dngn/floor_ice", &dst, lr, lg, lb, 255);
                else
                    blit_key(ren, "dngn/floor_crypt", &dst, lr, lg, lb, 255);

                /* Layer 2: Floor items */
                if (rx == 19 && ry == 7)
                {
                    SDL_Rect g = { dst.x + 2, dst.y + 2, dst.w - 4, dst.h - 4 };
                    SDL_Rect s = { dst.x + dst.w - 14, dst.y + dst.h - 14, 14, 14 };
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 255, 224, 72, 64); SDL_RenderFillRect(ren, &g);
                    SDL_SetRenderDrawColor(ren, 255, 224, 72, 180); SDL_RenderDrawRect(ren, &g);
                    blit_key(ren, "item/armour_plate1", &dst, 255, 235, 165, 255);
                    blit_key(ren, "misc/stack_plus", &s, 255, 255, 255, 255);
                }
                else if (rx == 9 && ry == 11)
                {
                    SDL_Rect g = { dst.x + 2, dst.y + 2, dst.w - 4, dst.h - 4 };
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 198, 96, 255, 58); SDL_RenderFillRect(ren, &g);
                    SDL_SetRenderDrawColor(ren, 198, 96, 255, 165); SDL_RenderDrawRect(ren, &g);
                    blit_key(ren, "item/ring_urand_mage", &dst, 255, 255, 255, 255);
                }
                else if (rx == 10 && ry == 12)
                {
                    SDL_Rect g = { dst.x + 2, dst.y + 2, dst.w - 4, dst.h - 4 };
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 96, 196, 255, 52); SDL_RenderFillRect(ren, &g);
                    SDL_SetRenderDrawColor(ren, 96, 196, 255, 155); SDL_RenderDrawRect(ren, &g);
                    blit_key(ren, "item/staff_staff_artefact1", &dst, 255, 255, 255, 255);
                }
                else if (rx == 11 && ry == 6)
                    blit_key(ren, "item/potion_golden", &dst, 255, 255, 255, 255);
                else if (rx == 5 && ry == 11)
                    blit_key(ren, "item/gold_01", &dst, 150, 155, 175, 255);

                /* Layer 3 & 4: Actors + Status + HP Bars + Threat Rings */
                if (rx == 11 && ry == 8) /* Player Hero + 6-layer Paperdoll */
                {
                    blit_key(ren, "player/race_dwarf", &dst, 255, 255, 255, 255);
                    blit_key(ren, "player/boots_basic", &dst, 255, 255, 255, 255);
                    blit_key(ren, "player/cloak_magic", &dst, 255, 255, 255, 255);
                    blit_key(ren, "player/armor_plate", &dst, 255, 255, 255, 255);
                    blit_key(ren, "player/helm_iron", &dst, 255, 255, 255, 255);
                    blit_key(ren, "player/weapon_sword", &dst, 255, 255, 255, 255);
                    blit_key(ren, "player/shield_kite", &dst, 255, 255, 255, 255);
                }
                else if (rx == 16 && ry == 8) /* Rift Lancer charging wind-up beam */
                {
                    SDL_Rect ring = dst;
                    blit_key(ren, "mon/abyss_abyssal_acolyte", &dst, 255, 255, 255, 255);
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 235, 52, 52, 230); SDL_RenderDrawRect(ren, &ring);
                    ring.x++; ring.y++; ring.w -= 2; ring.h -= 2;
                    SDL_RenderDrawRect(ren, &ring);
                    SDL_SetRenderDrawColor(ren, 185, 215, 255, 160); SDL_RenderDrawRect(ren, &dst);
                }
                else if (rx == 14 && ry == 5) /* Ancient Fire Dragon (42% HP + target + lethal) */
                {
                    SDL_Rect bg = { dst.x + 2, dst.y + dst.h - 4, dst.w - 4, 3 };
                    SDL_Rect fg = { dst.x + 2, dst.y + dst.h - 4, (dst.w - 4) * 42 / 100, 3 };
                    blit_key(ren, "mon/dragons_fire_dragon", &dst, 255, 255, 255, 255);
                    blit_key(ren, "misc/cursor_red", &dst, 255, 255, 255, 235);
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 16, 16, 20, 220); SDL_RenderFillRect(ren, &bg);
                    SDL_SetRenderDrawColor(ren, 238, 198, 56, 250); SDL_RenderFillRect(ren, &fg);
                }
                else if (rx == 18 && ry == 7) /* Golem Forgemaster */
                {
                    SDL_Rect ring = dst;
                    blit_key(ren, "mon/humanoids_ironbound_mechanist", &dst, 255, 255, 255, 255);
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 240, 148, 38, 190); SDL_RenderDrawRect(ren, &ring);
                }
                else if (rx == 13 && ry == 7) /* Venom-Shred Basilisk */
                {
                    SDL_Rect b1 = { dst.x + dst.w - 14, dst.y, 14, 14 };
                    SDL_Rect b2 = { dst.x, dst.y, 14, 14 };
                    SDL_Rect bg = { dst.x + 2, dst.y + dst.h - 4, dst.w - 4, 3 };
                    SDL_Rect fg = { dst.x + 2, dst.y + dst.h - 4, (dst.w - 4) * 68 / 100, 3 };
                    blit_key(ren, "mon/animals_basilisk", &dst, 130, 242, 145, 255);
                    blit_key(ren, "misc/poison", &b1, 255, 255, 255, 255);
                    blit_key(ren, "misc/hasted", &b2, 255, 255, 255, 255);
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 16, 16, 20, 220); SDL_RenderFillRect(ren, &bg);
                    SDL_SetRenderDrawColor(ren, 64, 214, 96, 250); SDL_RenderFillRect(ren, &fg);
                }
                else if (rx == 5 && ry == 3) /* Sleeping Master Lich */
                {
                    SDL_Rect b1 = { dst.x + dst.w - 14, dst.y, 14, 14 };
                    blit_key(ren, "mon/undead_lich", &dst, 255, 255, 255, 255);
                    blit_key(ren, "misc/sleeping", &b1, 255, 255, 255, 255);
                }
                else if (rx == 18 && ry == 11) /* Known Invisible Ghost */
                {
                    blit_key(ren, "misc/invis_ghost", &dst, 220, 195, 255, 215);
                }

                /* M4 Telegraphed 1-Turn Wind-Up Beam Danger Tiles (11,8 .. 15,8) */
                if (ry == 8 && rx >= 11 && rx <= 15)
                {
                    SDL_Rect inner = { dst.x + 1, dst.y + 1, dst.w - 2, dst.h - 2 };
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 235, 36, 36, 108);
                    SDL_RenderFillRect(ren, &dst);
                    SDL_SetRenderDrawColor(ren, 255, 88, 64, 235);
                    SDL_RenderDrawRect(ren, &dst);
                    SDL_SetRenderDrawColor(ren, 255, 212, 76, 215);
                    SDL_RenderDrawRect(ren, &inner);
                }
            }
        }
    }
    else
    {
        /* Exact same scene in Crisp HiDPI ASCII (F10) */
        int cw = 18;
        int rh = 28;
        int ax0 = map_px.x + (map_px.w - 23 * cw) / 2;
        int ay0 = map_px.y + (map_px.h - 15 * rh) / 2;
        for (ry = 0; ry < 15; ry++)
        {
            for (rx = 0; rx < 23; rx++)
            {
                char ch_m = DUN_MAP[ry][rx];
                char glyph[2] = { ch_m, '\0' };
                int col = C_LWHITE;
                int dim = (rx < 8 && ry >= 8) ? 1 : 0;
                SDL_Rect cell = { ax0 + rx * cw, ay0 + ry * rh, cw, rh };

                if (ch_m == '#') { col = dim ? C_LDARK : C_SLATE; }
                else if (ch_m == '+') { col = C_UMBER; glyph[0] = '\''; }
                else if (ch_m == '>') { col = C_YELLOW; }
                else if (ch_m == '~') { col = C_BLUE; }
                else if (ch_m == '=') { col = C_LRED; glyph[0] = '~'; }
                else if (ch_m == ',') { col = C_LBLUE; glyph[0] = '.'; }
                else { col = dim ? C_LDARK : C_SLATE; }

                if (rx == 19 && ry == 7) { glyph[0] = '['; col = C_YELLOW; }
                else if (rx == 9 && ry == 11) { glyph[0] = '='; col = C_VIOLET; }
                else if (rx == 10 && ry == 12) { glyph[0] = '\\'; col = C_LBLUE; }
                else if (rx == 11 && ry == 6) { glyph[0] = '!'; col = C_YELLOW; }
                else if (rx == 5 && ry == 11) { glyph[0] = '$'; col = C_UMBER; }

                if (rx == 11 && ry == 8) { glyph[0] = '@'; col = C_WHITE; }
                else if (rx == 16 && ry == 8) { glyph[0] = 'p'; col = C_VIOLET; }
                else if (rx == 14 && ry == 5) { glyph[0] = 'D'; col = C_LRED; }
                else if (rx == 18 && ry == 7) { glyph[0] = 'g'; col = C_YELLOW; }
                else if (rx == 13 && ry == 7) { glyph[0] = 'R'; col = C_LGREEN; }
                else if (rx == 5 && ry == 3) { glyph[0] = 'L'; col = C_LBLUE; }
                else if (rx == 18 && ry == 11) { glyph[0] = '?'; col = C_VIOLET; }

                /* ASCII Wind-Up Beam danger cell overlay */
                if (ry == 8 && rx >= 11 && rx <= 15)
                {
                    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_BLEND);
                    SDL_SetRenderDrawColor(ren, 235, 36, 36, 108);
                    SDL_RenderFillRect(ren, &cell);
                    SDL_SetRenderDrawColor(ren, 255, 200, 68, 225);
                    SDL_RenderDrawRect(ren, &cell);
                }

                draw_text(ren, font, cell.x + 3, cell.y + 4, col, glyph);
            }
        }
    }

    /* Floating GPU Hover Tooltip over Rift Lancer (positioned cleanly in bottom-right) */
    draw_hover_card(ren, chrome, ox + 12 * tile_sz + 10, oy + 10 * tile_sz + 8);

    SDL_RenderPresent(ren);
    if (save_png(ren, out_path) != 0) exit(2);
}

static void render_scene_gear_diff(SDL_Renderer *ren, TTF_Font *font, TTF_Font *chrome,
                                   const char *out_path)
{
    SDL_Rect t0;
    int lh = TTF_FontHeight(font) + 2;
    int x, y;
    SDL_Rect modal;

    draw_shared_workstation(ren, font, chrome,
        "16pt  Tiles (F10)  Ctrl+/- Zoom  F11 Fullscreen", &t0);

    draw_term0_hud(ren, font, t0, "Inspecting floor item -- Press ESC to return to map");

    /* Crisp dark modal overlay inside Term 0 (showing map_overlay = TRUE text legibility!) */
    modal.x = t0.x + 12;
    modal.y = t0.y + 26;
    modal.w = t0.w - 154;
    modal.h = t0.h - 56;
    SDL_SetRenderDrawBlendMode(ren, SDL_BLENDMODE_NONE);
    SDL_SetRenderDrawColor(ren, 8, 11, 17, 255);
    SDL_RenderFillRect(ren, &modal);
    SDL_SetRenderDrawColor(ren, 62, 82, 116, 255);
    SDL_RenderDrawRect(ren, &modal);

    x = modal.x + 16;
    y = modal.y + 12;

    draw_text(ren, font, x, y, C_YELLOW, "The Golem Plate 'Iron Bastion' (+18,+14) [38,+24] (+3)"); y += lh + 4;
    draw_text(ren, font, x, y, C_LWHITE, "A towering chassis of riveted dwarven adamant forged by the"); y += lh;
    draw_text(ren, font, x, y, C_LWHITE, "Golem Forgemaster. Its plates lock into a complete battle rig."); y += lh + 6;

    draw_text(ren, font, x, y, C_LBLUE,  "=== Simulated Equip Comparison (vs. Chain Mail of Elvenkind) ==="); y += lh + 2;
    draw_text(ren, font, x, y, C_LGREEN, "  AC: +42 (148 -> 190)    Max HP: +100 (810 -> 910)    Speed: +5"); y += lh;
    draw_text(ren, font, x, y, C_LGREEN, "  Stats: +3 STR, +3 CON   Melee: +18 To-Hit, +14 To-Dam"); y += lh;
    draw_text(ren, font, x, y, C_LGREEN, "  Gains: +rAcid (50% -> 75%), +rShards (50% -> 75%), Stun/Cut Imm"); y += lh;
    draw_text(ren, font, x, y, C_LRED,   "  Warning: [LOSES COVERAGE] Stealth -3 (5 -> 2)"); y += lh + 8;

    draw_text(ren, font, x, y, C_YELLOW, "=== Artifact Set: Golem Mech-Panoply (3/4 equipped -> 4/4!) ==="); y += lh + 2;
    draw_text(ren, font, x, y, C_LGREEN, "  [Equipped] Golem Helm 'Aegis Core'           (Head)"); y += lh;
    draw_text(ren, font, x, y, C_YELLOW, "  [Inspect ] Golem Plate 'Iron Bastion'        (Body Armor)"); y += lh;
    draw_text(ren, font, x, y, C_LGREEN, "  [Equipped] Golem Gauntlets 'Piston Fist'     (Hands)"); y += lh;
    draw_text(ren, font, x, y, C_LGREEN, "  [Equipped] Golem Greaves 'Treadplate'        (Feet)"); y += lh + 4;
    draw_text(ren, font, x, y, C_LGREEN, "  (2pc) ACTIVE: +25 AC, Resistance to Shards"); y += lh;
    draw_text(ren, font, x, y, C_LGREEN, "  (3pc) ACTIVE: +3 STR, +3 CON, Free Action"); y += lh;
    draw_text(ren, font, x, y, C_YELLOW, "  (4pc) UNLOCKS: +60 AC, +100 Max HP, Stun/Cut Immunity, +5 Speed"); y += lh + 8;

    draw_text(ren, font, x, y, C_SLATE,  "Properties: Resist Acid, Elec, Fire, Cold, Shards; Hold Life;"); y += lh;
    draw_text(ren, font, x, y, C_SLATE,  "            Sustain STR/CON; Cannot be harmed by acid/fire."); y += lh + 8;
    draw_text(ren, font, x, y, C_LDARK,  "[w:Wield & Equip   !:Ignore Rule   ESC:Close Inspect]");

    SDL_RenderPresent(ren);
    if (save_png(ren, out_path) != 0) exit(2);
}

int main(int argc, char **argv)
{
    SDL_Window *win;
    SDL_Renderer *ren;
    TTF_Font *font, *chrome;
    const char *lib_dir;
    const char *out_dir;
    char path[1024];
    static const char *anames[5] = {
        "atlas_dngn.png", "atlas_mon.png", "atlas_item.png", "atlas_player.png", "atlas_misc.png"
    };
    int i;

    if (argc < 3) { fprintf(stderr, "Usage: %s <lib_dir> <out_dir>\n", argv[0]); return 1; }
    lib_dir = argv[1];
    out_dir = argv[2];

    SDL_SetMainReady();
    if (SDL_Init(SDL_INIT_VIDEO) != 0) { fprintf(stderr, "SDL_Init: %s\n", SDL_GetError()); return 1; }
    if (TTF_Init() != 0) { fprintf(stderr, "TTF_Init: %s\n", TTF_GetError()); return 1; }

    win = SDL_CreateWindow("CrawlBand", 0, 0, WIN_W, WIN_H, SDL_WINDOW_HIDDEN);
    ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!win || !ren) { fprintf(stderr, "Renderer failed\n"); return 1; }

    snprintf(path, sizeof(path), "%s/xtra/font/LiberationMono-Regular.ttf", lib_dir);
    font = TTF_OpenFont(path, 14);
    chrome = TTF_OpenFont(path, 12);
    if (!font || !chrome) { fprintf(stderr, "Font open failed: %s\n", path); return 1; }
    TTF_SetFontHinting(font, TTF_HINTING_LIGHT);
    TTF_SetFontHinting(chrome, TTF_HINTING_LIGHT);

    snprintf(path, sizeof(path), "%s/xtra/dcss32/tiles_index.txt", lib_dir);
    load_index(path);

    for (i = 0; i < 5; i++)
    {
        snprintf(path, sizeof(path), "%s/xtra/dcss32/%s", lib_dir, anames[i]);
        g_atlas[i] = load_png(ren, path);
        if (!g_atlas[i]) return 1;
    }

    snprintf(path, sizeof(path), "%s/crawlband-tiles.png", out_dir);
    render_scene_tiles_or_ascii(ren, font, chrome, 1, path);

    snprintf(path, sizeof(path), "%s/crawlband-ascii.png", out_dir);
    render_scene_tiles_or_ascii(ren, font, chrome, 0, path);

    snprintf(path, sizeof(path), "%s/crawlband-gear-diff.png", out_dir);
    render_scene_gear_diff(ren, font, chrome, path);

    for (i = 0; i < 5; i++) if (g_atlas[i]) SDL_DestroyTexture(g_atlas[i]);
    free(g_idx);
    TTF_CloseFont(chrome);
    TTF_CloseFont(font);
    SDL_DestroyRenderer(ren);
    SDL_DestroyWindow(win);
    TTF_Quit();
    SDL_Quit();
    return 0;
}
'''


def main() -> int:
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    lib_dir = os.path.join(repo, "lib")
    site_dir = os.path.join(repo, "site", "assets", "screenshots")
    docs_dir = os.path.join(repo, "docs", "screenshots")
    os.makedirs(site_dir, exist_ok=True)
    os.makedirs(docs_dir, exist_ok=True)

    cflags = subprocess.check_output(
        ["pkg-config", "--cflags", "sdl2", "SDL2_ttf", "libpng"], text=True
    ).split()
    libs = subprocess.check_output(
        ["pkg-config", "--libs", "sdl2", "SDL2_ttf", "libpng"], text=True
    ).split()

    with tempfile.TemporaryDirectory(prefix="cb-shot-") as tmp:
        c_path = os.path.join(tmp, "render_shots.c")
        bin_path = os.path.join(tmp, "render_shots")
        with open(c_path, "w", encoding="ascii") as fp:
            fp.write(C_RENDERER)

        cmd = ["cc", "-std=c99", "-O2", "-Wall", c_path, *cflags, *libs, "-o", bin_path]
        subprocess.run(cmd, check=True)

        env = os.environ.copy()
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_RENDER_DRIVER"] = "software"
        subprocess.run([bin_path, lib_dir, site_dir], env=env, check=True)

    names = ["crawlband-tiles.png", "crawlband-ascii.png", "crawlband-gear-diff.png"]
    for name in names:
        src = os.path.join(site_dir, name)
        dst = os.path.join(docs_dir, name)
        shutil.copy2(src, dst)
        sz = os.path.getsize(src)
        print(f"OK: {name} ({sz:,} bytes) -> site/assets/screenshots/ & docs/screenshots/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
