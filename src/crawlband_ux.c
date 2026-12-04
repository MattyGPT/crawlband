#include "crawlband_ux.h"
#include "death_log.h"
#include "equip_sim.h"
#include "home.h"
#include "shop.h"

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
    vec_sort(v, _cmp_dun_depth);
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

                if (d_ptr->hint_offset && *(d_text + d_ptr->hint_offset))
                {
                    doc_printf(doc, "      <color:B>Hint:</color> <color:w>%.64s</color>\n",
                        d_text + d_ptr->hint_offset);
                }
                if (d_ptr->reward_offset && *(d_text + d_ptr->reward_offset))
                {
                    doc_printf(doc, "      <color:G>Reward:</color> <color:y>%.62s</color>\n",
                        d_text + d_ptr->reward_offset);
                }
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
    int     page_size = MIN(10, MAX(4, (ui_doc_menu_rect().cy - 9) / 3));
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

/************************************************************************
 * Category-First Global Stash Search (DCSS 0.35 style)
 ************************************************************************/
enum {
    STASH_SRC_ALL = 0,
    STASH_SRC_CARRIED,
    STASH_SRC_FLOOR,
    STASH_SRC_HOME,
    STASH_SRC_MUSEUM,
    STASH_SRC_SHOPS,
    STASH_SRC_COUNT
};

enum {
    STASH_CAT_WEAPONS = 0,
    STASH_CAT_ARCHERY,
    STASH_CAT_ARMOR,
    STASH_CAT_JEWELRY,
    STASH_CAT_DEVICES,
    STASH_CAT_CONSUMABLES,
    STASH_CAT_BOOKS,
    STASH_CAT_OTHER,
    STASH_CAT_COUNT
};

static cptr _stash_cat_names[STASH_CAT_COUNT] = {
    "Weapons", "Archery", "Armor", "Jewelry",
    "Devices", "Potions & Scrolls", "Spellbooks", "Other"
};

static cptr _stash_src_names[STASH_SRC_COUNT] = {
    "All", "Carried", "Floor", "Home", "Museum", "Shops"
};

typedef struct _stash_item_s
{
    object_type *obj;
    int          source;
    int          cat;
    int          town_id;
    int          x, y;
    char         loc_tag[40];
    char         name[MAX_NLEN];
    char         search_blob[512];
} _stash_item_t, *_stash_item_ptr;

static vec_ptr _stash_collect_vec = NULL;
static int     _stash_collect_src = STASH_SRC_CARRIED;
static int     _stash_collect_town = 0;
static cptr    _stash_collect_tag = "";

static int _stash_classify(object_type *o_ptr)
{
    if (object_is_melee_weapon(o_ptr) || o_ptr->tval == TV_DIGGING)
        return STASH_CAT_WEAPONS;
    if (o_ptr->tval == TV_BOW || object_is_ammo(o_ptr) || o_ptr->tval == TV_QUIVER)
        return STASH_CAT_ARCHERY;
    if (object_is_armour(o_ptr))
        return STASH_CAT_ARMOR;
    if (o_ptr->tval == TV_RING || o_ptr->tval == TV_AMULET || o_ptr->tval == TV_LITE)
        return STASH_CAT_JEWELRY;
    if (obj_is_device(o_ptr))
        return STASH_CAT_DEVICES;
    if (o_ptr->tval == TV_POTION || o_ptr->tval == TV_SCROLL || o_ptr->tval == TV_FOOD)
        return STASH_CAT_CONSUMABLES;
    if (o_ptr->tval >= TV_LIFE_BOOK && o_ptr->tval <= TV_NECROMANCY_BOOK)
        return STASH_CAT_BOOKS;
    return STASH_CAT_OTHER;
}

static bool _stristr(cptr haystack, cptr needle)
{
    int i, j;
    int nlen;
    if (!needle || !*needle) return TRUE;
    if (!haystack) return FALSE;
    nlen = (int)strlen(needle);
    for (i = 0; haystack[i]; i++)
    {
        for (j = 0; j < nlen; j++)
        {
            if (!haystack[i + j]) return FALSE;
            if (tolower((unsigned char)haystack[i + j]) != tolower((unsigned char)needle[j]))
                break;
        }
        if (j == nlen) return TRUE;
    }
    return FALSE;
}

