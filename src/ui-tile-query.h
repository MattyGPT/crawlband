#ifndef INCLUDED_UI_TILE_QUERY_H
#define INCLUDED_UI_TILE_QUERY_H

#include "angband.h"

/*
 * CrawlBand M3: Read-Only 5-Layer Map Query Bridge & Hover Inspection API
 *
 * Exposes structured per-cell state for graphical tile renderers (such as
 * SDL2 32x32 CC0 layered tiles) and hover tooltips without mutating any game
 * state or spending any turns.
 */

/* Layer 3 actor kinds */
#define TILE_ACTOR_NONE         0
#define TILE_ACTOR_PLAYER       1
#define TILE_ACTOR_MONSTER      2
#define TILE_ACTOR_INVIS_GHOST  3

/* Layer 4 status badge bitmask */
#define TILE_STAT_SLEEPING      0x0001u
#define TILE_STAT_UNAWARE       0x0002u
#define TILE_STAT_FRIENDLY      0x0004u
#define TILE_STAT_SUMMONED      0x0008u
#define TILE_STAT_HASTED        0x0010u
#define TILE_STAT_SLOWED        0x0020u
#define TILE_STAT_CONFUSED      0x0040u
#define TILE_STAT_BLIND         0x0080u
#define TILE_STAT_FLEEING       0x0100u
#define TILE_STAT_POISONED      0x0200u
#define TILE_STAT_STUNNED       0x0400u

/* Layer 3 paperdoll slot enums (matching lib/xtra/dcss32 player/... keys) */
#define PAPERDOLL_ARMOR_NONE    0
#define PAPERDOLL_ARMOR_ROBE    1
#define PAPERDOLL_ARMOR_LEATHER 2
#define PAPERDOLL_ARMOR_CHAIN   3
#define PAPERDOLL_ARMOR_PLATE   4
#define PAPERDOLL_ARMOR_DRAGON  5

#define PAPERDOLL_CLOAK_NONE    0
#define PAPERDOLL_CLOAK_BASIC   1
#define PAPERDOLL_CLOAK_MAGIC   2

#define PAPERDOLL_HELM_NONE     0
#define PAPERDOLL_HELM_CAP      1
#define PAPERDOLL_HELM_IRON     2
#define PAPERDOLL_HELM_CROWN    3

#define PAPERDOLL_WEAPON_NONE    0
#define PAPERDOLL_WEAPON_SWORD   1
#define PAPERDOLL_WEAPON_AXE     2
#define PAPERDOLL_WEAPON_POLEARM 3
#define PAPERDOLL_WEAPON_MACE    4
#define PAPERDOLL_WEAPON_STAFF   5
#define PAPERDOLL_WEAPON_BOW     6

#define PAPERDOLL_SHIELD_NONE    0
#define PAPERDOLL_SHIELD_BUCKLER 1
#define PAPERDOLL_SHIELD_KITE    2
#define PAPERDOLL_SHIELD_TOWER   3

#define PAPERDOLL_BOOTS_NONE    0
#define PAPERDOLL_BOOTS_BASIC   1

