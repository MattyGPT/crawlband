/* File: sdl2-tiles.c */

/*
 * CrawlBand M3: SDL2 5-Layer CC0 32x32 Tile Atlas Loader & GPU Renderer
 *
 * Copyright (c) 2026 CrawlBand contributors.
 *
 * This file may be redistributed under the terms of the GNU General Public
 * License, version 2 or (at your option) any later version.
 */

#include "angband.h"

#ifdef USE_SDL2

#include <SDL.h>
#include <stdint.h>
#include <ctype.h>
#include "str-map.h"
#include "sdl2-tiles.h"
#include "sdl2-vfx.h"

#ifdef HAVE_LIBPNG
#include <png.h>
#endif

#define TILE_CELL_PX     32

#define TILE_MAX_FEAT    512
#define TILE_MAX_TVAL    128
#define TILE_MAX_SVAL    128
#define TILE_MAX_ART     1024
#define TILE_MAX_MON     2048
#define TILE_MAX_RACE    128
#define TILE_MAX_BRANCH  64

typedef struct tile_ref_t
{
    byte valid;
    byte atlas_id;
    u16b col;
    u16b row;
} tile_ref_t;

typedef struct tile_map_entry_t
{
    tile_ref_t ref;
    byte r;
    byte g;
    byte b;
} tile_map_entry_t;

typedef struct branch_theme_t
{
    tile_map_entry_t floor_tile;
    tile_map_entry_t wall_tile;
} branch_theme_t;

typedef struct sdl2_tiles_state_t
{
    bool loaded;
    SDL_Texture *atlases[TILE_ATLAS_COUNT];
    int atlas_w[TILE_ATLAS_COUNT];
    int atlas_h[TILE_ATLAS_COUNT];

    /* O(1) mapping tables populated from lib/pref/tiles-dcss32.prf */
    tile_map_entry_t *feat_map;    /* [TILE_MAX_FEAT] */
    tile_map_entry_t *item_map;    /* [TILE_MAX_TVAL * TILE_MAX_SVAL] */
    tile_map_entry_t *art_map;     /* [TILE_MAX_ART] */
    tile_map_entry_t *mon_map;     /* [TILE_MAX_MON] */
    tile_map_entry_t *race_map;    /* [TILE_MAX_RACE] */
    branch_theme_t   *branch_map;  /* [TILE_MAX_BRANCH] */

    /* Cached fallback tiles */
    tile_ref_t fallback_floor;
    tile_ref_t fallback_wall;
    tile_ref_t fallback_item;
    tile_ref_t fallback_mon;
    tile_ref_t fallback_player;

    /* Canonical misc/... badges & overlays (Atlas 4) */
    tile_ref_t misc_sleeping;
    tile_ref_t misc_unaware;
    tile_ref_t misc_fleeing;
    tile_ref_t misc_confused;
    tile_ref_t misc_blind;
    tile_ref_t misc_hasted;
    tile_ref_t misc_slowed;
    tile_ref_t misc_friendly;
    tile_ref_t misc_summoned;
    tile_ref_t misc_poison;
    tile_ref_t misc_stunned;
    tile_ref_t misc_cursor;
    tile_ref_t misc_cursor_red;
    tile_ref_t misc_cursor_green;
    tile_ref_t misc_stack_plus;
    tile_ref_t misc_invis_ghost;
    tile_ref_t misc_water_mask;
    tile_ref_t misc_lava_mask;
    tile_ref_t misc_fx_bolt;
    tile_ref_t misc_fx_fire;
    tile_ref_t misc_fx_cold;
    tile_ref_t misc_fx_elec;
    tile_ref_t misc_fx_poison;
    tile_ref_t misc_fx_magic;

    /* Canonical player/... paperdoll overlays (Atlas 3) */
    tile_ref_t pd_armor[6];
    tile_ref_t pd_cloak[3];
    tile_ref_t pd_helm[4];
    tile_ref_t pd_weapon[7];
    tile_ref_t pd_shield[4];
    tile_ref_t pd_boots[2];
} sdl2_tiles_state_t;

static sdl2_tiles_state_t ts;

static cptr tile_atlas_names[TILE_ATLAS_COUNT] =
{
    "atlas_dngn.png",
    "atlas_mon.png",
    "atlas_item.png",
    "atlas_player.png",
    "atlas_misc.png",
    "atlas_custom.png"
};


#ifdef HAVE_LIBPNG

typedef struct png_read_ctx_t
{
    FILE *fp;
    png_structp png;
    png_infop info;
    unsigned char *pixels;
    png_bytep *row_ptrs;
    png_uint_32 width;
    png_uint_32 height;
} png_read_ctx_t;

static bool png_decode_rgba(cptr path, png_read_ctx_t *ctx)
{
    unsigned char sig[8];
    int bit_depth;
    int color_type;
    png_uint_32 y;

    ctx->fp = fopen(path, "rb");
    if (!ctx->fp) return FALSE;

    if (fread(sig, 1, 8, ctx->fp) != 8 || png_sig_cmp(sig, 0, 8) != 0)
        return FALSE;

    ctx->png = png_create_read_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    if (!ctx->png) return FALSE;

    ctx->info = png_create_info_struct(ctx->png);
    if (!ctx->info) return FALSE;

    if (setjmp(png_jmpbuf(ctx->png)))
        return FALSE;

    png_init_io(ctx->png, ctx->fp);
    png_set_sig_bytes(ctx->png, 8);
    png_read_info(ctx->png, ctx->info);

    ctx->width = png_get_image_width(ctx->png, ctx->info);
    ctx->height = png_get_image_height(ctx->png, ctx->info);
    bit_depth = png_get_bit_depth(ctx->png, ctx->info);
    color_type = png_get_color_type(ctx->png, ctx->info);

    if (ctx->width == 0 || ctx->height == 0 || ctx->width > 16384 || ctx->height > 16384)
        return FALSE;

    if (bit_depth == 16)
        png_set_strip_16(ctx->png);
    if (color_type == PNG_COLOR_TYPE_PALETTE)
        png_set_palette_to_rgb(ctx->png);
    if (color_type == PNG_COLOR_TYPE_GRAY && bit_depth < 8)
        png_set_expand_gray_1_2_4_to_8(ctx->png);
    if (png_get_valid(ctx->png, ctx->info, PNG_INFO_tRNS))
        png_set_tRNS_to_alpha(ctx->png);
    if (color_type == PNG_COLOR_TYPE_RGB ||
        color_type == PNG_COLOR_TYPE_GRAY ||
        color_type == PNG_COLOR_TYPE_PALETTE)
        png_set_filler(ctx->png, 0xFF, PNG_FILLER_AFTER);
    if (color_type == PNG_COLOR_TYPE_GRAY ||
        color_type == PNG_COLOR_TYPE_GRAY_ALPHA)
        png_set_gray_to_rgb(ctx->png);

    png_read_update_info(ctx->png, ctx->info);

    ctx->pixels = (unsigned char *)malloc((size_t)ctx->width * (size_t)ctx->height * 4u);
    ctx->row_ptrs = (png_bytep *)malloc((size_t)ctx->height * sizeof(png_bytep));
    if (!ctx->pixels || !ctx->row_ptrs)
        return FALSE;

    for (y = 0; y < ctx->height; y++)
        ctx->row_ptrs[y] = ctx->pixels + (size_t)y * (size_t)ctx->width * 4u;

    png_read_image(ctx->png, ctx->row_ptrs);
    png_read_end(ctx->png, NULL);
    return TRUE;
}