static void _stash_build_blob(_stash_item_ptr it)
{
    u32b flgs[OF_ARRAY_SIZE];
    int i;
    char *dst = it->search_blob;
    size_t sz = sizeof(it->search_blob);
    cptr tier = crawlband_obj_tier_label(it->obj);

    my_strcpy(dst, it->name, sz);
    my_strcat(dst, " ", sz);
    my_strcat(dst, it->loc_tag, sz);
    if (tier)
    {
        my_strcat(dst, " ", sz);
        my_strcat(dst, tier, sz);
    }

    if (obj_is_identified(it->obj) || (it->obj->ident & IDENT_STORE))
    {
        obj_flags_known(it->obj, flgs);
        for (i = RES_BEGIN; i < RES_END; i++)
        {
            int f_res = res_get_object_flag(i);
            int f_imm = res_get_object_immune_flag(i);
            if ((f_res != OF_INVALID && have_flag(flgs, f_res))
                || (f_imm != OF_INVALID && have_flag(flgs, f_imm)))
            {
                my_strcat(dst, " r", sz);
                my_strcat(dst, res_name(i), sz);
            }
        }
        if (have_flag(flgs, OF_FREE_ACT))   my_strcat(dst, " free action fa", sz);
        if (have_flag(flgs, OF_SEE_INVIS))  my_strcat(dst, " see invisible sinv", sz);
        if (have_flag(flgs, OF_TELEPATHY))  my_strcat(dst, " telepathy esp", sz);
        if (have_flag(flgs, OF_HOLD_LIFE))  my_strcat(dst, " hold life hl", sz);
        if (have_flag(flgs, OF_REFLECT))    my_strcat(dst, " reflection", sz);
        if (have_flag(flgs, OF_LEVITATION)) my_strcat(dst, " levitation", sz);
        if (have_flag(flgs, OF_SPEED))      my_strcat(dst, " speed", sz);
        if (have_flag(flgs, OF_REGEN))      my_strcat(dst, " regeneration regen", sz);
        if (have_flag(flgs, OF_REGEN_MANA)) my_strcat(dst, " mana regen", sz);
        if (have_flag(flgs, OF_DEC_MANA))   my_strcat(dst, " dec mana", sz);
        if (have_flag(flgs, OF_BLOWS))      my_strcat(dst, " extra blows", sz);
        if (have_flag(flgs, OF_STEALTH))    my_strcat(dst, " stealth", sz);
        if (have_flag(flgs, OF_SLAY_EVIL) || have_flag(flgs, OF_KILL_EVIL))
            my_strcat(dst, " slay evil", sz);
        if (have_flag(flgs, OF_SLAY_DRAGON) || have_flag(flgs, OF_KILL_DRAGON))
            my_strcat(dst, " slay dragon", sz);
        if (have_flag(flgs, OF_SLAY_DEMON) || have_flag(flgs, OF_KILL_DEMON))
            my_strcat(dst, " slay demon", sz);
        if (have_flag(flgs, OF_SLAY_UNDEAD) || have_flag(flgs, OF_KILL_UNDEAD))
            my_strcat(dst, " slay undead", sz);
    }
}

static void _stash_add_obj(object_type *o_ptr)
{
    _stash_item_ptr it;
    if (!o_ptr || !o_ptr->k_idx) return;
    if (!_stash_collect_vec) return;

    it = malloc(sizeof(_stash_item_t));
    memset(it, 0, sizeof(_stash_item_t));
    it->obj = o_ptr;
    it->source = _stash_collect_src;
    it->cat = _stash_classify(o_ptr);
    it->town_id = _stash_collect_town;
    if (_stash_collect_src == STASH_SRC_FLOOR)
    {
        it->x = o_ptr->loc.x;
        it->y = o_ptr->loc.y;
    }
    my_strcpy(it->loc_tag, _stash_collect_tag, sizeof(it->loc_tag));
    object_desc(it->name, o_ptr, 0);
    _stash_build_blob(it);
    vec_add(_stash_collect_vec, it);
}

static bool _stash_museum_pred(object_type *o_ptr)
{
    if (o_ptr && o_ptr->k_idx)
        _stash_add_obj(o_ptr);
    return FALSE;
}

static cptr _shop_short_name(int which)
{
    switch (which)
    {
    case SHOP_GENERAL:      return "Gen";
    case SHOP_ARMORY:       return "Armor";
    case SHOP_WEAPON:       return "Weap";
    case SHOP_TEMPLE:       return "Temple";
    case SHOP_ALCHEMIST:    return "Alch";
    case SHOP_MAGIC:        return "Magic";
    case SHOP_BLACK_MARKET: return "BM";
    case SHOP_BOOK:         return "Book";
    case SHOP_JEWELER:      return "Jewel";
    case SHOP_SHROOMERY:    return "Shroom";
    case SHOP_DRAGON:       return "Dragon";
    default:                return "Shop";
    }
}

static int _cmp_stash_items(const void *a, const void *b)
{
    const _stash_item_t *ia = (const _stash_item_t *)a;
    const _stash_item_t *ib = (const _stash_item_t *)b;
    if (ia->cat != ib->cat) return ia->cat - ib->cat;
    if (ia->source != ib->source) return ia->source - ib->source;
    return strcmp(ia->name, ib->name);
}

static vec_ptr _stash_collect_all(void)
{
    int i, t, s;
    char tag[40];
    vec_ptr all = vec_alloc(free);

    _stash_collect_vec = all;

    /* 1. Carried: Equip, Pack, Quiver */
    _stash_collect_src = STASH_SRC_CARRIED;
    _stash_collect_town = 0;
    _stash_collect_tag = "Equip";
    equip_for_each(_stash_add_obj);
    _stash_collect_tag = "Pack";
    pack_for_each(_stash_add_obj);
    _stash_collect_tag = "Quiver";
    quiver_for_each(_stash_add_obj);

    /* 2. Current Floor (discovered items) */
    _stash_collect_src = STASH_SRC_FLOOR;
    _stash_collect_town = 0;
    for (i = 1; i < max_o_idx; i++)
    {
        object_type *o_ptr = &o_list[i];
        int dy, dx;
        if (!o_ptr->k_idx) continue;
        if (!(o_ptr->marked & OM_FOUND)) continue;
        if (o_ptr->tval == TV_GOLD) continue;
        dy = o_ptr->loc.y - py;
        dx = o_ptr->loc.x - px;
        strnfmt(tag, sizeof(tag), "Floor (%c%d,%c%d)",
            dy >= 0 ? 'S' : 'N', ABS(dy),
            dx >= 0 ? 'E' : 'W', ABS(dx));
        _stash_collect_tag = tag;
        _stash_add_obj(o_ptr);
    }

    /* 3. Home */
    _stash_collect_src = STASH_SRC_HOME;
    _stash_collect_town = 0;
    _stash_collect_tag = "Home";
    home_for_each(_stash_add_obj);

    /* 4. Museum */
    _stash_collect_src = STASH_SRC_MUSEUM;
    _stash_collect_town = 0;
    _stash_collect_tag = "Museum";
    (void)museum_count(_stash_museum_pred);

    /* 5. Visited Town Shops */
    _stash_collect_src = STASH_SRC_SHOPS;
    for (t = TOWN_MIN; t <= TOWN_MAX_STD; t++)
    {
        town_ptr town;
        if (!town_visited(t) && !p_ptr->wizard) continue;
        town = towns_get_town(t);
        if (!town) continue;
        _stash_collect_town = t;
        for (s = SHOP_GENERAL; s <= SHOP_DRAGON; s++)
        {
            shop_ptr shop;
            if (s == SHOP_HOME || s == SHOP_MUSEUM) continue;
            shop = town_get_shop(town, s);
            if (!shop) continue;
            strnfmt(tag, sizeof(tag), "%.8s:%s", town_name(t), _shop_short_name(s));
            _stash_collect_tag = tag;
            shop_for_each(shop, _stash_add_obj);
        }
    }

    _stash_collect_vec = NULL;
    vec_sort(all, _cmp_stash_items);
    return all;
}

