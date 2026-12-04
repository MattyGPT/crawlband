/* File: equip_sim.h */

/*
 * CrawlBand Simulated Equipment Comparison Engine (Milestone 2A).
 *
 * Copyright (c) 2026 CrawlBand contributors.
 * Licensed under the GNU General Public License, version 2 or later.
 */

#ifndef INCLUDED_EQUIP_SIM_H
#define INCLUDED_EQUIP_SIM_H

#include "angband.h"

typedef struct equip_sim_snapshot_s
{
    int  melee_dps;          /* Expected melee damage/round across active weapons */
    int  melee_blows;        /* Main weapon blows x100 (e.g. 450 = 4.50 blows) */
    int  melee_to_h;         /* Main weapon displayed to-hit */
    int  shooter_dps;        /* Expected shooter damage/round (0 if no bow) */
    int  shooter_shots;      /* Shots x100 */
    int  shooter_to_h;       /* Shooter displayed to-hit */
    int  ac;                 /* dis_ac + dis_to_a */
    int  speed;              /* pspeed - 110 */
    int  stats[6];           /* stat_use[A_STR..A_CHR] */
    int  mhp;                /* Max HP */
    int  msp;                /* Max SP */
    int  res_pct[RES_MAX];   /* Effective resistance % for each RES_* */
    bool free_act;
    bool see_inv;
    bool telepathy;
    bool hold_life;
    bool reflect;
    bool levitation;
    bool regenerate;
    bool cumber_armor;
    bool cumber_glove;
    bool heavy_wield;
    bool icky_wield;
} equip_sim_snapshot_t;

typedef struct equip_sim_diff_s
{
    int                  slot;
    char                 slot_desc[64];
    object_type         *replaced;
    equip_sim_snapshot_t before;
    equip_sim_snapshot_t after;
    bool                 has_melee;
    bool                 has_shooter;
} equip_sim_diff_t;

/* Set TRUE during simulated calc_bonuses() to suppress messages, dirty flags & HP/SP clamps */
extern bool equip_simulating_bonuses;

/* Populate slots[] with compatible equipment slot indices for o_ptr; returns count. */
extern int  equip_sim_find_slots(object_type *o_ptr, int *slots, int max_slots);

/* Simulate equipping o_ptr into slot and compute clean before/after metrics with zero side effects. */
extern bool equip_sim_diff(object_type *o_ptr, int slot, equip_sim_diff_t *out);

/* Return the total SP reservation cost for a SUSTAIN_* bitmask. */
extern int  sustained_buffs_sp_cost(u32b mask);

/* Internal simulation helpers (implemented in xtra1.c and combat.c) */
extern void calc_bonuses_for_sim(void);
extern int  combat_calc_melee_dps(int hand);
extern int  combat_calc_shooter_dps(void);

#endif /* INCLUDED_EQUIP_SIM_H */
