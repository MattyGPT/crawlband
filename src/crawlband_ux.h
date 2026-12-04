#ifndef INCLUDED_CRAWLBAND_UX_H
#define INCLUDED_CRAWLBAND_UX_H

#include "angband.h"

/*
 * CrawlBand Milestone 1 UX helpers:
 * - Safe World Fast-Travel Atlas UI (Towns + Discovered Dungeons)
 * - KimchiCrawl-style Visual Item Tier Coloring (Fixed Artifact / Randart / Ego)
 */

extern void do_cmd_world_travel(void);

/* Returns TERM_YELLOW (Fixed Lore Artifact), TERM_VIOLET (Random Artifact),
 * TERM_L_BLUE (Ego), or 0 (use standard tval/flavor color). */
extern byte crawlband_obj_tier_attr(object_type *o_ptr);
extern cptr crawlband_obj_tier_label(object_type *o_ptr);

#endif /* INCLUDED_CRAWLBAND_UX_H */