static vec_ptr _stash_filter(vec_ptr all, int src_filter, cptr query)
{
    int i;
    vec_ptr out = vec_alloc(NULL);
    for (i = 0; i < vec_length(all); i++)
    {
        _stash_item_ptr it = vec_get(all, i);
        if (src_filter != STASH_SRC_ALL && it->source != src_filter)
            continue;
        if (query && *query && !_stristr(it->search_blob, query))
            continue;
        vec_add(out, it);
    }
    return out;
}

static void _render_stash(doc_ptr doc, vec_ptr matches, int src_filter, cptr query, int page, int page_size)
{
    int i;
    int total = vec_length(matches);
    int start = page * page_size;
    int stop = MIN(total, start + page_size);
    int page_ct = total ? (total - 1) / page_size + 1 : 1;
    int last_cat = -1;

    doc_clear(doc);
    doc_insert(doc, "<style:table>");
    doc_printf(doc, "<color:B>Global Stash Search</color>  Filter: <color:y>%s</color>  (%d match%s)\n",
        (query && *query) ? query : "<all>",
        total, total == 1 ? "" : "es");

    for (i = 0; i < STASH_SRC_COUNT; i++)
    {
        if (i) doc_insert(doc, " ");
        doc_printf(doc, "<color:%c>[%d:%s]</color>",
            i == src_filter ? 'G' : 'D', i + 1, _stash_src_names[i]);
    }
    doc_newline(doc);
    doc_insert(doc, "<color:D>------------------------------------------------------------------------</color>\n");

    if (total == 0)
    {
        doc_insert(doc, " <color:D>No matching items found. Press / to change filter or 1-6 for source.</color>\n");
    }
    else
    {
        for (i = start; i < stop; i++)
        {
            _stash_item_ptr it = vec_get(matches, i);
            char key = (char)('a' + (i - start));
            byte tier = crawlband_obj_tier_attr(it->obj);
            char col = tier ? attr_to_attr_char(tier) : 'w';

            if (it->cat != last_cat)
            {
                doc_printf(doc, "<color:o>-- %s --</color>\n", _stash_cat_names[it->cat]);
                last_cat = it->cat;
            }
            doc_printf(doc, " <color:y>%c)</color> <color:%c>%-44.44s</color> <color:B>%-18.18s</color>\n",
                key, col, it->name, it->loc_tag);
        }
    }

    if (page_ct > 1)
    {
        doc_printf(doc, "\n <color:B>Page %d of %d</color> (<color:y>Space</color>/<color:y>PgDn</color>/<color:y>PgUp</color>)\n",
            page + 1, page_ct);
    }

    doc_newline(doc);
    doc_insert(doc, "<color:B>[</color><color:y>/</color>: Search  <color:y>1-6</color>/<color:y>Tab</color>: Source  <color:y>a-z</color>: Inspect  <color:y>A-Z</color>: Travel  <color:y>ESC</color>: Close<color:B>]</color>");
    doc_insert(doc, "</style>");
}