static SDL_Texture *sdl2_load_png_texture(SDL_Renderer *renderer, cptr path, int *out_w, int *out_h)
{
    png_read_ctx_t ctx;
    SDL_Surface *surf = NULL;
    SDL_Texture *tex = NULL;

    (void)WIPE(&ctx, png_read_ctx_t);

    if (png_decode_rgba(path, &ctx))
    {
        surf = SDL_CreateRGBSurfaceWithFormatFrom(
            ctx.pixels,
            (int)ctx.width,
            (int)ctx.height,
            32,
            (int)(ctx.width * 4u),
            SDL_PIXELFORMAT_RGBA32);
        if (surf)
        {
            tex = SDL_CreateTextureFromSurface(renderer, surf);
            if (tex)
            {
                SDL_SetTextureBlendMode(tex, SDL_BLENDMODE_BLEND);
#if SDL_VERSION_ATLEAST(2, 0, 12)
                SDL_SetTextureScaleMode(tex, SDL_ScaleModeNearest);
#endif
                if (out_w) *out_w = (int)ctx.width;
                if (out_h) *out_h = (int)ctx.height;
            }
            SDL_FreeSurface(surf);
        }
    }

    if (ctx.png)
        png_destroy_read_struct(&ctx.png, ctx.info ? &ctx.info : NULL, NULL);
    if (ctx.fp)
        fclose(ctx.fp);
    free(ctx.row_ptrs);
    free(ctx.pixels);
    return tex;
}

#endif /* HAVE_LIBPNG */


/*** Index & PRF Parsing Helpers ***/

static void parse_hex_rgb(cptr hex, byte *r, byte *g, byte *b)
{
    unsigned int val = 0xFFFFFFu;

    if (hex && strlen(hex) >= 6)
    {
        char *endp = NULL;
        unsigned long parsed = strtoul(hex, &endp, 16);
        if (endp && (endp - hex) >= 6)
            val = (unsigned int)(parsed & 0xFFFFFFu);
    }

    *r = (byte)((val >> 16) & 0xFFu);
    *g = (byte)((val >> 8) & 0xFFu);
    *b = (byte)(val & 0xFFu);
}

static void trim_line(char *s)
{
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == '\n' || s[len - 1] == '\r' || s[len - 1] == ' ' || s[len - 1] == '\t'))
        s[--len] = '\0';
}

static tile_ref_t lookup_tile_key(str_map_ptr idx_map, const tile_ref_t *pool, int pool_len, cptr key)
{
    tile_ref_t empty;
    void *found;
    int idx;

    (void)WIPE(&empty, tile_ref_t);
    if (!idx_map || !key || !key[0]) return empty;

    found = str_map_find(idx_map, key);
    if (!found) return empty;

    idx = (int)((intptr_t)found) - 1;
    if (idx < 0 || idx >= pool_len) return empty;
    return pool[idx];
}

static bool load_tiles_index(cptr path, str_map_ptr idx_map, tile_ref_t **out_pool, int *out_count)
{
    FILE *fp;
    char line[256];
    tile_ref_t *pool = NULL;
    int cap = 1024;
    int count = 0;

    fp = fopen(path, "r");
    if (!fp) return FALSE;

    pool = (tile_ref_t *)calloc((size_t)cap, sizeof(tile_ref_t));
    if (!pool)
    {
        fclose(fp);
        return FALSE;
    }

    while (fgets(line, sizeof(line), fp))
    {
        char key[80];
        int atlas_id = -1;
        int col = -1;
        int row = -1;
        char *p = line;

        trim_line(line);
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '\0' || *p == '#') continue;

        if (sscanf(p, "%79s %d %d %d", key, &atlas_id, &col, &row) != 4)
            continue;
        if (atlas_id < 0 || atlas_id >= TILE_ATLAS_COUNT) continue;
        if (col < 0 || row < 0) continue;
        if ((col + 1) * TILE_CELL_PX > ts.atlas_w[atlas_id] ||
            (row + 1) * TILE_CELL_PX > ts.atlas_h[atlas_id])
            continue;

        if (count >= cap)
        {
            int new_cap = cap * 2;
            tile_ref_t *grown = (tile_ref_t *)realloc(pool, (size_t)new_cap * sizeof(tile_ref_t));
            if (!grown) break;
            pool = grown;
            cap = new_cap;
        }

        pool[count].valid = 1;
        pool[count].atlas_id = (byte)atlas_id;
        pool[count].col = (u16b)col;
        pool[count].row = (u16b)row;
        count++;

        str_map_add(idx_map, key, (void *)(intptr_t)count);
    }

    fclose(fp);
    *out_pool = pool;
    *out_count = count;
    return (count > 0) ? TRUE : FALSE;
}

static bool load_tiles_prf(cptr path, str_map_ptr idx_map, const tile_ref_t *pool, int pool_len)
{
    FILE *fp;
    char line[256];
    int mapped = 0;

    fp = fopen(path, "r");
    if (!fp) return FALSE;

    while (fgets(line, sizeof(line), fp))
    {
        char *p = line;
        char *tok[8];
        int ntok = 0;
        char *cur;

        trim_line(line);
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '\0' || *p == '#') continue;

        cur = p;
        while (ntok < 7)
        {
            char *colon = strchr(cur, ':');
            tok[ntok++] = cur;
            if (!colon) break;
            *colon = '\0';
            cur = colon + 1;
        }

        if (ntok >= 4 && tok[0][0] == 'F' && tok[0][1] == '\0')
        {
            int fid = atoi(tok[1]);
            tile_ref_t ref = lookup_tile_key(idx_map, pool, pool_len, tok[2]);
            if (fid >= 0 && fid < TILE_MAX_FEAT && ref.valid)
            {
                ts.feat_map[fid].ref = ref;
                parse_hex_rgb(tok[3], &ts.feat_map[fid].r, &ts.feat_map[fid].g, &ts.feat_map[fid].b);
                mapped++;
            }
        }
        else if (ntok >= 5 && tok[0][0] == 'K' && tok[0][1] == '\0')
        {
            int tval = atoi(tok[1]);
            int sval = atoi(tok[2]);
            tile_ref_t ref = lookup_tile_key(idx_map, pool, pool_len, tok[3]);
            if (tval >= 0 && tval < TILE_MAX_TVAL && sval >= 0 && sval < TILE_MAX_SVAL && ref.valid)
            {
                int slot = tval * TILE_MAX_SVAL + sval;
                ts.item_map[slot].ref = ref;
                parse_hex_rgb(tok[4], &ts.item_map[slot].r, &ts.item_map[slot].g, &ts.item_map[slot].b);
                mapped++;
            }
        }
        else if (ntok >= 4 && tok[0][0] == 'A' && tok[0][1] == '\0')
        {
            int a_idx = atoi(tok[1]);
            if (a_idx > 0 && a_idx < TILE_MAX_ART)
            {
                if (ntok >= 5 && isdigit((unsigned char)tok[2][0]))
                {
                    /* Numeric form: A:<id>:<atlas>:<col>:<row>[:<tint_hex>] */
                    int aid = atoi(tok[2]);
                    int col = atoi(tok[3]);
                    int row = atoi(tok[4]);
                    if (aid >= 0 && aid < TILE_ATLAS_COUNT && col >= 0 && row >= 0 &&
                        (col + 1) * TILE_CELL_PX <= ts.atlas_w[aid] &&
                        (row + 1) * TILE_CELL_PX <= ts.atlas_h[aid])
                    {
                        ts.art_map[a_idx].ref.valid = 1;
                        ts.art_map[a_idx].ref.atlas_id = (byte)aid;
                        ts.art_map[a_idx].ref.col = (u16b)col;
                        ts.art_map[a_idx].ref.row = (u16b)row;
                        parse_hex_rgb(ntok >= 6 ? tok[5] : "FFFFFF",
                            &ts.art_map[a_idx].r, &ts.art_map[a_idx].g, &ts.art_map[a_idx].b);
                        mapped++;
                    }
                }
                else
                {
                    /* Standard key form: A:<id>:<tile_key>:<tint_hex> */
                    tile_ref_t ref = lookup_tile_key(idx_map, pool, pool_len, tok[2]);
                    if (ref.valid)
                    {
                        ts.art_map[a_idx].ref = ref;
                        parse_hex_rgb(tok[3],
                            &ts.art_map[a_idx].r, &ts.art_map[a_idx].g, &ts.art_map[a_idx].b);
                        mapped++;
                    }
                }
            }
        }
        else if (ntok >= 4 && tok[0][0] == 'R' && tok[0][1] == '\0')
        {
            int r_idx = atoi(tok[1]);
            tile_ref_t ref = lookup_tile_key(idx_map, pool, pool_len, tok[2]);
            if (r_idx >= 0 && r_idx < TILE_MAX_MON && ref.valid)
            {
                ts.mon_map[r_idx].ref = ref;
                parse_hex_rgb(tok[3], &ts.mon_map[r_idx].r, &ts.mon_map[r_idx].g, &ts.mon_map[r_idx].b);
                mapped++;
            }
        }
        else if (ntok >= 4 && tok[0][0] == 'P' && tok[0][1] == '\0')
        {
            int race_id = atoi(tok[1]);
            tile_ref_t ref = lookup_tile_key(idx_map, pool, pool_len, tok[2]);
            if (race_id >= 0 && race_id < TILE_MAX_RACE && ref.valid)
            {
                ts.race_map[race_id].ref = ref;
                parse_hex_rgb(tok[3], &ts.race_map[race_id].r, &ts.race_map[race_id].g, &ts.race_map[race_id].b);
                mapped++;
            }
        }
        else if (ntok >= 6 && tok[0][0] == 'B' && tok[0][1] == '\0')
        {
            int dun_id = atoi(tok[1]);
            if (dun_id >= 0 && dun_id < TILE_MAX_BRANCH)
            {
                tile_ref_t fref = lookup_tile_key(idx_map, pool, pool_len, tok[2]);
                tile_ref_t wref = lookup_tile_key(idx_map, pool, pool_len, tok[3]);
                if (fref.valid)
                {
                    ts.branch_map[dun_id].floor_tile.ref = fref;
                    parse_hex_rgb(tok[4],
                        &ts.branch_map[dun_id].floor_tile.r,
                        &ts.branch_map[dun_id].floor_tile.g,
                        &ts.branch_map[dun_id].floor_tile.b);
                }
                if (wref.valid)
                {
                    ts.branch_map[dun_id].wall_tile.ref = wref;
                    parse_hex_rgb(tok[5],
                        &ts.branch_map[dun_id].wall_tile.r,
                        &ts.branch_map[dun_id].wall_tile.g,
                        &ts.branch_map[dun_id].wall_tile.b);
                }
                mapped++;
            }
        }
    }

    fclose(fp);
    return (mapped > 0) ? TRUE : FALSE;
}

