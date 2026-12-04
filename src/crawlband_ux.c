#include "crawlband_ux.h"

#include <assert.h>

/************************************************************************
 * KimchiCrawl-style Visual Item Tier Coloring
 ************************************************************************/
byte crawlband_obj_tier_attr(object_type *o_ptr)
{
    if (!o_ptr || !o_ptr->k_idx) return 0;

    if (obj_is_identified(o_ptr) || (o_ptr->ident & IDENT_STORE))
    {
        if (object_is_fixed_artifact(o_ptr))
            return TERM_YELLOW;
        if (o_ptr->art_name)
            return TERM_VIOLET;
        if (object_is_ego(o_ptr))
            return TERM_L_BLUE;
    }
    else if (o_ptr->ident & IDENT_SENSE)
    {
        if (o_ptr->feeling == FEEL_SPECIAL || o_ptr->feeling == FEEL_TERRIBLE)
            return TERM_YELLOW;
        if (o_ptr->feeling == FEEL_EXCELLENT || o_ptr->feeling == FEEL_AWFUL)
            return TERM_L_BLUE;
    }

    return 0;
}

cptr crawlband_obj_tier_label(object_type *o_ptr)
{
    if (!o_ptr || !o_ptr->k_idx) return NULL;
    if (!obj_is_identified(o_ptr) && !(o_ptr->ident & IDENT_STORE)) return NULL;

    if (object_is_fixed_artifact(o_ptr))
        return "Artifact";
    if (o_ptr->art_name)
        return "Randart";
    if (object_is_ego(o_ptr))
        return "Ego";

    return NULL;
}

/************************************************************************
 * Safe World Fast-Travel Atlas UI (Towns & Discovered Dungeons)
 ************************************************************************/
static cptr _town_services_desc(int town_id)
{
    switch (town_id)
    {
    case TOWN_OUTPOST:  return "Shops, Home, Arena, Quests";
    case TOWN_TELMORA:  return "Shops, Home, Museum, Healer";
    case TOWN_MORIVANT: return "Shops, Black Market, Museum, Quests";
    case TOWN_ANGWIL:   return "Shops, Museum, Enchant/Reforge, Quests";
    case TOWN_ANAMBAR:  return "Shops, Magic, Quests";
    case TOWN_THALOS:   return "Shops, Home, Black Market, Quests";
    case TOWN_ZUL:      return "Black Market, Arena, Quests";
    default:            return "Town";
    }
}

static int _cmp_dun_depth(const void *a, const void *b)
{
    const dungeon_info_type *da = (const dungeon_info_type *)a;
    const dungeon_info_type *db = (const dungeon_info_type *)b;
    if (da->mindepth < db->mindepth) return -1;
    if (da->mindepth > db->mindepth) return 1;
    if (da->maxdepth < db->maxdepth) return -1;
    if (da->maxdepth > db->maxdepth) return 1;
    return da->id - db->id;
}

static bool _dun_is_discovered(int dun_id)
{
    if (dun_id <= 0 || dun_id >= max_d_idx) return FALSE;
    if (!d_info[dun_id].maxdepth) return FALSE;
    if (d_info[dun_id].flags1 & (DF1_RANDOM | DF1_SUPPRESSED)) return FALSE;
    if (!p_ptr->total_winner && !p_ptr->wizard && (d_info[dun_id].flags1 & DF1_WINNER)) return FALSE;
    if (p_ptr->wizard) return TRUE;
    if (max_dlv[dun_id] > 0) return TRUE;
    if (dungeon_flags[dun_id] & DUNGEON_DISCOVERED) return TRUE;
    return FALSE;
}

static vec_ptr _collect_discovered_dungeons(void)
{
    int i;
    vec_ptr v = vec_alloc(NULL);
    for (i = 1; i < max_d_idx; i++)
    {
        if (!_dun_is_discovered(i)) continue;
        vec_add(v, &d_info[i]);
    }
    vec_sort(v, (vec_cmp_f)_cmp_dun_depth);
    return v;
}