void do_cmd_stash_search(void)
{
    char query[64] = "";
    int  src_filter = STASH_SRC_ALL;
    int  page = 0;
    int  page_size = MIN(20, MAX(8, ui_doc_menu_rect().cy - 12));
    vec_ptr all = _stash_collect_all();
    vec_ptr matches = NULL;
    doc_ptr doc = doc_alloc(MIN(80, MAX(68, ui_doc_menu_rect().cx)));
    bool travel_floor = FALSE;
    int  tx = 0, ty = 0;
    int  travel_town = 0;

    /* Start directly with a quick filter prompt (Enter for all items) */
    Term_save();
    prt("Stash Search (name/flag, Enter for all): ", 0, 0);
    if (!askfor(query, sizeof(query) - 1))
    {
        Term_load();
        doc_free(doc);
        vec_free(all);
        return;
    }

    matches = _stash_filter(all, src_filter, query);

    for (;;)
    {
        int cmd;
        int total = vec_length(matches);
        int page_ct = total ? (total - 1) / page_size + 1 : 1;

        _render_stash(doc, matches, src_filter, query, page, page_size);
        Term_load();
        doc_sync_menu(doc);

        cmd = inkey_special(TRUE);
        if (cmd == ESCAPE)
            break;
        else if (cmd == '/')
        {
            Term_load();
            prt("Stash Search (name/flag, Enter for all): ", 0, 0);
            if (askfor(query, sizeof(query) - 1))
            {
                vec_free(matches);
                matches = _stash_filter(all, src_filter, query);
                page = 0;
            }
        }
        else if (cmd == KTRL('I'))
        {
            src_filter = (src_filter + 1) % STASH_SRC_COUNT;
            vec_free(matches);
            matches = _stash_filter(all, src_filter, query);
            page = 0;
        }
        else if (cmd >= '1' && cmd <= '6')
        {
            src_filter = cmd - '1';
            vec_free(matches);
            matches = _stash_filter(all, src_filter, query);
            page = 0;
        }
        else if (cmd == ' ' || cmd == SKEY_PGDOWN)
        {
            if (page_ct > 1) page = (page + 1) % page_ct;
        }
        else if (cmd == SKEY_PGUP)
        {
            if (page_ct > 1) page = (page + page_ct - 1) % page_ct;
        }
        else if (cmd >= 'a' && cmd <= 'z')
        {
            int idx = page * page_size + (cmd - 'a');
            if (idx >= 0 && idx < total)
            {
                _stash_item_ptr it = vec_get(matches, idx);
                Term_load();
                obj_display(it->obj);
            }
            else bell();
        }
        else if (cmd >= 'A' && cmd <= 'Z')
        {
            int idx = page * page_size + (cmd - 'A');
            if (idx >= 0 && idx < total)
            {
                _stash_item_ptr it = vec_get(matches, idx);
                if (it->source == STASH_SRC_FLOOR && in_bounds(it->y, it->x))
                {
                    travel_floor = TRUE;
                    tx = it->x;
                    ty = it->y;
                    break;
                }
                else if (it->source == STASH_SRC_SHOPS && it->town_id)
                {
                    travel_town = it->town_id;
                    break;
                }
                else
                {
                    bell();
                }
            }
            else bell();
        }
    }

    Term_load();
    doc_free(doc);
    vec_free(matches);
    vec_free(all);

    if (travel_floor)
    {
        travel_begin(TRAVEL_MODE_NORMAL, tx, ty);
    }
    else if (travel_town)
    {
        if (no_wilderness || dun_level > 0)
            msg_format("That item is in %s. Recall to the surface to fast-travel.", town_name(travel_town));
        else if (get_check(format("Fast-travel to %s? ", town_name(travel_town))))
            wild_fast_travel_to(TRUE, travel_town);
    }
}

/************************************************************************
 * Sustained Utility Buffs Toggle Menu
 ************************************************************************/
typedef struct _sustain_def_s
{
    u32b mask;
    int  sp_cost;
    int  min_lev;
    cptr name;
    cptr desc;
} _sustain_def_t;

static const _sustain_def_t _sustain_defs[] = {
    { SUSTAIN_BLESSED,   SUSTAIN_SP_BLESSED,    5, "Bless",              "+5 AC, +10 to-hit" },
    { SUSTAIN_HERO,      SUSTAIN_SP_HERO,       5, "Heroism",            "Fear immunity, +12 to-hit, +10 HP" },
    { SUSTAIN_RES_ACID,  SUSTAIN_SP_RES_ELEM,  10, "Oppose Acid",        "Temporary Acid resistance" },
    { SUSTAIN_RES_ELEC,  SUSTAIN_SP_RES_ELEM,  10, "Oppose Electricity", "Temporary Electricity resistance" },
    { SUSTAIN_RES_FIRE,  SUSTAIN_SP_RES_ELEM,  10, "Oppose Fire",        "Temporary Fire resistance" },
    { SUSTAIN_RES_COLD,  SUSTAIN_SP_RES_ELEM,  10, "Oppose Cold",        "Temporary Cold resistance" },
    { SUSTAIN_PROT_EVIL, SUSTAIN_SP_PROT_EVIL, 12, "Prot. from Evil",    "Deflects weaker evil melee" },
    { SUSTAIN_SEE_INVIS, SUSTAIN_SP_SEE_INVIS, 12, "See Invisible",      "Reveal invisible monsters" },
    { SUSTAIN_SHIELD,    SUSTAIN_SP_SHIELD,    15, "Magic Shield",       "+50 AC" },
    { SUSTAIN_LEVITATE,  SUSTAIN_SP_LEVITATE,  15, "Levitation",         "Float over traps and chasms" },
    { SUSTAIN_RES_POIS,  SUSTAIN_SP_RES_POIS,  20, "Oppose Poison",      "Temporary Poison resistance" },
    { SUSTAIN_REGEN,     SUSTAIN_SP_REGEN,     20, "Regeneration",       "Accelerated HP/SP recovery" },
    { SUSTAIN_ESP,       SUSTAIN_SP_ESP,       25, "Telepathy (ESP)",    "Sense sentient monsters" },
};

#define _SUSTAIN_DEF_CT ((int)(sizeof(_sustain_defs) / sizeof(_sustain_defs[0])))

