#ifndef INCLUDED_CRAWLBAND_UX_H
#define INCLUDED_CRAWLBAND_UX_H

#include "angband.h"

/*
 * CrawlBand UX helpers (Milestones 1 & 2A):
 * - Safe World Fast-Travel Atlas UI (Towns + Discovered Dungeons)
 * - Category-First Global Stash Search (Carried, Floor, Home, Museum, Visited Shops)
 * - Sustained Utility Buffs Toggle Menu
 * - Dualswap Quick-Swap
 * - Post-Death Damage Recap UI & Dump Integration
 * - One-Key Ignore / Auto-Pickup Rule Appender
 * - KimchiCrawl-style Visual Item Tier Coloring (Fixed Artifact / Randart / Ego)
 */

extern void do_cmd_world_travel(void);
extern void do_cmd_stash_search(void);
extern void do_cmd_sustained_buffs(void);
extern void do_cmd_dualswap(void);
extern void do_cmd_knowledge_ego_glossary(void);
extern void crawlband_show_death_recap(void);
extern void crawlband_append_death_recap(doc_ptr doc);

/* One-key Mogaminator ignore/autopick prompt (implemented in src/autopick.c) */
extern bool autopick_quick_rule_ui(object_type *o_ptr);

/* Returns TERM_YELLOW (Fixed Lore Artifact), TERM_VIOLET (Random Artifact),
 * TERM_L_BLUE (Ego), or 0 (use standard tval/flavor color). */
extern byte crawlband_obj_tier_attr(object_type *o_ptr);
extern cptr crawlband_obj_tier_label(object_type *o_ptr);

#endif /* INCLUDED_CRAWLBAND_UX_H */
