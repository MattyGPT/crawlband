#ifndef INCLUDED_CRAWLBAND_SETS_H
#define INCLUDED_CRAWLBAND_SETS_H

#include "h-basic.h"

/*
 * Clean-room CrawlBand Multi-Piece Artifact Set Registry (Milestone 4)
 *
 * Read-only inspection helpers for obj_info.c / py_info.c plus
 * calc_bonuses() integration in xtra1.c (automatically mirrored by equip_sim_diff).
 */

#define CRAWLBAND_SET_MAX_PIECES 4
#define CRAWLBAND_SET_MAX_TIERS  3

enum {
    CRAWLBAND_SET_GOLEM = 0,
    CRAWLBAND_SET_ARCHMAGE,
    CRAWLBAND_SET_OLYMPIAN,
    CRAWLBAND_SET_SHADOWSTALKER,
    CRAWLBAND_SET_COUNT
};

typedef struct {
    int  req_count;     /* Pieces required for this tier (2, 3, or 4) */
    cptr desc;          /* Concise pure-ASCII summary shown in obj_info.c */
} crawlband_set_tier_t;

typedef struct {
    int                  id;
    cptr                 name;
    int                  num_pieces;
    int                  art_ids[CRAWLBAND_SET_MAX_PIECES];
    int                  num_tiers;
    crawlband_set_tier_t tiers[CRAWLBAND_SET_MAX_TIERS];
} crawlband_set_info_t;

/* Returns set id (0..CRAWLBAND_SET_COUNT-1) if artifact name1 belongs to a set, else -1. */
extern int crawlband_set_for_art(int name1);

/* Returns count of distinct pieces from set_id currently worn in equipment. */
extern int crawlband_set_count_worn(int set_id);

/* Returns TRUE if specific artifact name1 is currently worn in equipment. */
extern bool crawlband_set_art_is_worn(int name1);

/* Returns immutable metadata for set_id, or NULL if out of range. */
extern const crawlband_set_info_t *crawlband_set_info(int set_id);

/* Apply all active multi-piece set bonuses inside calc_bonuses(). */
extern void crawlband_sets_calc_bonuses(s16b stats[6]);

#endif /* INCLUDED_CRAWLBAND_SETS_H */