void do_cmd_sustained_buffs(void)
{
    doc_ptr doc = doc_alloc(MIN(76, MAX(60, ui_doc_menu_rect().cx)));
    int i;

    if (p_ptr->msp <= 0 && !p_ptr->sustained_buffs)
    {
        doc_free(doc);
        msg_print("You have no mana pool to sustain utility buffs.");
        return;
    }

    Term_save();
    for (;;)
    {
        int cmd;
        int reserved = sustained_buffs_sp_cost(p_ptr->sustained_buffs);

        doc_clear(doc);
        doc_insert(doc, "<style:table>");
        doc_insert(doc, "<color:B>Sustained Utility Buffs</color> (Reserve Max SP for continuous buffs)\n");
        doc_printf(doc, " Level: <color:w>%d</color>   Current Max SP: <color:G>%d</color>   Reserved SP: <color:y>%d</color>\n",
            p_ptr->lev, p_ptr->msp, reserved);
        doc_insert(doc, "<color:D>----------------------------------------------------------------------</color>\n");
        doc_insert(doc, " <color:w>Key  Buff                Lv  Cost   State   Effect</color>\n");

        for (i = 0; i < _SUSTAIN_DEF_CT; i++)
        {
            bool active = BOOL(p_ptr->sustained_buffs & _sustain_defs[i].mask);
            bool unlocked = (p_ptr->lev >= _sustain_defs[i].min_lev || p_ptr->wizard);
            char state_buf[12];
            char state_col;

            if (active)
            {
                my_strcpy(state_buf, "[ON]", sizeof(state_buf));
                state_col = 'G';
            }
            else if (!unlocked)
            {
                strnfmt(state_buf, sizeof(state_buf), "[Lv%2d]", _sustain_defs[i].min_lev);
                state_col = 'D';
            }
            else
            {
                my_strcpy(state_buf, "[OFF]", sizeof(state_buf));
                state_col = 'w';
            }

            doc_printf(doc, " <color:%c>%c)</color>   <color:%c>%-19.19s</color> %2d  %2d SP  <color:%c>%-6.6s</color>  <color:%c>%s</color>\n",
                unlocked ? 'y' : 'D',
                (char)('a' + i),
                active ? 'G' : (unlocked ? 'w' : 'D'),
                _sustain_defs[i].name,
                _sustain_defs[i].min_lev,
                _sustain_defs[i].sp_cost,
                state_col,
                state_buf,
                unlocked ? 'w' : 'D',
                _sustain_defs[i].desc);
        }

        doc_newline(doc);
        doc_insert(doc, "<color:B>[</color><color:y>a-m</color>: Toggle Buff  <color:y>0</color>: Clear All  <color:y>ESC</color>: Done<color:B>]</color>");
        doc_insert(doc, "</style>");

        Term_load();
        doc_sync_menu(doc);

        cmd = inkey_special(TRUE);
        if (cmd == ESCAPE || cmd == '\r' || cmd == ' ')
            break;
        else if (cmd == '0')
        {
            p_ptr->sustained_buffs = 0;
            p_ptr->update |= (PU_BONUS | PU_MANA);
            p_ptr->redraw |= (PR_MANA | PR_STATUS | PR_EFFECTS);
            update_stuff();
        }
        else if (cmd >= 'a' && cmd < 'a' + _SUSTAIN_DEF_CT)
        {
            int idx = cmd - 'a';
            u32b bit = _sustain_defs[idx].mask;
            if (p_ptr->sustained_buffs & bit)
            {
                p_ptr->sustained_buffs &= ~bit;
            }
            else
            {
                if (p_ptr->lev < _sustain_defs[idx].min_lev && !p_ptr->wizard)
                {
                    bell();
                    continue;
                }
                if (p_ptr->msp < _sustain_defs[idx].sp_cost)
                {
                    bell();
                    continue;
                }
                p_ptr->sustained_buffs |= bit;
            }
            p_ptr->update |= (PU_BONUS | PU_MANA);
            p_ptr->redraw |= (PR_MANA | PR_STATUS | PR_EFFECTS);
            update_stuff();
        }
    }

    Term_load();
    doc_free(doc);
}

/************************************************************************
 * Dualswap Quick-Swap (BcadrenCrawl style)
 ************************************************************************/
static bool _obj_has_swap_inscrip(object_type *o_ptr)
{
    cptr insc;
    if (!o_ptr || !o_ptr->inscription) return FALSE;
    insc = quark_str(o_ptr->inscription);
    if (!insc) return FALSE;
    if (strstr(insc, "@w1") || strstr(insc, "@w2") || strstr(insc, "@swap") || strstr(insc, "@K"))
        return TRUE;
    return FALSE;
}

void do_cmd_dualswap(void)
{
    slot_t hand_slot = 0;
    slot_t slot;
    object_type *cur = NULL;
    object_type *best_inscribed = NULL;
    object_type *best_fallback = NULL;
    object_type *cand = NULL;
    char o_name[MAX_NLEN];

    /* Locate primary weapon hand */
    for (slot = 1; slot <= equip_max(); slot++)
    {
        int st = equip_slot_type(slot);
        if (st == EQUIP_SLOT_WEAPON || st == EQUIP_SLOT_WEAPON_SHIELD)
        {
            hand_slot = slot;
            break;
        }
    }

    if (!hand_slot)
    {
        msg_print("Your body cannot wield a weapon to quick-swap.");
        return;
    }

    cur = equip_obj(hand_slot);
    if (cur && have_flag(cur->flags, OF_NO_REMOVE))
    {
        msg_print("You cannot swap out this item!");
        return;
    }
    if (cur && !equip_can_takeoff(cur))
    {
        msg_print("Your current weapon is cursed and cannot be swapped!");
        return;
    }

    /* Search pack for inscribed swap weapon first, then any melee/digger weapon */
    for (slot = 1; slot <= pack_max(); slot++)
    {
        object_type *o_ptr = pack_obj(slot);
        if (!o_ptr || !o_ptr->k_idx) continue;
        if (!object_is_melee_weapon(o_ptr) && o_ptr->tval != TV_DIGGING) continue;
        if (!equip_verify_slot(hand_slot, o_ptr)) continue;

        if (_obj_has_swap_inscrip(o_ptr))
        {
            best_inscribed = o_ptr;
            break;
        }
        if (!best_fallback)
            best_fallback = o_ptr;
    }

    cand = best_inscribed ? best_inscribed : best_fallback;
    if (!cand)
    {
        msg_print("No backup weapon in pack to quick-swap (inscribe @w1/@w2 or carry a second weapon).");
        return;
    }

    object_desc(o_name, cand, OD_NAME_ONLY);
    equip_wield(cand, hand_slot);
    obj_release(cand, OBJ_RELEASE_QUIET);
    energy_use = 100;
    msg_format("<color:G>Quick-swapped</color> to %s.", o_name);
}

/************************************************************************
 * Post-Death Damage Recap (ToME4 / DCSS style)
 ************************************************************************/
