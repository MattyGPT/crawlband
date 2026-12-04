#include "angband.h"
#include "crawlband_sets.h"

/*
 * Clean-room CrawlBand Multi-Piece Artifact Set Registry (Milestone 4)
 *
 * Artifact IDs match lib/edit/a_info.txt (398..410):
 *   Set 0 (Golem Mech-Panoply):   398, 399, 400, 401
 *   Set 1 (Archmage's Regalia):   402, 403, 404
 *   Set 2 (Olympian Aegis):       405, 406, 407
 *   Set 3 (Shadowstalker's Kit):  408, 409, 410
 */

static const crawlband_set_info_t _sets[CRAWLBAND_SET_COUNT] = {
    {
        CRAWLBAND_SET_GOLEM,
        "Golem Mech-Panoply",
        4,
        { 398, 399, 400, 401 },
        3,
        {
            { 2, "+25 AC, rShards" },
            { 3, "+3 STR/CON, Free Action" },
            { 4, "+60 AC, +100 Max HP, Stun/Cut Immunity, +5 Speed" }
        }
    },
    {
        CRAWLBAND_SET_ARCHMAGE,
        "Archmage's Regalia",
        3,
        { 402, 403, 404, 0 },
        2,
        {
            { 2, "+2 INT/WIS, Reduced Mana Cost" },
            { 3, "+2 Spellpower, Mana Regen, rDisen" }
        }
    },
    {
        CRAWLBAND_SET_OLYMPIAN,
        "Olympian Aegis",
        3,
        { 405, 406, 407, 0 },
        2,
        {
            { 2, "+10 To-Hit/To-Dam, rElec" },
            { 3, "+8 Speed, Reflection, Telepathy, Hold Life" }
        }
    },
    {
        CRAWLBAND_SET_SHADOWSTALKER,
        "Shadowstalker's Kit",
        3,
        { 408, 409, 410, 0 },
        2,
        {
            { 2, "+5 Stealth, See Invisible" },
            { 3, "+6 Speed, rDark, rBlind, +15% Accuracy/Crit" }
        }
    }
};

int crawlband_set_for_art(int name1)
{
    int s, i;
    if (name1 <= 0) return -1;
    for (s = 0; s < CRAWLBAND_SET_COUNT; s++)
    {
        for (i = 0; i < _sets[s].num_pieces; i++)
        {
            if (_sets[s].art_ids[i] == name1)
                return s;
        }
    }
    return -1;
}

bool crawlband_set_art_is_worn(int name1)
{
    int slot;
    if (name1 <= 0) return FALSE;
    for (slot = 1; slot <= equip_max(); slot++)
    {
        obj_ptr o = equip_obj(slot);
        if (o && o->name1 == name1)
            return TRUE;
    }
    return FALSE;
}

int crawlband_set_count_worn(int set_id)
{
    int i, count = 0;
    if (set_id < 0 || set_id >= CRAWLBAND_SET_COUNT)
        return 0;
    for (i = 0; i < _sets[set_id].num_pieces; i++)
    {
        if (crawlband_set_art_is_worn(_sets[set_id].art_ids[i]))
            count++;
    }
    return count;
}

const crawlband_set_info_t *crawlband_set_info(int set_id)
{
    if (set_id < 0 || set_id >= CRAWLBAND_SET_COUNT)
        return NULL;
    return &_sets[set_id];
}

void crawlband_sets_calc_bonuses(s16b stats[6])
{
    int c;

    /* Set 0: Golem Mech-Panoply (4-pc) */
    c = crawlband_set_count_worn(CRAWLBAND_SET_GOLEM);
    if (c >= 2)
    {
        p_ptr->to_a += 25;
        p_ptr->dis_to_a += 25;
        res_add(RES_SHARDS);
    }
    if (c >= 3)
    {
        stats[A_STR] += 3;
        stats[A_CON] += 3;
        p_ptr->free_act++;
    }
    if (c >= 4)
    {
        p_ptr->to_a += 60;
        p_ptr->dis_to_a += 60;
        p_ptr->no_stun = TRUE;
        p_ptr->no_cut = TRUE;
        p_ptr->pspeed += 5;
        /* +100 Max HP is applied in calc_hitpoints() */
    }

    /* Set 1: Archmage's Regalia (3-pc) */
    c = crawlband_set_count_worn(CRAWLBAND_SET_ARCHMAGE);
    if (c >= 2)
    {
        stats[A_INT] += 2;
        stats[A_WIS] += 2;
        p_ptr->dec_mana = TRUE;
    }
    if (c >= 3)
    {
        p_ptr->spell_power += 2;
        p_ptr->mana_regen = TRUE;
        res_add(RES_DISEN);
    }

    /* Set 2: Olympian Aegis (3-pc) */
    c = crawlband_set_count_worn(CRAWLBAND_SET_OLYMPIAN);
    if (c >= 2)
    {
        p_ptr->to_h_m += 10;
        p_ptr->to_d_m += 10;
        res_add(RES_ELEC);
    }
    if (c >= 3)
    {
        p_ptr->pspeed += 8;
        p_ptr->reflect = TRUE;
        p_ptr->telepathy = TRUE;
        p_ptr->hold_life++;
    }

    /* Set 3: Shadowstalker's Kit (3-pc) */
    c = crawlband_set_count_worn(CRAWLBAND_SET_SHADOWSTALKER);
    if (c >= 2)
    {
        p_ptr->skills.stl += 5;
        p_ptr->see_inv++;
    }
    if (c >= 3)
    {
        p_ptr->pspeed += 6;
        res_add(RES_DARK);
        res_add(RES_BLIND);
        p_ptr->to_h_m += 15;
        p_ptr->skills.thn += 30;
        p_ptr->skills.thb += 30;
    }
}
