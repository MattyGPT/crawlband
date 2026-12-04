/* File: death_log.c */

/*
 * CrawlBand Post-Death Damage Ring Buffer (Milestone 2A).
 *
 * Copyright (c) 2026 CrawlBand contributors.
 * Licensed under the GNU General Public License, version 2 or later.
 */

#include "angband.h"
#include "death_log.h"

static death_log_entry_t _ring[DEATH_LOG_MAX];
static int _head = 0;   /* index of next write */
static int _count = 0;  /* number of valid entries (0..DEATH_LOG_MAX) */

void death_log_clear(void)
{
    int i;
    for (i = 0; i < DEATH_LOG_MAX; i++)
        WIPE(&_ring[i], death_log_entry_t);
    _head = 0;
    _count = 0;
}

void death_log_record(const char *source, const char *type,
                      int raw_dmg, int net_dmg,
                      int hp_before, int hp_after)
{
    death_log_entry_t *e = &_ring[_head];

    e->turn = game_turn;
    my_strcpy(e->source, (source && source[0]) ? source : "unknown", sizeof(e->source));
    my_strcpy(e->type, (type && type[0]) ? type : "damage", sizeof(e->type));
    e->raw_dmg = raw_dmg;
    e->net_dmg = net_dmg;
    e->hp_before = hp_before;
    e->hp_after = hp_after;

    _head = (_head + 1) % DEATH_LOG_MAX;
    if (_count < DEATH_LOG_MAX)
        _count++;
}

int death_log_count(void)
{
    return _count;
}

const death_log_entry_t *death_log_get(int idx)
{
    int start;

    if (idx < 0 || idx >= _count) return NULL;
    start = (_count < DEATH_LOG_MAX) ? 0 : _head;
    return &_ring[(start + idx) % DEATH_LOG_MAX];
}