void crawlband_append_death_recap(doc_ptr doc)
{
    int ct = death_log_count();
    int start = (ct > 15) ? (ct - 15) : 0;
    int i;
    bool any_uncovered = FALSE;
    bool any_debuff = FALSE;

    doc_insert(doc, "  <color:r>=============== Post-Death Damage Recap ===============</color>\n");
    if (p_ptr->died_from[0])
        doc_printf(doc, "  Killed by: <color:R>%s</color> (Turn %ld)\n", p_ptr->died_from, (long)turn_real(game_turn));

    if (ct == 0)
    {
        doc_insert(doc, "  (No combat damage events recorded.)\n");
    }
    else
    {
        doc_insert(doc, "  <color:w>Turn    Source                      Type            Dmg (Raw->Net)  HP</color>\n");
        for (i = start; i < ct; i++)
        {
            const death_log_entry_t *e = death_log_get(i);
            char row_col = 'w';
            if (!e) continue;
            if (e->hp_after <= 0)
                row_col = 'R';
            else if (_stristr(e->type, "dispel"))
                row_col = 'v';
            else if (p_ptr->mhp > 0 && e->net_dmg >= p_ptr->mhp / 3)
                row_col = 'r';
            else if (e->net_dmg > 0)
                row_col = 'y';

            doc_printf(doc, "  <color:%c>%-7ld %-27.27s %-15.15s %4d -> %-4d   %d->%d</color>\n",
                row_col,
                (long)e->turn,
                e->source,
                e->type,
                e->raw_dmg,
                e->net_dmg,
                e->hp_before,
                e->hp_after);
        }
    }

    /* Uncovered resistances at death */
    doc_insert(doc, "  Uncovered resists: <indent>");
    for (i = RES_BEGIN; i < RES_END; i++)
    {
        if (res_pct_known(i) <= 0)
        {
            if (any_uncovered) doc_insert(doc, ", ");
            doc_printf(doc, "<color:r>%s</color>", res_name(i));
            any_uncovered = TRUE;
        }
    }
    if (!any_uncovered) doc_insert(doc, "<color:G>None</color>");
    doc_insert(doc, "</indent>\n");

    /* Active debuffs at death */
    doc_insert(doc, "  Active debuffs   : <indent>");
    if (p_ptr->paralyzed) { if (any_debuff) doc_insert(doc, ", "); doc_insert(doc, "<color:R>Paralyzed</color>"); any_debuff = TRUE; }
    if (p_ptr->blind)     { if (any_debuff) doc_insert(doc, ", "); doc_insert(doc, "<color:r>Blind</color>"); any_debuff = TRUE; }
    if (p_ptr->confused)  { if (any_debuff) doc_insert(doc, ", "); doc_insert(doc, "<color:r>Confused</color>"); any_debuff = TRUE; }
    if (p_ptr->poisoned)  { if (any_debuff) doc_insert(doc, ", "); doc_printf(doc, "<color:g>Poisoned(%d)</color>", p_ptr->poisoned); any_debuff = TRUE; }
    if (p_ptr->stun)      { if (any_debuff) doc_insert(doc, ", "); doc_printf(doc, "<color:o>Stun(%d)</color>", p_ptr->stun); any_debuff = TRUE; }
    if (p_ptr->cut)       { if (any_debuff) doc_insert(doc, ", "); doc_printf(doc, "<color:r>Cut(%d)</color>", p_ptr->cut); any_debuff = TRUE; }
    if (p_ptr->afraid)    { if (any_debuff) doc_insert(doc, ", "); doc_insert(doc, "<color:y>Afraid</color>"); any_debuff = TRUE; }
    if (p_ptr->image)     { if (any_debuff) doc_insert(doc, ", "); doc_insert(doc, "<color:v>Hallucinating</color>"); any_debuff = TRUE; }
    if (p_ptr->slow)      { if (any_debuff) doc_insert(doc, ", "); doc_insert(doc, "<color:y>Slowed</color>"); any_debuff = TRUE; }
    if (!any_debuff) doc_insert(doc, "<color:G>None</color>");
    doc_insert(doc, "</indent>\n\n");
}

void crawlband_show_death_recap(void)
{
    doc_ptr doc = doc_alloc(MIN(80, MAX(68, ui_screen_rect().cx)));

    doc_insert(doc, "<style:table>");
    crawlband_append_death_recap(doc);
    doc_insert(doc, "  <color:B>[Press <color:y>Any Key</color> to Continue]</color>\n");
    doc_insert(doc, "</style>");

    screen_save();
    Term_clear();
    if (doc_cursor(doc).y < ui_screen_rect().cy - 2)
    {
        doc_sync_term(doc, doc_range_all(doc), doc_pos_create(0, 1));
        inkey();
    }
    else
    {
        doc_display(doc, "Post-Death Recap", 0);
    }
    screen_load();
    doc_free(doc);
}

/************************************************************************
 * In-Game Searchable Ego & Flag Glossary (DCSS 0.35 style)
 ************************************************************************/