static void _render_atlas(doc_ptr doc, int tab, int page, int page_size, vec_ptr dungeons, bool can_travel)
{
    int i;
    int town_discovered = 0;

    for (i = TOWN_MIN; i <= TOWN_MAX_STD; i++)
    {
        if (town_visited(i) || p_ptr->wizard)
            town_discovered++;
    }

    doc_clear(doc);
    doc_insert(doc, "<style:table>");
    doc_insert(doc, "<color:B>CrawlBand World Atlas & Fast-Travel</color>\n");

    if (no_wilderness)
        doc_insert(doc, "<color:y>[Atlas View Only -- Wilderness is disabled]</color>\n");
    else if (!can_travel)
        doc_insert(doc, "<color:y>[Read-Only Atlas -- Recall to the surface to fast-travel]</color>\n");
    else
        doc_insert(doc, "<color:G>[Safe Fast-Travel Ready -- Choose any discovered destination]</color>\n");

    doc_printf(doc, "<color:%c>1) Towns (%d/%d)</color> <color:b>|</color> <color:%c>2) Dungeons (%d discovered)</color>\n",
        tab == 0 ? 'G' : 'D', town_discovered, TOWN_MAX_STD - TOWN_MIN + 1,
        tab == 1 ? 'G' : 'D', vec_length(dungeons));
    doc_insert(doc, "<color:D>------------------------------------------------------------------------</color>\n");

    if (tab == 0)
    {
        doc_insert(doc, " <color:w>Key  Town            Services</color>\n");
        for (i = TOWN_MIN; i <= TOWN_MAX_STD; i++)
        {
            char key = (char)('a' + (i - TOWN_MIN));
            bool visited = town_visited(i) || p_ptr->wizard;
            bool is_cur = (dun_level == 0 && !p_ptr->wild_mode && p_ptr->town_num == i);

            if (!visited)
            {
                doc_printf(doc, " <color:D> %c)  ???             (Undiscovered)</color>\n", key);
                continue;
            }

            doc_printf(doc, " <color:%c> %c)  %-15.15s</color> <color:w>%s</color>%s\n",
                is_cur ? 'B' : 'y',
                key,
                town_name(i),
                _town_services_desc(i),
                is_cur ? " <color:G>(Current)</color>" : "");
        }
    }
    else
    {
        int total = vec_length(dungeons);
        int start = page * page_size;
        int stop = MIN(total, start + page_size);
        int page_ct = total ? (total - 1) / page_size + 1 : 1;

        if (total == 0)
        {
            doc_insert(doc, " <color:D>You have not discovered any dungeons yet. Explore the wilderness!</color>\n");
        }
        else
        {
            doc_insert(doc, " <color:w>Key  Dungeon                Depth    Best   Status</color>\n");
            for (i = start; i < stop; i++)
            {
                dungeon_info_type *d_ptr = vec_get(dungeons, i);
                char key = (char)('a' + (i - start));
                char depth_buf[16];
                char best_buf[16];
                bool conquered = dungeon_conquered(d_ptr->id);
                bool collapsed = BOOL(dungeon_flags[d_ptr->id] & DUNGEON_NO_ENTRANCE);

                strnfmt(depth_buf, sizeof(depth_buf), "L%d-%d", d_ptr->mindepth, d_ptr->maxdepth);
                if (max_dlv[d_ptr->id] > 0)
                    strnfmt(best_buf, sizeof(best_buf), "L%d", max_dlv[d_ptr->id]);
                else
                    strnfmt(best_buf, sizeof(best_buf), "--");

                doc_printf(doc, " <color:%c> %c)</color>  <color:w>%-22.22s</color> %-8.8s %-6.6s ",
                    collapsed ? 'D' : 'y',
                    key,
                    d_name + d_ptr->name,
                    depth_buf,
                    best_buf);

                if (conquered)
                    doc_insert(doc, "<color:G>[Conquered]</color>");
                else if (collapsed)
                    doc_insert(doc, "<color:D>[Collapsed]</color>");
                else if (d_ptr->final_guardian && r_info[d_ptr->final_guardian].max_num > 0)
                    doc_printf(doc, "<color:y>[Guardian: %.22s]</color>", r_name + r_info[d_ptr->final_guardian].name);
                else
                    doc_insert(doc, "<color:B>[Open]</color>");

                if (d_ptr->flags1 & DF1_NO_MAGIC)
                    doc_insert(doc, " <color:r>[No-Magic]</color>");

                doc_newline(doc);
            }
        }

        if (page_ct > 1)
        {
            doc_printf(doc, "\n <color:B>Page %d of %d</color> (<color:y>Space</color>/<color:y>PgDn</color>/<color:y>PgUp</color>)\n",
                page + 1, page_ct);
        }
    }

    doc_newline(doc);
    doc_insert(doc, "<color:B>[</color><color:y>a-z</color>: Travel  <color:y>/</color> or <color:y>1/2</color>: Switch Tab  <color:y>ESC</color>: Close<color:B>]</color>");
    doc_insert(doc, "</style>");
}

