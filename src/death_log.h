/* File: death_log.h */

/*
 * CrawlBand Post-Death Damage Ring Buffer (Milestone 2A).
 *
 * Copyright (c) 2026 CrawlBand contributors.
 * Licensed under the GNU General Public License, version 2 or later.
 */

#ifndef INCLUDED_DEATH_LOG_H
#define INCLUDED_DEATH_LOG_H

#include "h-basic.h"

#define DEATH_LOG_MAX 24

typedef struct death_log_entry_s
{
    s32b turn;
    char source[64];
    char type[32];
    int  raw_dmg;
    int  net_dmg;
    int  hp_before;
    int  hp_after;
} death_log_entry_t;

extern void death_log_clear(void);
extern void death_log_record(const char *source, const char *type,
                             int raw_dmg, int net_dmg,
                             int hp_before, int hp_after);
extern int  death_log_count(void);
extern const death_log_entry_t *death_log_get(int idx);

#endif /* INCLUDED_DEATH_LOG_H */