static void _ego_slots_str(u32b type, char *buf, size_t sz)
{
    buf[0] = '\0';
    if (type & EGO_TYPE_WEAPON)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Weap", sz); }
    if (type & EGO_TYPE_DIGGER)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Dig", sz); }
    if (type & EGO_TYPE_BOW)          { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Bow", sz); }
    if (type & EGO_TYPE_AMMO)         { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Ammo", sz); }
    if (type & EGO_TYPE_QUIVER)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Quiv", sz); }
    if (type & EGO_TYPE_SHIELD)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Shld", sz); }
    if (type & EGO_TYPE_BODY_ARMOR)   { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Armor", sz); }
    if (type & EGO_TYPE_ROBE)         { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Robe", sz); }
    if (type & EGO_TYPE_DRAGON_ARMOR) { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "DSM", sz); }
    if (type & EGO_TYPE_CLOAK)        { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Cloak", sz); }
    if (type & EGO_TYPE_HELMET)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Helm", sz); }
    if (type & EGO_TYPE_CROWN)        { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Crown", sz); }
    if (type & EGO_TYPE_GLOVES)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Glove", sz); }
    if (type & EGO_TYPE_BOOTS)        { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Boots", sz); }
    if (type & EGO_TYPE_RING)         { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Ring", sz); }
    if (type & EGO_TYPE_AMULET)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Amul", sz); }
    if (type & EGO_TYPE_LITE)         { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Lite", sz); }
    if (type & EGO_TYPE_DEVICE)       { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Dev", sz); }
    if (type & EGO_TYPE_HARP)         { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Harp", sz); }
    if (type & EGO_TYPE_SPECIAL)      { if (buf[0]) my_strcat(buf, "/", sz); my_strcat(buf, "Spec", sz); }
    if (!buf[0]) my_strcpy(buf, "Misc", sz);
}

static void _ego_flags_summary(ego_ptr e_ptr, char *buf, size_t sz)
{
    int i;
    buf[0] = '\0';
    for (i = 0; i < 6; i++)
    {
        if (have_flag(e_ptr->flags, OF_STR + i))
        {
            if (buf[0]) my_strcat(buf, " ", sz);
            my_strcat(buf, stat_names[i], sz);
        }
    }
    for (i = RES_BEGIN; i < RES_END; i++)
    {
        int flg = res_get_object_flag(i);
        if (flg != OF_INVALID && have_flag(e_ptr->flags, flg))
        {
            if (buf[0]) my_strcat(buf, " ", sz);
            my_strcat(buf, "r", sz);
            my_strcat(buf, res_name(i), sz);
        }
    }
    if (have_flag(e_ptr->flags, OF_SPEED))       { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Speed", sz); }
    if (have_flag(e_ptr->flags, OF_FREE_ACT))    { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "FreeAct", sz); }
    if (have_flag(e_ptr->flags, OF_SEE_INVIS))   { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "SeeInv", sz); }
    if (have_flag(e_ptr->flags, OF_TELEPATHY))   { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "ESP", sz); }
    if (have_flag(e_ptr->flags, OF_HOLD_LIFE))   { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "HoldLife", sz); }
    if (have_flag(e_ptr->flags, OF_REFLECT))     { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Reflect", sz); }
    if (have_flag(e_ptr->flags, OF_LEVITATION))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Levitate", sz); }
    if (have_flag(e_ptr->flags, OF_REGEN))       { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Regen", sz); }
    if (have_flag(e_ptr->flags, OF_DEC_MANA))    { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "DecMana", sz); }
    if (have_flag(e_ptr->flags, OF_EASY_SPELL))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "EasySpell", sz); }
    if (have_flag(e_ptr->flags, OF_SPELL_POWER)) { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "SpellPow", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_CHAOS)) { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "ChaosBrand", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_FIRE))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "FireBrand", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_COLD))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "ColdBrand", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_ELEC))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "ElecBrand", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_ACID))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "AcidBrand", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_POIS))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "PoisBrand", sz); }
    if (have_flag(e_ptr->flags, OF_BRAND_VAMP))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Vampiric", sz); }
    if (have_flag(e_ptr->flags, OF_SLAY_EVIL))   { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "SlayEvil", sz); }
    if (have_flag(e_ptr->flags, OF_SLAY_DRAGON)) { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "SlayDrag", sz); }
    if (have_flag(e_ptr->flags, OF_SLAY_DEMON))  { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "SlayDemon", sz); }
    if (have_flag(e_ptr->flags, OF_SLAY_UNDEAD)) { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "SlayUndead", sz); }
    if (have_flag(e_ptr->flags, OF_BLOWS))       { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Blows", sz); }
    if (have_flag(e_ptr->flags, OF_STEALTH))     { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, "Stealth", sz); }
    if (have_flag(e_ptr->flags, OF_SLOW_DIGEST)) { if (buf[0]) my_strcat(buf, " ", sz); my_strcat(buf, classic_hunger ? "SlowDig" : "MetabEff", sz); }
    if (!buf[0]) my_strcpy(buf, "(random / special)", sz);
}

static void _show_ego_detail(ego_ptr e_ptr)
{
    doc_ptr doc = doc_alloc(MIN(76, MAX(60, ui_doc_menu_rect().cx)));
    char slots[96];
    char flags[320];

    _ego_slots_str(e_ptr->type, slots, sizeof(slots));
    _ego_flags_summary(e_ptr, flags, sizeof(flags));

    doc_insert(doc, "<style:table>");
    doc_printf(doc, "<color:B>%s</color> <color:D>(Ego #%lu)</color>\n",
        e_name + e_ptr->name, (unsigned long)e_ptr->id);
    doc_insert(doc, "<color:D>--------------------------------------------------------------------</color>\n");
    doc_printf(doc, "  Slots      : <color:y>%s</color>\n", slots);
    doc_printf(doc, "  Depth/Rare : <color:w>Min L%d", e_ptr->level);
    if (e_ptr->max_level) doc_printf(doc, " - Max L%d", e_ptr->max_level);
    doc_printf(doc, " (Rarity %d)</color>\n", e_ptr->rarity);
    if (e_ptr->max_to_h || e_ptr->max_to_d || e_ptr->max_to_a || e_ptr->max_pval)
    {
        doc_printf(doc, "  Max Bonus  : <color:G>To-Hit +%d  To-Dam +%d  To-AC +%d  Pval +%d</color>\n",
            e_ptr->max_to_h, e_ptr->max_to_d, e_ptr->max_to_a, e_ptr->max_pval);
    }
    doc_printf(doc, "  Key Flags  : <indent><color:G>%s</color></indent>\n", flags);
    if (e_ptr->text && *(e_text + e_ptr->text))
    {
        doc_newline(doc);
        doc_printf(doc, "  <indent><color:w>%s</color></indent>\n", e_text + e_ptr->text);
    }
    doc_newline(doc);
    doc_insert(doc, "  <color:B>[Press <color:y>Any Key</color> to Return]</color>\n");
    doc_insert(doc, "</style>");

    screen_save();
    Term_clear();
    doc_sync_term(doc, doc_range_all(doc), doc_pos_create(0, 1));
    inkey();
    screen_load();
    doc_free(doc);
}