static void bind_canonical_keys(str_map_ptr idx_map, const tile_ref_t *pool, int pool_len)
{
    /* Fallbacks */
    ts.fallback_floor  = lookup_tile_key(idx_map, pool, pool_len, "dngn/floor_stone");
    ts.fallback_wall   = lookup_tile_key(idx_map, pool, pool_len, "dngn/wall_stone");
    ts.fallback_item   = lookup_tile_key(idx_map, pool, pool_len, "item/gold_01");
    ts.fallback_mon    = lookup_tile_key(idx_map, pool, pool_len, "misc/invis_ghost");
    ts.fallback_player = ts.race_map ? ts.race_map[0].ref : ts.fallback_mon;

    /* Canonical misc/... badges (Atlas 4) */
    ts.misc_sleeping     = lookup_tile_key(idx_map, pool, pool_len, "misc/sleeping");
    ts.misc_unaware      = lookup_tile_key(idx_map, pool, pool_len, "misc/unaware");
    ts.misc_fleeing      = lookup_tile_key(idx_map, pool, pool_len, "misc/fleeing");
    ts.misc_confused     = lookup_tile_key(idx_map, pool, pool_len, "misc/confused");
    ts.misc_blind        = lookup_tile_key(idx_map, pool, pool_len, "misc/blind");
    ts.misc_hasted       = lookup_tile_key(idx_map, pool, pool_len, "misc/hasted");
    ts.misc_slowed       = lookup_tile_key(idx_map, pool, pool_len, "misc/slowed");
    ts.misc_friendly     = lookup_tile_key(idx_map, pool, pool_len, "misc/friendly");
    ts.misc_summoned     = lookup_tile_key(idx_map, pool, pool_len, "misc/summoned");
    ts.misc_poison       = lookup_tile_key(idx_map, pool, pool_len, "misc/poison");
    ts.misc_stunned      = lookup_tile_key(idx_map, pool, pool_len, "misc/stunned");
    ts.misc_cursor       = lookup_tile_key(idx_map, pool, pool_len, "misc/cursor");
    ts.misc_cursor_red   = lookup_tile_key(idx_map, pool, pool_len, "misc/cursor_red");
    ts.misc_cursor_green = lookup_tile_key(idx_map, pool, pool_len, "misc/cursor_green");
    ts.misc_stack_plus   = lookup_tile_key(idx_map, pool, pool_len, "misc/stack_plus");
    ts.misc_invis_ghost  = lookup_tile_key(idx_map, pool, pool_len, "misc/invis_ghost");
    ts.misc_water_mask   = lookup_tile_key(idx_map, pool, pool_len, "misc/water_mask");
    ts.misc_lava_mask    = lookup_tile_key(idx_map, pool, pool_len, "misc/lava_mask");
    ts.misc_fx_bolt      = lookup_tile_key(idx_map, pool, pool_len, "misc/fx_bolt");
    ts.misc_fx_fire      = lookup_tile_key(idx_map, pool, pool_len, "misc/fx_fire");
    ts.misc_fx_cold      = lookup_tile_key(idx_map, pool, pool_len, "misc/fx_cold");
    ts.misc_fx_elec      = lookup_tile_key(idx_map, pool, pool_len, "misc/fx_elec");
    ts.misc_fx_poison    = lookup_tile_key(idx_map, pool, pool_len, "misc/fx_poison");
    ts.misc_fx_magic     = lookup_tile_key(idx_map, pool, pool_len, "misc/fx_magic");

    /* Canonical player/... paperdoll layers (Atlas 3) */
    ts.pd_armor[PAPERDOLL_ARMOR_ROBE]    = lookup_tile_key(idx_map, pool, pool_len, "player/armor_robe");
    ts.pd_armor[PAPERDOLL_ARMOR_LEATHER] = lookup_tile_key(idx_map, pool, pool_len, "player/armor_leather");
    ts.pd_armor[PAPERDOLL_ARMOR_CHAIN]   = lookup_tile_key(idx_map, pool, pool_len, "player/armor_chain");
    ts.pd_armor[PAPERDOLL_ARMOR_PLATE]   = lookup_tile_key(idx_map, pool, pool_len, "player/armor_plate");
    ts.pd_armor[PAPERDOLL_ARMOR_DRAGON]  = lookup_tile_key(idx_map, pool, pool_len, "player/armor_dragon");

    ts.pd_cloak[PAPERDOLL_CLOAK_BASIC]   = lookup_tile_key(idx_map, pool, pool_len, "player/cloak_basic");
    ts.pd_cloak[PAPERDOLL_CLOAK_MAGIC]   = lookup_tile_key(idx_map, pool, pool_len, "player/cloak_magic");

    ts.pd_helm[PAPERDOLL_HELM_CAP]       = lookup_tile_key(idx_map, pool, pool_len, "player/helm_cap");
    ts.pd_helm[PAPERDOLL_HELM_IRON]      = lookup_tile_key(idx_map, pool, pool_len, "player/helm_iron");
    ts.pd_helm[PAPERDOLL_HELM_CROWN]     = lookup_tile_key(idx_map, pool, pool_len, "player/helm_crown");

    ts.pd_weapon[PAPERDOLL_WEAPON_SWORD]   = lookup_tile_key(idx_map, pool, pool_len, "player/weapon_sword");
    ts.pd_weapon[PAPERDOLL_WEAPON_AXE]     = lookup_tile_key(idx_map, pool, pool_len, "player/weapon_axe");
    ts.pd_weapon[PAPERDOLL_WEAPON_POLEARM] = lookup_tile_key(idx_map, pool, pool_len, "player/weapon_polearm");
    ts.pd_weapon[PAPERDOLL_WEAPON_MACE]    = lookup_tile_key(idx_map, pool, pool_len, "player/weapon_mace");
    ts.pd_weapon[PAPERDOLL_WEAPON_STAFF]   = lookup_tile_key(idx_map, pool, pool_len, "player/weapon_staff");
    ts.pd_weapon[PAPERDOLL_WEAPON_BOW]     = lookup_tile_key(idx_map, pool, pool_len, "player/weapon_bow");

    ts.pd_shield[PAPERDOLL_SHIELD_BUCKLER] = lookup_tile_key(idx_map, pool, pool_len, "player/shield_buckler");
    ts.pd_shield[PAPERDOLL_SHIELD_KITE]    = lookup_tile_key(idx_map, pool, pool_len, "player/shield_kite");
    ts.pd_shield[PAPERDOLL_SHIELD_TOWER]   = lookup_tile_key(idx_map, pool, pool_len, "player/shield_tower");

    ts.pd_boots[PAPERDOLL_BOOTS_BASIC]     = lookup_tile_key(idx_map, pool, pool_len, "player/boots_basic");
}