/* Structured 5-layer render query for a single dungeon cell */
typedef struct tile_cell_t
{
    /* Visibility & lighting */
    bool known;
    bool in_los;
    bool dim_fog;
    bool torch_lit;

    /* Layer 1: Terrain & branch atmosphere */
    s16b feat;
    s16b base_floor_feat;
    byte dun_type;          /* 0 = town/wilderness, 1..43 = dungeon branch */
    u32b var_hash;          /* deterministic (cy, cx) variation hash */
    bool use_branch_floor;  /* eligible for B:<dun> floor override */
    bool use_branch_wall;   /* eligible for B:<dun> wall override */
    bool translucent_water; /* FF_WATER: alpha-blend over floor */
    bool translucent_lava;  /* FF_LAVA: glow/blend over floor */
    bool has_trap;          /* FF_TRAP overlay */
    bool needs_floor_underlay; /* doors, trees, shops, mirrors, glyphs, stairs */

    /* HD-2D Tabletop depth & spatial metadata (v1.3.0) */
    s16b cave_y;            /* dungeon cy for VFX / LOS fade / torch warmth */
    s16b cave_x;            /* dungeon cx for VFX / LOS fade / torch warmth */
    bool is_wall;           /* FF_WALL terrain */
    bool south_is_floor;    /* (cy+1, cx) is known non-wall -> raised wall lip */
    bool east_is_floor;     /* (cy, cx+1) is known non-wall -> east wall edge */
    bool north_is_wall;     /* (cy-1, cx) is known wall -> north cast shadow */
    bool west_is_wall;      /* (cy, cx-1) is known wall -> west cast shadow */

    /* Layer 2: Floor items */
    bool has_item;
    bool item_stack_plus;   /* TRUE when 2+ known items share this tile */
    s16b obj_k_idx;
    s16b obj_name1;         /* fixed artifact id (a_info.txt) for A: overrides */
    byte obj_tval;
    byte obj_sval;
    byte obj_tier_attr;     /* 0, TERM_L_BLUE, TERM_VIOLET, or TERM_YELLOW */

    /* Layer 3: Actor (player, visible monster, or known invisible ghost) */
    byte actor_kind;
    s16b mon_r_idx;         /* apparent race index (m_ptr->ap_r_idx) */
    s16b mon_m_idx;         /* m_list index (0 if none) */
    s16b mon_id;            /* m_list index alias (matches mon_m_idx) */
    bool mon_can_fly;       /* hovering/flying actor (RF7_CAN_FLY or levitation) */
    bool mon_fuzzy;         /* fuzzy telepathy detection */
    bool mon_halluc;        /* player hallucinating */
    int  player_race;       /* 0..MAX_RACES-1 */
    byte pd_armor;
    byte pd_cloak;
    byte pd_helm;
    byte pd_weapon;
    byte pd_shield;
    byte pd_boots;

    /* Layer 4: Status badges, HP bar, threat aura, targeting & travel */
    u32b status_mask;
    int  hp_pct;            /* 0..100 for visible monsters; -1 otherwise */
    byte threat_tier;       /* 0=normal/pet, 1=caution, 2=danger, 3=lethal */
    bool is_target;
    bool is_travel_dest;
    bool windup_danger;     /* TRUE when targeted by a 1-turn MFLAG2_WINDUP beam */
} tile_cell_t;

/* Pure read-only hover tooltip payload (strict ASCII) */
#define HOVER_MAX_LINES 6
#define HOVER_LINE_LEN  96

typedef struct hover_tooltip_t
{
    int  line_count;
    char lines[HOVER_MAX_LINES][HOVER_LINE_LEN];
    byte colors[HOVER_MAX_LINES];
    int  cave_y;
    int  cave_x;
} hover_tooltip_t;

/* Returns TRUE iff the live dungeon map is active on Term 0 (no modal/wilderness) */
extern bool map_viewport_active(void);

/* Safe Term 0 map rectangle (does not depend on currently active Term) */
extern rect_t ui_main_map_rect(void);

/* Returns TRUE iff (cy, cx) lies on an active monster MFLAG2_WINDUP beam */
extern bool ui_tile_has_windup_danger(int cy, int cx);

/* 5-layer query by cave coordinates (cy, cx) or Term 0 screen (col, row) */
extern bool map_tile_query_cave(int cy, int cx, tile_cell_t *out);
extern bool map_tile_query(int screen_col, int screen_row, tile_cell_t *out);

/* Pure read-only hover inspection by cave coordinates or Term 0 screen coords */
extern bool ui_hover_inspect_cave(int cy, int cx, hover_tooltip_t *out);
extern bool ui_hover_inspect(int screen_col, int screen_row, hover_tooltip_t *out);

/* Right-click full inspect (opens mon_display_instance / obj_display safely) */
extern bool ui_inspect_cave_tile(int cy, int cx);

#endif /* INCLUDED_UI_TILE_QUERY_H */
