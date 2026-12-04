#ifndef INCLUDED_SPRINT_H
#define INCLUDED_SPRINT_H

#include "h-basic.h"

/*
 * CrawlBand Data-Driven Sprint & Micro-Game Engine (v1.2.0 / v7.3.5)
 *
 * Parses lib/edit/sprints/index.txt and lib/edit/sprints/<slug>.txt
 * combining declarative S: headers with FrogComposband's rooms.c T:/L:/M:
 * map parser to power all 8 Sprints & Micro-Games (and community mods).
 */

#define SPRINT_MAX_MODES          16
#define SPRINT_MAX_WAVES          32
#define SPRINT_MAX_STAGES         16
#define SPRINT_MAX_FLOORS         16
#define SPRINT_MAX_STARTER_ITEMS  12
#define SPRINT_MAX_GUARDIANS       8
#define SPRINT_MAX_WAVE_MONS      12
#define SPRINT_SLUG_LEN           32

enum {
    SPRINT_MODE_MAP = 0,
    SPRINT_MODE_WAVES,
    SPRINT_MODE_TOWER,
    SPRINT_MODE_STAGES
};

enum {
    SPRINT_RACE_ALL = 0,
    SPRINT_RACE_MONSTER_ONLY,
    SPRINT_RACE_STANDARD_ONLY
};

enum {
    SPRINT_WIN_KILL_BOSS = 0,
    SPRINT_WIN_CLEAR_WAVES,
    SPRINT_WIN_CLEAR_STAGES
};

typedef struct {
    int tval;
    int sval;
    int qty;
    int ego_id;
} sprint_item_spec_t;

typedef struct {
    int  num;
    int  depth;
    char title[64];
    int  num_mons;
    int  mon_ids[SPRINT_MAX_WAVE_MONS];
} sprint_wave_t;

typedef struct {
    int  num;
    int  depth;
    int  boss_r_idx;
    char title[64];
} sprint_floor_t;

typedef struct {
    int                num;
    int                depth;
    char               title[64];
    int                num_items;
    sprint_item_spec_t items[4];
} sprint_stage_t;

typedef struct {
    char slug[SPRINT_SLUG_LEN];
    char name[64];
    char category[24];
    char tagline[96];
    char duration[24];
    char difficulty[24];
    char desc[384];

    int  mode;
    int  xp_mult;               /* percentage, 100 = 1.0x */
    int  gold_mult;             /* percentage, 100 = 1.0x */
    int  start_level;
    int  start_gold;
    int  base_depth;
    int  shop_tier;
    bool allow_recall;
    bool allow_teleport_level;
    int  race_filter;
    bool draft_mode;
    bool mutagen_shrine;
    bool allow_endless;
    bool vault_seal;

    int  win_type;
    int  win_target;            /* boss r_idx, wave count, or stage count */

    int                num_starter_items;
    sprint_item_spec_t starter_items[SPRINT_MAX_STARTER_ITEMS];

    int                num_waves;
    sprint_wave_t      waves[SPRINT_MAX_WAVES];

    int                num_floors;
    sprint_floor_t     floors[SPRINT_MAX_FLOORS];

    int                num_stages;
    sprint_stage_t     stages[SPRINT_MAX_STAGES];

    int                num_guardians;
    int                wing_guardians[SPRINT_MAX_GUARDIANS];
} sprint_def_t;

/* Registry & initialization */
extern void                sprint_init(void);
extern void                sprint_cleanup(void);
extern int                 sprint_count(void);
extern const sprint_def_t *sprint_get(int idx);
extern const sprint_def_t *sprint_find(cptr slug);

/* CLI & selection */
extern void                sprint_set_cli_slug(cptr slug);
extern cptr                sprint_get_cli_slug(void);
extern bool                sprint_select(cptr slug);
extern void                sprint_clear(void);
extern bool                sprint_active(void);
extern const sprint_def_t *sprint_current(void);

/* Query helpers for core engine hooks */
extern int  sprint_xp_mult(void);
extern int  sprint_gold_mult(void);
extern int  sprint_shop_tier(void);
extern bool sprint_allow_recall(void);
extern bool sprint_allow_teleport_level(void);
extern int  sprint_race_filter(void);
extern int  sprint_current_wave(void);
extern int  sprint_current_stage(void);
extern int  sprint_current_floor(void);
extern bool sprint_is_won(void);

/* Gameplay lifecycle hooks */
extern bool sprint_birth_ui(void);
extern void sprint_on_birth(void);
extern bool sprint_uses_procedural_cave(void);
extern void sprint_generate_level(void);
extern void sprint_post_tower_generate(void);
extern void sprint_on_mon_kill(monster_type *m_ptr);
extern void sprint_on_pickup(object_type *o_ptr);
extern void sprint_on_turn(void);
extern bool sprint_handle_downstairs(void);
extern bool sprint_handle_upstairs(void);

/* Save/load (v7.3.5) & character sheet summary */
extern void sprint_save(savefile_ptr file);
extern void sprint_load(savefile_ptr file);
extern void sprint_dump_summary(doc_ptr doc);

#endif /* INCLUDED_SPRINT_H */