/*** Public Lifecycle API ***/

void sdl2_tiles_shutdown(void)
{
    int i;

    for (i = 0; i < TILE_ATLAS_COUNT; i++)
    {
        if (ts.atlases[i])
        {
            SDL_DestroyTexture(ts.atlases[i]);
            ts.atlases[i] = NULL;
        }
        ts.atlas_w[i] = 0;
        ts.atlas_h[i] = 0;
    }

    free(ts.feat_map);   ts.feat_map = NULL;
    free(ts.item_map);   ts.item_map = NULL;
    free(ts.art_map);    ts.art_map = NULL;
    free(ts.mon_map);    ts.mon_map = NULL;
    free(ts.race_map);   ts.race_map = NULL;
    free(ts.branch_map); ts.branch_map = NULL;

    (void)WIPE(&ts, sdl2_tiles_state_t);
}

bool sdl2_tiles_init(SDL_Renderer *renderer)
{
#ifdef HAVE_LIBPNG
    char dcss_dir[1024];
    char path[1024];
    str_map_ptr idx_map = NULL;
    tile_ref_t *pool = NULL;
    int pool_len = 0;
    int i;

    sdl2_tiles_shutdown();
    if (!renderer || !ANGBAND_DIR_XTRA || !ANGBAND_DIR_PREF)
        return FALSE;

    path_build(dcss_dir, sizeof(dcss_dir), ANGBAND_DIR_XTRA, "dcss32");

    for (i = 0; i < TILE_ATLAS_COUNT; i++)
    {
        path_build(path, sizeof(path), dcss_dir, tile_atlas_names[i]);
        ts.atlases[i] = sdl2_load_png_texture(renderer, path, &ts.atlas_w[i], &ts.atlas_h[i]);
        if (!ts.atlases[i] && i != TILE_ATLAS_CUSTOM)
        {
            sdl2_tiles_shutdown();
            return FALSE;
        }
    }

    ts.feat_map   = (tile_map_entry_t *)calloc(TILE_MAX_FEAT, sizeof(tile_map_entry_t));
    ts.item_map   = (tile_map_entry_t *)calloc(TILE_MAX_TVAL * TILE_MAX_SVAL, sizeof(tile_map_entry_t));
    ts.art_map    = (tile_map_entry_t *)calloc(TILE_MAX_ART, sizeof(tile_map_entry_t));
    ts.mon_map    = (tile_map_entry_t *)calloc(TILE_MAX_MON, sizeof(tile_map_entry_t));
    ts.race_map   = (tile_map_entry_t *)calloc(TILE_MAX_RACE, sizeof(tile_map_entry_t));
    ts.branch_map = (branch_theme_t *)calloc(TILE_MAX_BRANCH, sizeof(branch_theme_t));
    idx_map = str_map_alloc(NULL);

    if (!ts.feat_map || !ts.item_map || !ts.art_map || !ts.mon_map || !ts.race_map || !ts.branch_map || !idx_map)
    {
        if (idx_map) str_map_free(idx_map);
        sdl2_tiles_shutdown();
        return FALSE;
    }

    path_build(path, sizeof(path), dcss_dir, "tiles_index.txt");
    if (!load_tiles_index(path, idx_map, &pool, &pool_len))
    {
        free(pool);
        str_map_free(idx_map);
        sdl2_tiles_shutdown();
        return FALSE;
    }

    path_build(path, sizeof(path), ANGBAND_DIR_PREF, "tiles-dcss32.prf");
    if (!load_tiles_prf(path, idx_map, pool, pool_len))
    {
        free(pool);
        str_map_free(idx_map);
        sdl2_tiles_shutdown();
        return FALSE;
    }

    bind_canonical_keys(idx_map, pool, pool_len);

    free(pool);
    str_map_free(idx_map);
    ts.loaded = TRUE;
    return TRUE;
#else
    (void)renderer;
    return FALSE;
#endif
}

bool sdl2_tiles_available(void)
{
    return ts.loaded;
}

/* ========================================================================
 * Smooth 120ms LOS / Fog-of-War Cross-Fade Grid (Zero Allocation)
 * ======================================================================== */

#define TILE_LOS_FADE_MS 120u

typedef struct los_fade_cell_t
{
    byte state;      /* 0=unseen, 1=dim_fog, 2=lit_los */
    byte prev_state;
    u32b change_ms;
} los_fade_cell_t;

static los_fade_cell_t los_grid[MAX_HGT][MAX_WID];
static int los_last_dun_level = -999;
static int los_last_dun_type  = -999;
static u32b los_last_active_ms = 0;

void sdl2_tiles_reset_los_fade(void)
{
    memset(los_grid, 0, sizeof(los_grid));
    los_last_dun_level = dun_level;
    los_last_dun_type  = dungeon_type;
    los_last_active_ms = 0;
}

bool sdl2_tiles_has_active_fade(u32b now_ms)
{
    if (!sdl2_vfx_opts.depth_25d || no_screen_flash) return FALSE;
    if (los_last_active_ms == 0) return FALSE;
    return ((u32b)(now_ms - los_last_active_ms) < TILE_LOS_FADE_MS) ? TRUE : FALSE;
}

/* Returns lighting interpolation factor 0..100 (0 = dim_fog, 100 = full lit) */
static int tile_los_lit_factor(const tile_cell_t *cell)
{
    byte target = cell->dim_fog ? 1 : 2;
    int cy = (int)cell->cave_y;
    int cx = (int)cell->cave_x;
    los_fade_cell_t *lc;
    u32b now;
    u32b el;

    if (!sdl2_vfx_opts.depth_25d || no_screen_flash ||
        cy < 0 || cy >= MAX_HGT || cx < 0 || cx >= MAX_WID)
    {
        return cell->dim_fog ? 0 : 100;
    }

    if (dun_level != los_last_dun_level || dungeon_type != los_last_dun_type)
        sdl2_tiles_reset_los_fade();

    lc = &los_grid[cy][cx];
    now = (u32b)SDL_GetTicks();

    if (lc->state == 0)
    {
        lc->state = target;
        lc->prev_state = target;
        lc->change_ms = 0;
        return (target == 2) ? 100 : 0;
    }

    if (lc->state != target)
    {
        lc->prev_state = lc->state;
        lc->state = target;
        lc->change_ms = now;
        los_last_active_ms = now;
    }

    if (lc->change_ms == 0)
        return (target == 2) ? 100 : 0;

    el = (u32b)(now - lc->change_ms);
    if (el >= TILE_LOS_FADE_MS)
    {
        lc->prev_state = lc->state;
        lc->change_ms = 0;
        return (target == 2) ? 100 : 0;
    }

    if (target == 2)
        return (int)((el * 100u) / TILE_LOS_FADE_MS);
    return (int)(100u - (el * 100u) / TILE_LOS_FADE_MS);
}