void do_cmd_world_travel(void)
{
    int     tab = 0;
    int     page = 0;
    int     page_size = MIN(26, MAX(8, ui_doc_menu_rect().cy - 9));
    vec_ptr dungeons = _collect_discovered_dungeons();
    doc_ptr doc = doc_alloc(MIN(80, MAX(60, ui_doc_menu_rect().cx)));
    bool    can_travel = (!no_wilderness && dun_level == 0 && !quests_get_current() && !p_ptr->inside_arena && !p_ptr->inside_battle);
    bool    do_travel = FALSE;
    bool    travel_is_town = FALSE;
    int     travel_idx = 0;
    bool    warn_cant_travel = FALSE;

    Term_save();
    for (;;)
    {
        int cmd;
        int total_d = vec_length(dungeons);
        int page_ct = total_d ? (total_d - 1) / page_size + 1 : 1;

        _render_atlas(doc, tab, page, page_size, dungeons, can_travel);
        Term_load();
        doc_sync_menu(doc);

        cmd = inkey_special(TRUE);
        if (cmd == ESCAPE || cmd == 'Q')
            break;
        else if (cmd == '/' || cmd == '\\' || cmd == KTRL('I'))
        {
            tab = 1 - tab;
            page = 0;
        }
        else if (cmd == '1')
        {
            tab = 0;
            page = 0;
        }
        else if (cmd == '2')
        {
            tab = 1;
            page = 0;
        }
        else if (tab == 1 && (cmd == ' ' || cmd == SKEY_PGDOWN || cmd == '3'))
        {
            if (page_ct > 1) page = (page + 1) % page_ct;
        }
        else if (tab == 1 && (cmd == SKEY_PGUP || cmd == '9'))
        {
            if (page_ct > 1) page = (page + page_ct - 1) % page_ct;
        }
        else if (cmd >= 'a' && cmd <= 'z')
        {
            int idx = cmd - 'a';
            if (tab == 0)
            {
                int town_id = TOWN_MIN + idx;
                if (town_id < TOWN_MIN || town_id > TOWN_MAX_STD)
                {
                    bell();
                    continue;
                }
                if (!town_visited(town_id) && !p_ptr->wizard)
                {
                    bell();
                    continue;
                }
                if (!can_travel)
                {
                    warn_cant_travel = TRUE;
                    break;
                }
                do_travel = TRUE;
                travel_is_town = TRUE;
                travel_idx = town_id;
                break;
            }
            else
            {
                int list_idx = page * page_size + idx;
                dungeon_info_type *d_ptr;
                if (list_idx < 0 || list_idx >= total_d)
                {
                    bell();
                    continue;
                }
                d_ptr = vec_get(dungeons, list_idx);
                if (!can_travel)
                {
                    warn_cant_travel = TRUE;
                    break;
                }
                if (dungeon_flags[d_ptr->id] & DUNGEON_NO_ENTRANCE)
                {
                    bell();
                    continue;
                }
                do_travel = TRUE;
                travel_is_town = FALSE;
                travel_idx = d_ptr->id;
                break;
            }
        }
    }

    Term_load();
    doc_free(doc);
    vec_free(dungeons);

    if (warn_cant_travel)
    {
        if (no_wilderness)
            msg_print("Fast-travel is disabled in no-wilderness mode.");
        else
            msg_print("Recall to the surface to fast-travel.");
    }
    else if (do_travel)
    {
        wild_fast_travel_to(travel_is_town, travel_idx);
    }
}