static int _cmp_ego_name(const void *a, const void *b)
{
    const ego_type *ea = (const ego_type *)a;
    const ego_type *eb = (const ego_type *)b;
    return strcmp(e_name + ea->name, e_name + eb->name);
}

void do_cmd_knowledge_ego_glossary(void)
{
    char query[64] = "";
    int  page = 0;
    int  page_size = MIN(22, MAX(8, ui_doc_menu_rect().cy - 9));
    vec_ptr all = vec_alloc(NULL);
    vec_ptr matches = NULL;
    doc_ptr doc = doc_alloc(MIN(80, MAX(68, ui_doc_menu_rect().cx)));
    int i;

    for (i = 1; i < max_e_idx; i++)
    {
        ego_ptr e_ptr = &e_info[i];
        if (!e_ptr->name) continue;
        if (!*(e_name + e_ptr->name)) continue;
        vec_add(all, e_ptr);
    }
    vec_sort(all, _cmp_ego_name);

    Term_save();
    for (;;)
    {
        int cmd;
        int total, start, stop, page_ct;

        vec_free(matches);
        matches = vec_alloc(NULL);
        for (i = 0; i < vec_length(all); i++)
        {
            ego_ptr e_ptr = vec_get(all, i);
            char slots[96];
            char flags[320];
            if (!query[0])
            {
                vec_add(matches, e_ptr);
                continue;
            }
            _ego_slots_str(e_ptr->type, slots, sizeof(slots));
            _ego_flags_summary(e_ptr, flags, sizeof(flags));
            if (_stristr(e_name + e_ptr->name, query)
                || _stristr(slots, query)
                || _stristr(flags, query)
                || (e_ptr->text && _stristr(e_text + e_ptr->text, query)))
            {
                vec_add(matches, e_ptr);
            }
        }

        total = vec_length(matches);
        page_ct = total ? (total - 1) / page_size + 1 : 1;
        if (page >= page_ct) page = page_ct - 1;
        if (page < 0) page = 0;
        start = page * page_size;
        stop = MIN(total, start + page_size);

        doc_clear(doc);
        doc_insert(doc, "<style:table>");
        doc_printf(doc, "<color:B>CrawlBand Ego & Flag Glossary</color>  Filter: <color:y>%s</color>  (%d egos)\n",
            query[0] ? query : "<all>", total);
        doc_insert(doc, "<color:D>------------------------------------------------------------------------</color>\n");
        doc_insert(doc, " <color:w>Key  Ego Name               Slots        Key Flags</color>\n");

        if (total == 0)
        {
            doc_insert(doc, " <color:D>No matching egos found. Press / to search again.</color>\n");
        }
        else
        {
            for (i = start; i < stop; i++)
            {
                ego_ptr e_ptr = vec_get(matches, i);
                char key = (char)('a' + (i - start));
                char slots[96];
                char flags[320];
                _ego_slots_str(e_ptr->type, slots, sizeof(slots));
                _ego_flags_summary(e_ptr, flags, sizeof(flags));
                doc_printf(doc, " <color:y>%c)</color>   <color:B>%-22.22s</color> <color:w>%-12.12s</color> <color:G>%-28.28s</color>\n",
                    key, e_name + e_ptr->name, slots, flags);
            }
        }

        if (page_ct > 1)
        {
            doc_printf(doc, "\n <color:B>Page %d of %d</color> (<color:y>Space</color>/<color:y>PgDn</color>/<color:y>PgUp</color>)\n",
                page + 1, page_ct);
        }
        doc_newline(doc);
        doc_insert(doc, "<color:B>[</color><color:y>/</color>: Filter  <color:y>a-z</color>: Details  <color:y>Space</color>: Next Page  <color:y>ESC</color>: Close<color:B>]</color>");
        doc_insert(doc, "</style>");

        Term_load();
        doc_sync_menu(doc);

        cmd = inkey_special(TRUE);
        if (cmd == ESCAPE)
            break;
        else if (cmd == '/')
        {
            Term_load();
            prt("Ego Glossary Search (name/slot/flag, Enter for all): ", 0, 0);
            if (askfor(query, sizeof(query) - 1))
                page = 0;
        }
        else if (cmd == ' ' || cmd == SKEY_PGDOWN || cmd == '3')
        {
            if (page_ct > 1) page = (page + 1) % page_ct;
        }
        else if (cmd == SKEY_PGUP || cmd == '9')
        {
            if (page_ct > 1) page = (page + page_ct - 1) % page_ct;
        }
        else if (cmd >= 'a' && cmd <= 'z')
        {
            int idx = start + (cmd - 'a');
            if (idx >= 0 && idx < total)
            {
                ego_ptr e_ptr = vec_get(matches, idx);
                Term_load();
                _show_ego_detail(e_ptr);
            }
            else bell();
        }
    }

    Term_load();
    vec_free(matches);
    vec_free(all);
    doc_free(doc);
}