static void draw_actor_contact_shadow(SDL_Renderer *renderer, const SDL_Rect *dst, bool flying)
{
    SDL_Rect s1, s2;
    int inset_x;
    int h;

    if (!sdl2_vfx_opts.depth_25d || dst->w < 10 || dst->h < 10) return;

    inset_x = flying ? MAX(4, dst->w / 4) : MAX(3, dst->w / 6);
    h = MAX(2, dst->h / 9);

    s1.x = dst->x + inset_x;
    s1.y = dst->y + dst->h - h - 1;
    s1.w = MAX(2, dst->w - inset_x * 2);
    s1.h = h;

    s2.x = s1.x + 2;
    s2.y = s1.y - 1;
    s2.w = MAX(2, s1.w - 4);
    s2.h = h + 1;

    SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(renderer, 4, 6, 12, flying ? 85 : 108);
    SDL_RenderFillRect(renderer, &s1);
    if (s2.w > 2)
    {
        SDL_SetRenderDrawColor(renderer, 4, 6, 12, flying ? 55 : 74);
        SDL_RenderFillRect(renderer, &s2);
    }
}

static void draw_25d_terrain_depth(SDL_Renderer *renderer, const tile_cell_t *cell, const SDL_Rect *dst)
{
    if (!sdl2_vfx_opts.depth_25d || dst->w < 8 || dst->h < 8) return;

    SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);

    if (cell->is_wall)
    {
        if (cell->south_is_floor)
        {
            /* Subtle top bevel highlight + darkened south stone lip for raised tabletop block feel */
            int lip_h = MAX(3, dst->h / 6);
            SDL_Rect top_edge, lip, base_edge;

            top_edge.x = dst->x;
            top_edge.y = dst->y;
            top_edge.w = dst->w;
            top_edge.h = 1;
            SDL_SetRenderDrawColor(renderer, 255, 255, 255, cell->dim_fog ? 12 : 28);
            SDL_RenderFillRect(renderer, &top_edge);

            lip.x = dst->x;
            lip.y = dst->y + dst->h - lip_h;
            lip.w = dst->w;
            lip.h = lip_h;
            SDL_SetRenderDrawColor(renderer, 6, 8, 14, cell->dim_fog ? 70 : 108);
            SDL_RenderFillRect(renderer, &lip);

            base_edge.x = dst->x;
            base_edge.y = dst->y + dst->h - 1;
            base_edge.w = dst->w;
            base_edge.h = 1;
            SDL_SetRenderDrawColor(renderer, 0, 0, 0, cell->dim_fog ? 115 : 168);
            SDL_RenderFillRect(renderer, &base_edge);
        }

        if (cell->east_is_floor)
        {
            SDL_Rect r_edge;
            r_edge.x = dst->x + dst->w - 1;
            r_edge.y = dst->y;
            r_edge.w = 1;
            r_edge.h = dst->h;
            SDL_SetRenderDrawColor(renderer, 0, 0, 0, cell->dim_fog ? 45 : 78);
            SDL_RenderFillRect(renderer, &r_edge);
        }
    }
    else
    {
        /* Soft cast drop shadow from wall immediately north onto this open floor */
        if (cell->north_is_wall)
        {
            int sh = MAX(4, dst->h / 4);
            int b1 = MAX(1, sh / 3);
            int b2 = MAX(1, sh / 3);
            int b3 = MAX(1, sh - b1 - b2);
            SDL_Rect band;

            band.x = dst->x;
            band.w = dst->w;

            band.y = dst->y;
            band.h = b1;
            SDL_SetRenderDrawColor(renderer, 4, 6, 12, cell->dim_fog ? 46 : 82);
            SDL_RenderFillRect(renderer, &band);

            band.y = dst->y + b1;
            band.h = b2;
            SDL_SetRenderDrawColor(renderer, 4, 6, 12, cell->dim_fog ? 26 : 46);
            SDL_RenderFillRect(renderer, &band);

            band.y = dst->y + b1 + b2;
            band.h = b3;
            SDL_SetRenderDrawColor(renderer, 4, 6, 12, cell->dim_fog ? 12 : 20);
            SDL_RenderFillRect(renderer, &band);
        }

        /* Subtle side shadow from wall immediately west */
        if (cell->west_is_wall)
        {
            int sw = MAX(2, dst->w / 8);
            int w1 = MAX(1, sw / 2);
            int w2 = MAX(1, sw - w1);
            SDL_Rect band;

            band.y = dst->y;
            band.h = dst->h;

            band.x = dst->x;
            band.w = w1;
            SDL_SetRenderDrawColor(renderer, 4, 6, 12, cell->dim_fog ? 24 : 44);
            SDL_RenderFillRect(renderer, &band);

            band.x = dst->x + w1;
            band.w = w2;
            SDL_SetRenderDrawColor(renderer, 4, 6, 12, cell->dim_fog ? 10 : 18);
            SDL_RenderFillRect(renderer, &band);
        }
    }
}


/*** 5-Layer GPU Drawing Helpers ***/

static byte scale_u8(byte v, int num, int den)
{
    int res = ((int)v * num) / den;
    if (res < 0) res = 0;
    if (res > 255) res = 255;
    return (byte)res;
}

static void blit_tile_tinted(SDL_Renderer *renderer, tile_ref_t ref,
                             const SDL_Rect *dst, byte r, byte g, byte b, byte alpha)
{
    SDL_Texture *tex;
    SDL_Rect src;

    if (!ref.valid || ref.atlas_id >= TILE_ATLAS_COUNT) return;
    tex = ts.atlases[ref.atlas_id];
    if (!tex) return;

    src.x = (int)ref.col * TILE_CELL_PX;
    src.y = (int)ref.row * TILE_CELL_PX;
    src.w = TILE_CELL_PX;
    src.h = TILE_CELL_PX;

    SDL_SetTextureColorMod(tex, r, g, b);
    SDL_SetTextureAlphaMod(tex, alpha);
    SDL_RenderCopy(renderer, tex, &src, dst);
}

static void apply_light_mod(const tile_cell_t *cell, byte in_r, byte in_g, byte in_b,
                            bool allow_var, byte *out_r, byte *out_g, byte *out_b)
{
    int r = in_r;
    int g = in_g;
    int b = in_b;
    int lit_pct;

    if (allow_var)
    {
        int nudge = (int)(cell->var_hash & 3u) - 1; /* -1..+2 */
        r += nudge * 3;
        g += nudge * 3;
        b += nudge * 3;
    }

    lit_pct = tile_los_lit_factor(cell);
    if (lit_pct < 100)
    {
        /* Smoothly interpolate cool slate-blue fog-of-war (44/48/60%) <-> full lit (100%) */
        int mr = 44 + ((100 - 44) * lit_pct) / 100;
        int mg = 48 + ((100 - 48) * lit_pct) / 100;
        int mb = 60 + ((100 - 60) * lit_pct) / 100;
        r = (r * mr) / 100;
        g = (g * mg) / 100;
        b = (b * mb) / 100;
    }
    else if (!cell->torch_lit)
    {
        r = (r * 92) / 100;
        g = (g * 92) / 100;
        b = (b * 95) / 100;
    }
    else if (sdl2_vfx_opts.depth_25d && character_dungeon)
    {
        /* Subtle warm amber torchlight near player (py, px) */
        int dist = ABS((int)cell->cave_y - py) + ABS((int)cell->cave_x - px);
        if (dist <= 4)
        {
            int warmth = 5 - dist; /* 1..5 */
            r += warmth * 2;
            g += warmth;
            b -= warmth;
        }
    }

    if (r < 0) r = 0;
    if (r > 255) r = 255;
    if (g < 0) g = 0;
    if (g > 255) g = 255;
    if (b < 0) b = 0;
    if (b > 255) b = 255;

    *out_r = (byte)r;
    *out_g = (byte)g;
    *out_b = (byte)b;
}

static void draw_floor_underlay(SDL_Renderer *renderer, const tile_cell_t *cell, const SDL_Rect *dst)
{
    tile_ref_t ref = ts.fallback_floor;
    byte r = 255, g = 255, b = 255;
    byte lr, lg, lb;

    if (cell->dun_type < TILE_MAX_BRANCH && ts.branch_map[cell->dun_type].floor_tile.ref.valid)
    {
        ref = ts.branch_map[cell->dun_type].floor_tile.ref;
        r = ts.branch_map[cell->dun_type].floor_tile.r;
        g = ts.branch_map[cell->dun_type].floor_tile.g;
        b = ts.branch_map[cell->dun_type].floor_tile.b;
    }
    else if (cell->base_floor_feat >= 0 && cell->base_floor_feat < TILE_MAX_FEAT &&
             ts.feat_map[cell->base_floor_feat].ref.valid)
    {
        ref = ts.feat_map[cell->base_floor_feat].ref;
        r = ts.feat_map[cell->base_floor_feat].r;
        g = ts.feat_map[cell->base_floor_feat].g;
        b = ts.feat_map[cell->base_floor_feat].b;
    }

    apply_light_mod(cell, r, g, b, TRUE, &lr, &lg, &lb);
    blit_tile_tinted(renderer, ref, dst, lr, lg, lb, 255);
}

static void draw_badge_slot(SDL_Renderer *renderer, tile_ref_t ref, const SDL_Rect *dst, int slot)
{
    SDL_Rect bdst;
    int sz;

    if (!ref.valid) return;

    sz = MAX(10, (dst->w * 5) / 11);
    bdst.w = sz;
    bdst.h = sz;

    switch (slot)
    {
    case 0: /* Top-right */
        bdst.x = dst->x + dst->w - sz;
        bdst.y = dst->y;
        break;
    case 1: /* Top-left */
        bdst.x = dst->x;
        bdst.y = dst->y;
        break;
    default: /* Bottom-right (above HP bar) */
        bdst.x = dst->x + dst->w - sz;
        bdst.y = dst->y + dst->h - sz - 3;
        break;
    }

    blit_tile_tinted(renderer, ref, &bdst, 255, 255, 255, 255);
}

void sdl2_tiles_draw_cell(SDL_Renderer *renderer, const tile_cell_t *cell, const SDL_Rect *dst)
{
    tile_ref_t terrain_ref;
    byte tr = 255, tg = 255, tb = 255;
    byte lr, lg, lb;

    if (!ts.loaded || !renderer || !cell || !dst) return;

    if (!cell->known && cell->actor_kind == TILE_ACTOR_NONE && !cell->has_item)
        return;

    /* --- LAYER 1: Terrain & Branch Atmosphere --- */
    (void)WIPE(&terrain_ref, tile_ref_t);

    if (cell->use_branch_floor && cell->dun_type < TILE_MAX_BRANCH &&
        ts.branch_map[cell->dun_type].floor_tile.ref.valid)
    {
        terrain_ref = ts.branch_map[cell->dun_type].floor_tile.ref;
        tr = ts.branch_map[cell->dun_type].floor_tile.r;
        tg = ts.branch_map[cell->dun_type].floor_tile.g;
        tb = ts.branch_map[cell->dun_type].floor_tile.b;
    }
    else if (cell->use_branch_wall && cell->dun_type < TILE_MAX_BRANCH &&
             ts.branch_map[cell->dun_type].wall_tile.ref.valid)
    {
        terrain_ref = ts.branch_map[cell->dun_type].wall_tile.ref;
        tr = ts.branch_map[cell->dun_type].wall_tile.r;
        tg = ts.branch_map[cell->dun_type].wall_tile.g;
        tb = ts.branch_map[cell->dun_type].wall_tile.b;
    }
    else if (cell->feat >= 0 && cell->feat < TILE_MAX_FEAT && ts.feat_map[cell->feat].ref.valid)
    {
        terrain_ref = ts.feat_map[cell->feat].ref;
        tr = ts.feat_map[cell->feat].r;
        tg = ts.feat_map[cell->feat].g;
        tb = ts.feat_map[cell->feat].b;
    }
    else
    {
        terrain_ref = ts.fallback_floor;
    }

    if (cell->translucent_water || cell->translucent_lava)
    {
        /* Blend translucent water/lava over dungeon floor underlay */
        draw_floor_underlay(renderer, cell, dst);
        apply_light_mod(cell, tr, tg, tb, FALSE, &lr, &lg, &lb);
        blit_tile_tinted(renderer, terrain_ref, dst, lr, lg, lb,
            cell->translucent_water ? 205 : 230);
        if (cell->translucent_water && ts.misc_water_mask.valid)
            blit_tile_tinted(renderer, ts.misc_water_mask, dst, lr, lg, lb, 72);
        else if (cell->translucent_lava && ts.misc_lava_mask.valid)
            blit_tile_tinted(renderer, ts.misc_lava_mask, dst, lr, lg, lb, 84);
    }
    else
    {
        /* Draw floor underlay first when feature may have alpha transparency (traps/doors/stairs/trees/shops/mirrors/glyphs) */
        if (cell->has_trap || cell->needs_floor_underlay)
            draw_floor_underlay(renderer, cell, dst);

        apply_light_mod(cell, tr, tg, tb,
            (cell->use_branch_floor || cell->use_branch_wall), &lr, &lg, &lb);
        blit_tile_tinted(renderer, terrain_ref, dst, lr, lg, lb, 255);
    }

    /* HD-2D Tabletop raised wall south-faces & cast wall-to-floor drop shadows */
    draw_25d_terrain_depth(renderer, cell, dst);

    /* --- LAYER 2: Floor Items & Stack Badge --- */
    if (cell->has_item)
    {
        tile_ref_t iref = ts.fallback_item;
        byte ir = 255, ig = 255, ib = 255;

        if (cell->obj_name1 > 0 && cell->obj_name1 < TILE_MAX_ART &&
            ts.art_map[cell->obj_name1].ref.valid)
        {
            iref = ts.art_map[cell->obj_name1].ref;
            ir = ts.art_map[cell->obj_name1].r;
            ig = ts.art_map[cell->obj_name1].g;
            ib = ts.art_map[cell->obj_name1].b;
        }
        else if (cell->obj_tval < TILE_MAX_TVAL && cell->obj_sval < TILE_MAX_SVAL)
        {
            int slot = (int)cell->obj_tval * TILE_MAX_SVAL + (int)cell->obj_sval;
            if (ts.item_map[slot].ref.valid)
            {
                iref = ts.item_map[slot].ref;
                ir = ts.item_map[slot].r;
                ig = ts.item_map[slot].g;
                ib = ts.item_map[slot].b;
            }
        }

        /* Subtle tier aura under Artifacts / Randarts / Egos */
        if (cell->obj_tier_attr)
        {
            byte ar = angband_color_table[cell->obj_tier_attr][1];
            byte ag = angband_color_table[cell->obj_tier_attr][2];
            byte ab = angband_color_table[cell->obj_tier_attr][3];
            SDL_Rect glow;

            glow.x = dst->x + 2;
            glow.y = dst->y + 2;
            glow.w = MAX(1, dst->w - 4);
            glow.h = MAX(1, dst->h - 4);
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
            SDL_SetRenderDrawColor(renderer, ar, ag, ab, cell->dim_fog ? 35 : 58);
            SDL_RenderFillRect(renderer, &glow);
            SDL_SetRenderDrawColor(renderer, ar, ag, ab, cell->dim_fog ? 90 : 155);
            SDL_RenderDrawRect(renderer, &glow);
        }

        if (cell->dim_fog)
        {
            ir = scale_u8(ir, 55, 100);
            ig = scale_u8(ig, 58, 100);
            ib = scale_u8(ib, 68, 100);
        }

        blit_tile_tinted(renderer, iref, dst, ir, ig, ib, 255);

        if (cell->item_stack_plus && ts.misc_stack_plus.valid && cell->actor_kind == TILE_ACTOR_NONE)
        {
            SDL_Rect sdst;
            int sz = MAX(10, (dst->w * 4) / 9);
            sdst.x = dst->x + dst->w - sz;
            sdst.y = dst->y + dst->h - sz;
            sdst.w = sz;
            sdst.h = sz;
            blit_tile_tinted(renderer, ts.misc_stack_plus, &sdst, 255, 255, 255, 255);
        }
    }

    /* --- LAYER 3: Actor (Player Paperdoll / Monster / Known Invis Ghost) --- */
    if (cell->actor_kind == TILE_ACTOR_PLAYER)
    {
        tile_ref_t pref = ts.fallback_player;
        byte pr = 255, pg = 255, pb = 255;
        SDL_Rect adst = *dst;
        int vdx = 0, vdy = 0;
        bool hit_flash = FALSE;

        if (cell->player_race >= 0 && cell->player_race < TILE_MAX_RACE &&
            ts.race_map[cell->player_race].ref.valid)
        {
            pref = ts.race_map[cell->player_race].ref;
            pr = ts.race_map[cell->player_race].r;
            pg = ts.race_map[cell->player_race].g;
            pb = ts.race_map[cell->player_race].b;
        }

        draw_actor_contact_shadow(renderer, dst, cell->mon_can_fly);

        if (cell->mon_can_fly && sdl2_vfx_opts.depth_25d)
            adst.y -= 2;
        if (cell->mon_can_fly && sdl2_vfx_opts.idle_motion && !no_screen_flash)
        {
            u32b ph = (SDL_GetTicks() / 220u) & 3u;
            adst.y += (ph == 0u) ? -1 : (ph == 2u) ? 1 : 0;
        }

        sdl2_vfx_actor_offset(cell->cave_y, cell->cave_x, 0, TRUE, &vdx, &vdy, &hit_flash);
        adst.x += vdx;
        adst.y += vdy;

        if (hit_flash)
        {
            pr = 255; pg = 190; pb = 185;
        }

        if (pref.atlas_id == TILE_ATLAS_PLAYER)
        {
            /* Modular DCSS humanoid paperdoll: cloak behind body, gear in front */
            if (cell->pd_cloak > 0 && cell->pd_cloak < 3 && ts.pd_cloak[cell->pd_cloak].valid)
                blit_tile_tinted(renderer, ts.pd_cloak[cell->pd_cloak], &adst, pr, pg, pb, 255);

            blit_tile_tinted(renderer, pref, &adst, pr, pg, pb, 255);

            if (cell->pd_boots > 0 && cell->pd_boots < 2 && ts.pd_boots[cell->pd_boots].valid)
                blit_tile_tinted(renderer, ts.pd_boots[cell->pd_boots], &adst, pr, pg, pb, 255);
            if (cell->pd_armor > 0 && cell->pd_armor < 6 && ts.pd_armor[cell->pd_armor].valid)
                blit_tile_tinted(renderer, ts.pd_armor[cell->pd_armor], &adst, pr, pg, pb, 255);
            if (cell->pd_helm > 0 && cell->pd_helm < 4 && ts.pd_helm[cell->pd_helm].valid)
                blit_tile_tinted(renderer, ts.pd_helm[cell->pd_helm], &adst, pr, pg, pb, 255);
            if (cell->pd_weapon > 0 && cell->pd_weapon < 7 && ts.pd_weapon[cell->pd_weapon].valid)
                blit_tile_tinted(renderer, ts.pd_weapon[cell->pd_weapon], &adst, pr, pg, pb, 255);
            if (cell->pd_shield > 0 && cell->pd_shield < 4 && ts.pd_shield[cell->pd_shield].valid)
                blit_tile_tinted(renderer, ts.pd_shield[cell->pd_shield], &adst, pr, pg, pb, 255);
        }
        else
        {
            /* Non-humanoid monster, item, or custom race: render clean base sprite */
            blit_tile_tinted(renderer, pref, &adst, pr, pg, pb, 255);
        }
    }
    else if (cell->actor_kind == TILE_ACTOR_MONSTER)
    {
        tile_ref_t mref = ts.fallback_mon;
        byte mr = 255, mg = 255, mb = 255, ma = 255;
        SDL_Rect adst = *dst;
        int vdx = 0, vdy = 0;
        bool hit_flash = FALSE;

        if (cell->mon_r_idx >= 0 && cell->mon_r_idx < TILE_MAX_MON &&
            ts.mon_map[cell->mon_r_idx].ref.valid)
        {
            mref = ts.mon_map[cell->mon_r_idx].ref;
            mr = ts.mon_map[cell->mon_r_idx].r;
            mg = ts.mon_map[cell->mon_r_idx].g;
            mb = ts.mon_map[cell->mon_r_idx].b;
        }

        if (cell->mon_fuzzy)
        {
            mr = 180; mg = 225; mb = 255; ma = 175;
        }
        else if (cell->mon_halluc)
        {
            mr = 220; mg = 140; mb = 255; ma = 235;
        }

        draw_actor_contact_shadow(renderer, dst, cell->mon_can_fly);

        if (cell->mon_can_fly && sdl2_vfx_opts.depth_25d)
            adst.y -= 2;
        if (cell->mon_can_fly && sdl2_vfx_opts.idle_motion && !no_screen_flash &&
            !(cell->status_mask & TILE_STAT_SLEEPING))
        {
            /* Strict integer-only +-1px phase-staggered hover bob (zero pixel blur!) */
            u32b ph = ((SDL_GetTicks() / 220u) + (u32b)(cell->mon_id * 3 + (int)(cell->var_hash & 7u))) & 3u;
            adst.y += (ph == 0u) ? -1 : (ph == 2u) ? 1 : 0;
        }

        sdl2_vfx_actor_offset(cell->cave_y, cell->cave_x, cell->mon_id, FALSE, &vdx, &vdy, &hit_flash);
        adst.x += vdx;
        adst.y += vdy;

        blit_tile_tinted(renderer, mref, &adst, mr, mg, mb, ma);

        if (hit_flash)
        {
            SDL_Rect fl = adst;
            fl.x += 2; fl.y += 2;
            fl.w = MAX(1, fl.w - 4);
            fl.h = MAX(1, fl.h - 4);
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
            SDL_SetRenderDrawColor(renderer, 255, 236, 224, 115);
            SDL_RenderFillRect(renderer, &fl);
        }
    }
    else if (cell->actor_kind == TILE_ACTOR_INVIS_GHOST)
    {
        if (ts.misc_invis_ghost.valid)
            blit_tile_tinted(renderer, ts.misc_invis_ghost, dst, 220, 195, 255, 215);
    }

    /* --- LAYER 4: Threat Ring, Status Badges, 2px HP Bar, Target/Travel --- */
    if (cell->actor_kind == TILE_ACTOR_MONSTER && cell->threat_tier >= 1)
    {
        SDL_Rect ring = *dst;
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);

        if (cell->threat_tier >= 3)
        {
            /* Lethal burst threat: crisp steady crimson border (respects no_screen_flash) */
            SDL_SetRenderDrawColor(renderer, 235, 52, 52, no_screen_flash ? 185 : 225);
            SDL_RenderDrawRect(renderer, &ring);
            if (ring.w > 4 && ring.h > 4)
            {
                ring.x += 1; ring.y += 1; ring.w -= 2; ring.h -= 2;
                SDL_RenderDrawRect(renderer, &ring);
            }
        }
        else if (cell->threat_tier == 2)
        {
            SDL_SetRenderDrawColor(renderer, 240, 148, 38, 185);
            SDL_RenderDrawRect(renderer, &ring);
        }
        else
        {
            SDL_SetRenderDrawColor(renderer, 224, 206, 68, 120);
            SDL_RenderDrawRect(renderer, &ring);
        }
    }

    if (cell->status_mask)
    {
        int slot = 0;
        u32b m = cell->status_mask;

        if ((m & TILE_STAT_FRIENDLY) && slot < 3) draw_badge_slot(renderer, ts.misc_friendly, dst, slot++);
        if ((m & TILE_STAT_SLEEPING) && slot < 3) draw_badge_slot(renderer, ts.misc_sleeping, dst, slot++);
        else if ((m & TILE_STAT_UNAWARE) && slot < 3) draw_badge_slot(renderer, ts.misc_unaware, dst, slot++);
        if ((m & TILE_STAT_FLEEING)  && slot < 3) draw_badge_slot(renderer, ts.misc_fleeing, dst, slot++);
        if ((m & TILE_STAT_STUNNED)  && slot < 3) draw_badge_slot(renderer, ts.misc_stunned, dst, slot++);
        if ((m & TILE_STAT_CONFUSED) && slot < 3) draw_badge_slot(renderer, ts.misc_confused, dst, slot++);
        if ((m & TILE_STAT_BLIND)    && slot < 3) draw_badge_slot(renderer, ts.misc_blind, dst, slot++);
        if ((m & TILE_STAT_POISONED) && slot < 3) draw_badge_slot(renderer, ts.misc_poison, dst, slot++);
        if ((m & TILE_STAT_HASTED)   && slot < 3) draw_badge_slot(renderer, ts.misc_hasted, dst, slot++);
        if ((m & TILE_STAT_SLOWED)   && slot < 3) draw_badge_slot(renderer, ts.misc_slowed, dst, slot++);
        if ((m & TILE_STAT_SUMMONED) && slot < 3) draw_badge_slot(renderer, ts.misc_summoned, dst, slot++);
    }

    /* 2px wounded monster HP bar along bottom edge + trailing damage drain ghost */
    if (cell->actor_kind == TILE_ACTOR_MONSTER && cell->hp_pct >= 0 && cell->hp_pct < 100)
    {
        int bar_h = MAX(2, dst->h / 12);
        int bar_w = MAX(2, dst->w - 4);
        int fill_w = (bar_w * cell->hp_pct) / 100;
        int ghost_pct = sdl2_vfx_hp_ghost_pct(cell->mon_id, cell->hp_pct);
        int ghost_w = (bar_w * ghost_pct) / 100;
        SDL_Rect bg, fg, gh;

        if (fill_w < 1 && cell->hp_pct > 0) fill_w = 1;
        if (ghost_w > bar_w) ghost_w = bar_w;

        bg.x = dst->x + 2;
        bg.y = dst->y + dst->h - bar_h - 1;
        bg.w = bar_w;
        bg.h = bar_h;

        fg = bg;
        fg.w = fill_w;

        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
        SDL_SetRenderDrawColor(renderer, 16, 16, 20, 225);
        SDL_RenderFillRect(renderer, &bg);

        /* Trailing ghost chunk showing last-hit HP loss */
        if (ghost_w > fill_w)
        {
            gh = bg;
            gh.x = bg.x + fill_w;
            gh.w = ghost_w - fill_w;
            SDL_SetRenderDrawColor(renderer, 255, 206, 192, 225);
            SDL_RenderFillRect(renderer, &gh);
        }

        if (cell->hp_pct > 60)
            SDL_SetRenderDrawColor(renderer, 64, 214, 96, 245);
        else if (cell->hp_pct >= 30)
            SDL_SetRenderDrawColor(renderer, 238, 198, 56, 245);
        else
            SDL_SetRenderDrawColor(renderer, 234, 58, 58, 245);

        if (fg.w > 0)
            SDL_RenderFillRect(renderer, &fg);
    }

    if (cell->is_travel_dest)
    {
        if (ts.misc_cursor_green.valid)
            blit_tile_tinted(renderer, ts.misc_cursor_green, dst, 255, 255, 255, 210);
        else
        {
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
            SDL_SetRenderDrawColor(renderer, 72, 224, 120, 215);
            SDL_RenderDrawRect(renderer, dst);
        }
    }

    if (cell->is_target)
    {
        if (ts.misc_cursor_red.valid)
            blit_tile_tinted(renderer, ts.misc_cursor_red, dst, 255, 255, 255, 230);
        else
        {
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
            SDL_SetRenderDrawColor(renderer, 244, 72, 72, 235);
            SDL_RenderDrawRect(renderer, dst);
        }
    }

    /* M4 Telegraphed 1-turn wind-up beam danger zone overlay */
    if (cell->windup_danger)
    {
        SDL_Rect inner = *dst;
        byte fill_a = 96;

        if (!no_screen_flash)
        {
            Uint32 phase = (SDL_GetTicks() / 60u) & 15u;
            int wave = (phase < 8u) ? (int)phase : (int)(15u - phase);
            fill_a = (byte)(76 + wave * 7);
        }

        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
        SDL_SetRenderDrawColor(renderer, 235, 36, 36, fill_a);
        SDL_RenderFillRect(renderer, dst);

        SDL_SetRenderDrawColor(renderer, 255, 88, 64, 235);
        SDL_RenderDrawRect(renderer, dst);

        if (inner.w > 4 && inner.h > 4)
        {
            inner.x += 1;
            inner.y += 1;
            inner.w -= 2;
            inner.h -= 2;
            SDL_SetRenderDrawColor(renderer, 255, 212, 76, 210);
            SDL_RenderDrawRect(renderer, &inner);
        }
    }
}

void sdl2_tiles_draw_cursor(SDL_Renderer *renderer, const SDL_Rect *dst, bool is_target, bool is_hover)
{
    if (!ts.loaded || !renderer || !dst) return;

    if (is_target)
    {
        if (ts.misc_cursor_red.valid)
        {
            blit_tile_tinted(renderer, ts.misc_cursor_red, dst, 255, 255, 255, 235);
            return;
        }
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
        SDL_SetRenderDrawColor(renderer, 245, 76, 76, 230);
        SDL_RenderDrawRect(renderer, dst);
        return;
    }

    if (is_hover)
    {
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
        SDL_SetRenderDrawColor(renderer, 185, 215, 255, 130);
        SDL_RenderDrawRect(renderer, dst);
        return;
    }

    if (ts.misc_cursor.valid)
    {
        blit_tile_tinted(renderer, ts.misc_cursor, dst, 255, 255, 255, 220);
        return;
    }

    SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(renderer, 250, 224, 96, 220);
    SDL_RenderDrawRect(renderer, dst);
}

void sdl2_tiles_draw_fx(SDL_Renderer *renderer, const SDL_Rect *dst, byte attr, char ch)
{
    tile_ref_t fx = ts.misc_fx_bolt;
    byte r = angband_color_table[attr & 0x1F][1];
    byte g = angband_color_table[attr & 0x1F][2];
    byte b = angband_color_table[attr & 0x1F][3];

    if (!ts.loaded || !renderer || !dst) return;

    if (ch == '*')
    {
        switch (attr & 0x1F)
        {
        case TERM_RED:
        case TERM_L_RED:
        case TERM_ORANGE:
            fx = ts.misc_fx_fire;
            break;
        case TERM_WHITE:
        case TERM_L_WHITE:
        case TERM_L_BLUE:
            fx = ts.misc_fx_cold;
            break;
        case TERM_BLUE:
        case TERM_YELLOW:
            fx = ts.misc_fx_elec;
            break;
        case TERM_GREEN:
        case TERM_L_GREEN:
            fx = ts.misc_fx_poison;
            break;
        default:
            fx = ts.misc_fx_magic;
            break;
        }
    }

    if (fx.valid)
        blit_tile_tinted(renderer, fx, dst, r, g, b, 235);
}

#endif /* USE_SDL2 */
