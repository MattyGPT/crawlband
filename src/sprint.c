#include "angband.h"
#include "rooms.h"
#include "sprint.h"
#include "crawlband_sets.h"
#include "sdl2-vfx.h"
#include "sdl2-audio.h"

#include <ctype.h>

/*
 * CrawlBand Data-Driven Sprint & Micro-Game Engine (v1.2.0 / v7.3.5)
 */

static sprint_def_t _sprints[SPRINT_MAX_MODES];
static int          _sprint_count = 0;
static bool         _sprint_initialized = FALSE;

static char         _cli_slug[SPRINT_SLUG_LEN] = "";

/* Active runtime state (persisted in v7.3.5 savefiles) */
static int          _active_idx = -1;
static int          _cur_wave = 0;
static int          _cur_stage = 0;
static int          _cur_floor = 0;
static int          _guardians_slain = 0;
static bool         _vault_unsealed = FALSE;
static bool         _sprint_won = FALSE;
static bool         _sprint_endless = FALSE;
static bool         _draft_pending = FALSE;
static bool         _stage_cleared = FALSE;
static u32b         _win_turn = 0;
static u32b         _stage_items_granted_mask = 0;

/* Parser scratch state */
static sprint_def_t *_parse_def = NULL;
static room_ptr      _parse_room = NULL;
static int           _parse_target_stage = 0;
static int           _parse_seen_stage = 0;

static void _trim_whitespace(char *s)
{
    char *p = s;
    int len;
    while (*p && isspace((unsigned char)*p)) p++;
    if (p != s) memmove(s, p, strlen(p) + 1);
    len = (int)strlen(s);
    while (len > 0 && isspace((unsigned char)s[len - 1]))
        s[--len] = '\0';
}

static bool _parse_item_spec(cptr arg, sprint_item_spec_t *out)
{
    int tval = 0, sval = 0, qty = 1, ego = 0;
    int n = sscanf(arg, "%d:%d:%d:%d", &tval, &sval, &qty, &ego);
    if (n < 2) return FALSE;
    out->tval = tval;
    out->sval = sval;
    out->qty = (qty > 0) ? qty : 1;
    out->ego_id = (ego > 0) ? ego : 0;
    return TRUE;
}

static void _parse_s_header(sprint_def_t *def, char *body)
{
    char *colon = strchr(body, ':');
    char *val;
    if (!colon) return;
    *colon = '\0';
    val = colon + 1;
    _trim_whitespace(body);
    _trim_whitespace(val);

    if (streq(body, "ID"))
        my_strcpy(def->slug, val, sizeof(def->slug));
    else if (streq(body, "NAME"))
        my_strcpy(def->name, val, sizeof(def->name));
    else if (streq(body, "CATEGORY"))
        my_strcpy(def->category, val, sizeof(def->category));
    else if (streq(body, "TAGLINE"))
        my_strcpy(def->tagline, val, sizeof(def->tagline));
    else if (streq(body, "DURATION"))
        my_strcpy(def->duration, val, sizeof(def->duration));
    else if (streq(body, "DIFFICULTY"))
        my_strcpy(def->difficulty, val, sizeof(def->difficulty));
    else if (streq(body, "DESC"))
    {
        if (def->desc[0])
            my_strcat(def->desc, " ", sizeof(def->desc));
        my_strcat(def->desc, val, sizeof(def->desc));
    }
    else if (streq(body, "MODE"))
    {
        if (streq(val, "WAVES")) def->mode = SPRINT_MODE_WAVES;
        else if (streq(val, "TOWER")) def->mode = SPRINT_MODE_TOWER;
        else if (streq(val, "STAGES")) def->mode = SPRINT_MODE_STAGES;
        else def->mode = SPRINT_MODE_MAP;
    }
    else if (streq(body, "XP_MULT"))
        def->xp_mult = MAX(50, atoi(val));
    else if (streq(body, "GOLD_MULT"))
        def->gold_mult = MAX(50, atoi(val));
    else if (streq(body, "START_LEVEL"))
        def->start_level = MAX(1, MIN(50, atoi(val)));
    else if (streq(body, "START_GOLD"))
        def->start_gold = MAX(0, atoi(val));
    else if (streq(body, "BASE_DEPTH"))
        def->base_depth = MAX(1, MIN(100, atoi(val)));
    else if (streq(body, "SHOP_TIER"))
        def->shop_tier = MAX(0, MIN(5, atoi(val)));
    else if (streq(body, "ALLOW_RECALL"))
        def->allow_recall = (atoi(val) != 0);
    else if (streq(body, "ALLOW_TELEPORT_LEVEL"))
        def->allow_teleport_level = (atoi(val) != 0);
    else if (streq(body, "RACE_FILTER"))
    {
        if (streq(val, "MONSTER_ONLY")) def->race_filter = SPRINT_RACE_MONSTER_ONLY;
        else if (streq(val, "STANDARD_ONLY")) def->race_filter = SPRINT_RACE_STANDARD_ONLY;
        else def->race_filter = SPRINT_RACE_ALL;
    }
    else if (streq(body, "DRAFT_MODE"))
        def->draft_mode = (atoi(val) != 0);
    else if (streq(body, "MUTAGEN_SHRINE"))
        def->mutagen_shrine = (atoi(val) != 0);
    else if (streq(body, "ALLOW_ENDLESS"))
        def->allow_endless = (atoi(val) != 0);
    else if (streq(body, "VAULT_SEAL"))
        def->vault_seal = (atoi(val) != 0);
    else if (streq(body, "WIN_CONDITION"))
    {
        char *c2 = strchr(val, ':');
        if (c2)
        {
            *c2 = '\0';
            if (streq(val, "CLEAR_WAVES")) def->win_type = SPRINT_WIN_CLEAR_WAVES;
            else if (streq(val, "CLEAR_STAGES")) def->win_type = SPRINT_WIN_CLEAR_STAGES;
            else def->win_type = SPRINT_WIN_KILL_BOSS;
            def->win_target = atoi(c2 + 1);
        }
    }
    else if (streq(body, "STARTER_ITEM"))
    {
        if (def->num_starter_items < SPRINT_MAX_STARTER_ITEMS)
        {
            if (_parse_item_spec(val, &def->starter_items[def->num_starter_items]))
                def->num_starter_items++;
        }
    }
    else if (streq(body, "WING_GUARDIAN"))
    {
        if (def->num_guardians < SPRINT_MAX_GUARDIANS)
        {
            int r_idx = atoi(val);
            if (r_idx > 0)
                def->wing_guardians[def->num_guardians++] = r_idx;
        }
    }
    else if (streq(body, "WAVE"))
    {
        /* S:WAVE:<num>:<depth>:<title>:<r1,r2,...> */
        if (def->num_waves < SPRINT_MAX_WAVES)
        {
            char *p1 = strchr(val, ':');
            char *p2 = p1 ? strchr(p1 + 1, ':') : NULL;
            char *p3 = p2 ? strchr(p2 + 1, ':') : NULL;
            if (p1 && p2 && p3)
            {
                sprint_wave_t *w = &def->waves[def->num_waves];
                char *mstr;
                *p1 = *p2 = *p3 = '\0';
                w->num = atoi(val);
                w->depth = MAX(1, atoi(p1 + 1));
                my_strcpy(w->title, p2 + 1, sizeof(w->title));
                w->num_mons = 0;
                mstr = p3 + 1;
                while (*mstr && w->num_mons < SPRINT_MAX_WAVE_MONS)
                {
                    char *comma = strchr(mstr, ',');
                    int r_idx;
                    if (comma) *comma = '\0';
                    r_idx = atoi(mstr);
                    if (r_idx > 0)
                        w->mon_ids[w->num_mons++] = r_idx;
                    if (!comma) break;
                    mstr = comma + 1;
                }
                def->num_waves++;
            }
        }
    }
    else if (streq(body, "FLOOR"))
    {
        /* S:FLOOR:<num>:<depth>:<boss_r_idx>:<title> */
        if (def->num_floors < SPRINT_MAX_FLOORS)
        {
            char *p1 = strchr(val, ':');
            char *p2 = p1 ? strchr(p1 + 1, ':') : NULL;
            char *p3 = p2 ? strchr(p2 + 1, ':') : NULL;
            if (p1 && p2 && p3)
            {
                sprint_floor_t *f = &def->floors[def->num_floors];
                *p1 = *p2 = *p3 = '\0';
                f->num = atoi(val);
                f->depth = MAX(1, atoi(p1 + 1));
                f->boss_r_idx = atoi(p2 + 1);
                my_strcpy(f->title, p3 + 1, sizeof(f->title));
                def->num_floors++;
            }
        }
    }
    else if (streq(body, "STAGE"))
    {
        /* S:STAGE:<num>:<depth>:<title> */
        if (def->num_stages < SPRINT_MAX_STAGES)
        {
            char *p1 = strchr(val, ':');
            char *p2 = p1 ? strchr(p1 + 1, ':') : NULL;
            if (p1 && p2)
            {
                sprint_stage_t *st = &def->stages[def->num_stages];
                *p1 = *p2 = '\0';
                st->num = atoi(val);
                st->depth = MAX(1, atoi(p1 + 1));
                my_strcpy(st->title, p2 + 1, sizeof(st->title));
                st->num_items = 0;
                def->num_stages++;
            }
        }
    }
    else if (streq(body, "STAGE_ITEM"))
    {
        if (def->num_stages > 0)
        {
            sprint_stage_t *st = &def->stages[def->num_stages - 1];
            if (st->num_items < 4)
            {
                if (_parse_item_spec(val, &st->items[st->num_items]))
                    st->num_items++;
            }
        }
    }
}

static errr _parse_sprint_header_cb(char *line, int options)
{
    (void)options;
    if (line[0] == 'S' && line[1] == ':')
    {
        if (_parse_def)
            _parse_s_header(_parse_def, line + 2);
        return ERROR_SUCCESS;
    }
    /* Ignore map lines during metadata scan */
    return ERROR_SUCCESS;
}

static errr _parse_sprint_map_cb(char *line, int options)
{
    if (line[0] == 'S' && line[1] == ':')
    {
        if (prefix(line + 2, "STAGE:"))
        {
            _parse_seen_stage = atoi(line + 8);
        }
        return ERROR_SUCCESS;
    }
    /* For multi-stage files, skip map lines not belonging to the active stage;
     * shared L: legends declared BEFORE the first S:STAGE: apply to all stages. */
    if (_parse_target_stage > 0 && _parse_seen_stage > 0 && _parse_seen_stage != _parse_target_stage)
        return ERROR_SUCCESS;

    if (_parse_room)
        return parse_room_line(_parse_room, line, options);
    return ERROR_SUCCESS;
}

static void _load_sprint_file(cptr slug)
{
    sprint_def_t *def;
    char relpath[128];

    if (_sprint_count >= SPRINT_MAX_MODES) return;
    def = &_sprints[_sprint_count];
    memset(def, 0, sizeof(sprint_def_t));
    my_strcpy(def->slug, slug, sizeof(def->slug));
    my_strcpy(def->name, slug, sizeof(def->name));
    my_strcpy(def->category, "Sprint", sizeof(def->category));
    my_strcpy(def->duration, "15-25 min", sizeof(def->duration));
    my_strcpy(def->difficulty, "Standard", sizeof(def->difficulty));
    def->xp_mult = 500;
    def->gold_mult = 300;
    def->start_level = 1;
    def->base_depth = 15;

    snprintf(relpath, sizeof(relpath), "sprints/%s.txt", slug);
    _parse_def = def;
    if (parse_edit_file(relpath, _parse_sprint_header_cb, 0) == ERROR_SUCCESS)
    {
        if (def->slug[0])
            _sprint_count++;
    }
    _parse_def = NULL;
}

void sprint_init(void)
{
    char buf[1024];
    FILE *fp;

    if (_sprint_initialized) return;
    _sprint_initialized = TRUE;
    _sprint_count = 0;

    path_build(buf, sizeof(buf), ANGBAND_DIR_EDIT, "sprints/index.txt");
    fp = my_fopen(buf, "r");
    if (!fp) return;

    while (my_fgets(fp, buf, sizeof(buf)) == 0)
    {
        _trim_whitespace(buf);
        if (!buf[0] || buf[0] == '#') continue;
        _load_sprint_file(buf);
    }
    my_fclose(fp);
}

void sprint_cleanup(void)
{
    _sprint_count = 0;
    _sprint_initialized = FALSE;
    _active_idx = -1;
}

int sprint_count(void)
{
    if (!_sprint_initialized) sprint_init();
    return _sprint_count;
}

const sprint_def_t *sprint_get(int idx)
{
    if (!_sprint_initialized) sprint_init();
    if (idx < 0 || idx >= _sprint_count) return NULL;
    return &_sprints[idx];
}

const sprint_def_t *sprint_find(cptr slug)
{
    int i;
    if (!slug || !slug[0]) return NULL;
    if (!_sprint_initialized) sprint_init();
    for (i = 0; i < _sprint_count; i++)
    {
        if (streq(_sprints[i].slug, slug))
            return &_sprints[i];
    }
    return NULL;
}

void sprint_set_cli_slug(cptr slug)
{
    if (slug && slug[0])
        my_strcpy(_cli_slug, slug, sizeof(_cli_slug));
    else
        _cli_slug[0] = '\0';
}

cptr sprint_get_cli_slug(void)
{
    return _cli_slug[0] ? _cli_slug : NULL;
}

bool sprint_select(cptr slug)
{
    int i;
    if (!slug || !slug[0])
    {
        sprint_clear();
        return FALSE;
    }
    if (!_sprint_initialized) sprint_init();
    for (i = 0; i < _sprint_count; i++)
    {
        if (streq(_sprints[i].slug, slug))
        {
            _active_idx = i;
            _cur_wave = 1;
            _cur_stage = 1;
            _cur_floor = 1;
            _guardians_slain = 0;
            _vault_unsealed = FALSE;
            _sprint_won = FALSE;
            _sprint_endless = FALSE;
            _draft_pending = FALSE;
            _stage_cleared = FALSE;
            _win_turn = 0;
            _stage_items_granted_mask = 0;
            return TRUE;
        }
    }
    return FALSE;
}

void sprint_clear(void)
{
    _active_idx = -1;
    _cur_wave = 0;
    _cur_stage = 0;
    _cur_floor = 0;
    _guardians_slain = 0;
    _vault_unsealed = FALSE;
    _sprint_won = FALSE;
    _sprint_endless = FALSE;
    _draft_pending = FALSE;
    _stage_cleared = FALSE;
    _win_turn = 0;
    _stage_items_granted_mask = 0;
}

bool sprint_active(void)
{
    return (_active_idx >= 0 && _active_idx < _sprint_count);
}

const sprint_def_t *sprint_current(void)
{
    if (!sprint_active()) return NULL;
    return &_sprints[_active_idx];
}

int sprint_xp_mult(void)
{
    const sprint_def_t *d = sprint_current();
    return d ? d->xp_mult : 100;
}

int sprint_gold_mult(void)
{
    const sprint_def_t *d = sprint_current();
    return d ? d->gold_mult : 100;
}

int sprint_shop_tier(void)
{
    const sprint_def_t *d = sprint_current();
    return d ? d->shop_tier : 0;
}

bool sprint_allow_recall(void)
{
    const sprint_def_t *d = sprint_current();
    return d ? d->allow_recall : TRUE;
}

bool sprint_allow_teleport_level(void)
{
    const sprint_def_t *d = sprint_current();
    return d ? d->allow_teleport_level : TRUE;
}

int sprint_race_filter(void)
{
    const sprint_def_t *d = sprint_current();
    return d ? d->race_filter : SPRINT_RACE_ALL;
}

int sprint_current_wave(void) { return _cur_wave; }
int sprint_current_stage(void) { return _cur_stage; }
int sprint_current_floor(void) { return _cur_floor; }
bool sprint_is_won(void) { return _sprint_won; }

bool sprint_uses_procedural_cave(void)
{
    const sprint_def_t *d = sprint_current();
    if (!d) return FALSE;
    return (d->mode == SPRINT_MODE_TOWER && dun_level > 0);
}

static void _grant_item_spec(const sprint_item_spec_t *spec, int depth)
{
    int k_idx = lookup_kind(spec->tval, spec->sval);
    object_type forge;
    if (!k_idx) return;
    object_prep(&forge, k_idx);
    if (spec->ego_id > 0)
    {
        apply_magic_ego = spec->ego_id;
        apply_magic(&forge, depth, AM_NO_FIXED_ART | AM_GOOD);
        apply_magic_ego = 0;
    }
    else if (object_is_device(&forge) || object_is_weapon_armour_ammo(&forge))
    {
        apply_magic(&forge, depth, AM_NO_FIXED_ART);
    }
    forge.number = (byte)MAX(1, MIN(99, spec->qty));
    obj_identify_fully(&forge);
    py_birth_obj(&forge);
}

void sprint_on_birth(void)
{
    const sprint_def_t *d = sprint_current();
    int i;
    if (!d) return;

    _cur_wave = 1;
    _cur_stage = 1;
    _cur_floor = 1;
    _guardians_slain = 0;
    _vault_unsealed = FALSE;
    _sprint_won = FALSE;
    _sprint_endless = FALSE;
    _draft_pending = FALSE;
    _stage_cleared = FALSE;
    _win_turn = 0;
    _stage_items_granted_mask = 0;

    if (d->start_gold > p_ptr->au)
        p_ptr->au = d->start_gold;

    if (d->start_level > 1 && p_ptr->lev < d->start_level)
    {
        s32b need = exp_requirement(d->start_level - 1) + 5;
        if (need > p_ptr->exp)
        {
            bool old_xtra = character_xtra;
            caster_info *ci = get_caster_info();
            int prim_stat = (ci && ci->which_stat >= 0 && ci->which_stat < MAX_STATS)
                ? ci->which_stat : A_STR;

            /* Suppress blocking stat-up / level-up modals before turn 0 renders */
            character_xtra = TRUE;
            p_ptr->exp = need;
            p_ptr->max_exp = need;
            p_ptr->max_max_exp = need;
            check_experience();
            while (p_ptr->p_stat > 0)
            {
                static const int order[4] = { A_CON, A_DEX, A_STR, A_WIS };
                int st = (p_ptr->p_stat % 2 == 0) ? prim_stat : order[p_ptr->p_stat % 4];
                (void)inc_stat(st);
                p_ptr->p_stat--;
            }
            p_ptr->update |= (PU_BONUS | PU_HP | PU_MANA);
            update_stuff();
            character_xtra = old_xtra;
            p_ptr->chp = p_ptr->mhp;
            p_ptr->csp = p_ptr->msp;
        }
    }

    for (i = 0; i < d->num_starter_items; i++)
        _grant_item_spec(&d->starter_items[i], d->base_depth);

    /* Launch directly into the Sprint dungeon (skip wilderness walking!) */
    p_ptr->wild_mode = FALSE;
    dungeon_type = DUNGEON_ANGBAND;
    if (d->mode == SPRINT_MODE_TOWER)
    {
        /* Start in Pocket Hub Town (pocket.txt map) with shops + '>' into Floor 1 */
        _cur_floor = 0;
        dun_level = 0;
    }
    else if (d->mode == SPRINT_MODE_STAGES && d->num_stages > 0)
    {
        dun_level = d->stages[0].depth;
    }
    else
    {
        dun_level = MAX(1, d->base_depth);
    }
    base_level = dun_level;
    p_ptr->update |= (PU_BONUS | PU_HP | PU_MANA);
}

static bool _find_spawn_tile(int min_dist, int *oy, int *ox)
{
    int tries;
    for (tries = 0; tries < 400; tries++)
    {
        int y = rand_range(1, cur_hgt - 2);
        int x = rand_range(1, cur_wid - 2);
        if (!in_bounds(y, x)) continue;
        if (y == py && x == px) continue;
        if (cave[y][x].m_idx) continue;
        if (!cave_have_flag_bold(y, x, FF_FLOOR)) continue;
        if (have_flag(f_info[cave[y][x].feat].flags, FF_STORE)) continue;
        if (have_flag(f_info[cave[y][x].feat].flags, FF_BLDG)) continue;
        if (distance(py, px, y, x) < min_dist) continue;
        *oy = y;
        *ox = x;
        return TRUE;
    }
    if (min_dist > 2)
        return _find_spawn_tile(2, oy, ox);
    return FALSE;
}

static int _count_hostiles(void)
{
    int i, ct = 0;
    for (i = 1; i < m_max; i++)
    {
        monster_type *m_ptr = &m_list[i];
        if (!m_ptr->r_idx) continue;
        if (is_hostile(m_ptr)) ct++;
    }
    return ct;
}

static void _spawn_wave(int wave_num)
{
    const sprint_def_t *d = sprint_current();
    int i, y, x;
    if (!d) return;

    if (wave_num >= 1 && wave_num <= d->num_waves)
    {
        const sprint_wave_t *w = &d->waves[wave_num - 1];
        dun_level = w->depth;
        base_level = w->depth;
        monster_level = w->depth;
        object_level = w->depth;
        cmsg_format(TERM_L_BLUE, "=== Wave %d/%d: %s (DL %d) ===",
            wave_num, d->win_target, w->title, w->depth);
        for (i = 0; i < w->num_mons; i++)
        {
            if (_find_spawn_tile(5, &y, &x))
                place_monster_aux(0, y, x, w->mon_ids[i], PM_NO_PET | PM_NO_KAGE);
        }
    }
    else if (_sprint_endless)
    {
        int depth = MIN(100, 75 + (wave_num - d->num_waves) * 4);
        int count = MIN(10, 4 + (wave_num - d->num_waves) / 2);
        dun_level = depth;
        base_level = depth;
        monster_level = depth;
        object_level = depth;
        cmsg_format(TERM_VIOLET, "=== Endless Wave %d (DL %d) ===", wave_num, depth);
        get_mon_num_prep(get_monster_hook(), NULL);
        for (i = 0; i < count; i++)
        {
            int r_idx = get_mon_num(depth);
            if (r_idx > 0 && _find_spawn_tile(5, &y, &x))
                place_monster_aux(0, y, x, r_idx, PM_NO_PET | PM_NO_KAGE);
        }
    }
    p_ptr->window |= PW_MONSTER_LIST;
}

static void _build_room_level(const sprint_def_t *d, int stage_num)
{
    room_ptr room = room_alloc(d->name);
    char relpath[128];
    transform_ptr xform;
    int panels_y, panels_x, y, x;

    snprintf(relpath, sizeof(relpath), "sprints/%s.txt", d->slug);
    _parse_room = room;
    _parse_target_stage = stage_num;
    _parse_seen_stage = 0;
    if (parse_edit_file(relpath, _parse_sprint_map_cb, 0) != ERROR_SUCCESS
        || !vec_length(room->map))
    {
        room_free(room);
        _parse_room = NULL;
        msg_format("Sprint map failed to load: %s", relpath);
        return;
    }
    _parse_room = NULL;
    room->type = ROOM_QUEST;

    xform = transform_alloc_room(room, size(MAX_WID, MAX_HGT));
    panels_y = xform->dest.cy / SCREEN_HGT;
    if (xform->dest.cy % SCREEN_HGT) panels_y++;
    if (panels_y < 1) panels_y = 1;
    cur_hgt = MIN(MAX_HGT, panels_y * SCREEN_HGT);

    panels_x = xform->dest.cx / SCREEN_WID;
    if (xform->dest.cx % SCREEN_WID) panels_x++;
    if (panels_x < 1) panels_x = 1;
    cur_wid = MIN(MAX_WID, panels_x * SCREEN_WID);

    for (y = 0; y < cur_hgt; y++)
    {
        for (x = 0; x < cur_wid; x++)
            cave[y][x].feat = feat_permanent;
    }

    get_mon_num_prep(get_monster_hook(), NULL);
    build_room_template_aux(room, xform, NULL);

    /* Illuminate handcrafted Sprint maps so hubs, corridors, colosseums,
     * vaults, and puzzle chambers render crisply in 32x32 tiles from turn 0
     * even before equipping a torch; doors/walls still block LOS normally. */
    {
        bool mark_town = (d->mode == SPRINT_MODE_TOWER && dun_level == 0);
        for (y = 0; y < cur_hgt; y++)
        {
            for (x = 0; x < cur_wid; x++)
            {
                cave[y][x].info |= CAVE_GLOW;
                if (mark_town)
                    cave[y][x].info |= (CAVE_MARK | CAVE_AWARE);
            }
        }
    }

    transform_free(xform);
    room_free(room);
}

void sprint_generate_level(void)
{
    const sprint_def_t *d = sprint_current();
    if (!d) return;

    if (d->mode == SPRINT_MODE_MAP || (d->mode == SPRINT_MODE_TOWER && dun_level == 0))
    {
        base_level = (d->mode == SPRINT_MODE_TOWER) ? 0 : d->base_depth;
        dun_level = base_level;
        object_level = MAX(1, d->base_depth);
        monster_level = MAX(1, d->base_depth);
        _build_room_level(d, 0);
        cmsg_format(TERM_L_BLUE, "=== %s: %s ===", d->name, d->tagline);
    }
    else if (d->mode == SPRINT_MODE_WAVES)
    {
        int depth = (_cur_wave >= 1 && _cur_wave <= d->num_waves)
            ? d->waves[_cur_wave - 1].depth : d->base_depth;
        base_level = depth;
        dun_level = depth;
        object_level = depth;
        monster_level = depth;
        _build_room_level(d, 0);
        _draft_pending = FALSE;
        _spawn_wave(_cur_wave);
    }
    else if (d->mode == SPRINT_MODE_STAGES)
    {
        int st_idx = MAX(0, MIN(d->num_stages - 1, _cur_stage - 1));
        int depth = (d->num_stages > 0) ? d->stages[st_idx].depth : d->base_depth;
        base_level = depth;
        dun_level = depth;
        object_level = depth;
        monster_level = depth;
        _stage_cleared = FALSE;
        _build_room_level(d, _cur_stage);

        if (d->num_stages > 0)
        {
            const sprint_stage_t *st = &d->stages[st_idx];
            cmsg_format(TERM_L_BLUE, "=== Stage %d/%d: %s (DL %d) ===",
                _cur_stage, d->win_target, st->title, st->depth);
            if (!(_stage_items_granted_mask & (1UL << st_idx)))
            {
                int i;
                _stage_items_granted_mask |= (1UL << st_idx);
                for (i = 0; i < st->num_items; i++)
                    _grant_item_spec(&st->items[i], st->depth);
            }
        }
    }
}

void sprint_post_tower_generate(void)
{
    const sprint_def_t *d = sprint_current();
    int fl_idx, y, x;
    if (!d || d->mode != SPRINT_MODE_TOWER || dun_level <= 0) return;

    fl_idx = MAX(0, MIN(d->num_floors - 1, _cur_floor - 1));
    if (d->num_floors > 0)
    {
        const sprint_floor_t *fl = &d->floors[fl_idx];
        cmsg_format(TERM_L_BLUE, "=== Pocket Band Floor %d/%d: %s (DL %d) ===",
            _cur_floor, d->num_floors, fl->title, fl->depth);
        if (fl->boss_r_idx > 0 && r_info[fl->boss_r_idx].max_num > 0)
        {
            if (_find_spawn_tile(8, &y, &x))
                place_monster_aux(0, y, x, fl->boss_r_idx, PM_NO_PET | PM_NO_KAGE);
        }
        /* Milestone Acquirement scroll on floors 3, 6, 9 */
        if ((_cur_floor == 3 || _cur_floor == 6 || _cur_floor == 9) && _find_spawn_tile(4, &y, &x))
        {
            int k_idx = lookup_kind(TV_SCROLL, SV_SCROLL_ACQUIREMENT);
            if (k_idx)
            {
                object_type forge;
                object_prep(&forge, k_idx);
                drop_near(&forge, -1, y, x);
            }
        }
    }
}

static void _sprint_trigger_victory(void)
{
    const sprint_def_t *d = sprint_current();
    if (!d || _sprint_won) return;

    _sprint_won = TRUE;
    _win_turn = game_turn;
    p_ptr->total_winner = TRUE;
    p_ptr->redraw |= PR_BASIC;

    msg_print(NULL);
    sdl2_vfx_popup(py, px, "VICTORY!", TERM_YELLOW);
    sdl2_audio_play(SFX_VICTORY);
    cmsg_format(TERM_L_GREEN, "********************************************************");
    cmsg_format(TERM_YELLOW,  "  VICTORY! You conquered %s!", d->name);
    cmsg_format(TERM_WHITE,   "  Turns: %d  |  Level: %d  |  Mode: %s",
        (int)game_turn, p_ptr->lev, d->category);
    cmsg_format(TERM_L_GREEN, "********************************************************");
    msg_print(NULL);

    if (d->allow_endless)
    {
        if (get_check("Continue into Endless Ziggurat for a high-wave score? "))
        {
            _sprint_endless = TRUE;
            _cur_wave++;
            _spawn_wave(_cur_wave);
        }
    }
}

static void _sprint_unseal_vault(cptr reason)
{
    int y, x, opened = 0;
    s16b feat_pgw = f_tag_to_index("PERMANENT_GLASS_WALL");
    s16b feat_lgd = f_tag_to_index("LOCKED_GLASS_DOOR_7");

    if (_vault_unsealed) return;
    _vault_unsealed = TRUE;

    for (y = 2; y < cur_hgt - 2; y++)
    {
        for (x = 2; x < cur_wid - 2; x++)
        {
            s16b f = cave[y][x].feat;
            if ((feat_pgw > 0 && f == feat_pgw) || (feat_lgd > 0 && f == feat_lgd))
            {
                cave_set_feat(y, x, feat_floor);
                opened++;
            }
        }
    }
    p_ptr->update |= (PU_VIEW | PU_LITE | PU_FLOW | PU_MONSTERS);
    p_ptr->redraw |= PR_MAP;
    cmsg_format(TERM_YELLOW, "A thunderous chime echoes (%s) -- the Central Crown Vault unseals! (%d seals broken)",
        reason, opened);
}

static void _make_draft_item(object_type *o_ptr, int slot_type, int depth)
{
    int tries;
    object_wipe(o_ptr);

    for (tries = 0; tries < 60; tries++)
    {
        int k_idx = 0;
        if (slot_type == 0) /* Offense: weapon / branded staff / sling / bow / spellbook */
        {
            static const int off_tvals[] = {
                TV_SWORD, TV_HAFTED, TV_POLEARM, TV_BOW, TV_WAND, TV_ROD
            };
            int tv = off_tvals[randint0(6)];
            k_idx = lookup_kind(tv, SV_ANY);
            if (!k_idx) continue;
            if (!object_is_device(o_ptr) && tv != TV_WAND && tv != TV_ROD
                && !equip_can_wield_kind(tv, k_info[k_idx].sval))
                continue;
            object_prep(o_ptr, k_idx);
            if (tv == TV_HAFTED && (o_ptr->sval == SV_WIZSTAFF || o_ptr->sval == SV_QUARTERSTAFF))
            {
                apply_magic_ego = EGO_WIZSTAFF_START + randint0(EGO_WIZSTAFF_END - EGO_WIZSTAFF_START + 1);
                apply_magic(o_ptr, depth + 10, AM_GOOD | AM_NO_FIXED_ART);
                apply_magic_ego = 0;
            }
            else
                apply_magic(o_ptr, depth + 10, AM_GOOD | (depth >= 45 ? AM_GREAT : 0));
            break;
        }
        else if (slot_type == 1) /* Defense: armor / shield / cloak / boots / ring / amulet */
        {
            static const int def_tvals[] = {
                TV_SOFT_ARMOR, TV_HARD_ARMOR, TV_DRAG_ARMOR, TV_SHIELD,
                TV_CLOAK, TV_HELM, TV_GLOVES, TV_BOOTS, TV_RING, TV_AMULET
            };
            int tv = def_tvals[randint0(10)];
            k_idx = lookup_kind(tv, SV_ANY);
            if (!k_idx) continue;
            if (!equip_can_wield_kind(tv, k_info[k_idx].sval))
                continue;
            object_prep(o_ptr, k_idx);
            apply_magic(o_ptr, depth + 10, AM_GOOD | (depth >= 45 ? AM_GREAT : 0));
            break;
        }
        else /* Utility / Consumable power pack */
        {
            int roll = randint0(5);
            if (roll == 0) k_idx = lookup_kind(TV_POTION, (depth >= 45) ? SV_POTION_STAR_HEALING : SV_POTION_HEALING);
            else if (roll == 1) k_idx = lookup_kind(TV_POTION, SV_POTION_SPEED);
            else if (roll == 2) k_idx = lookup_kind(TV_SCROLL, SV_SCROLL_ACQUIREMENT);
            else if (roll == 3) k_idx = lookup_kind(TV_POTION, SV_POTION_AUGMENTATION);
            else k_idx = lookup_kind(TV_STAFF, SV_ANY);
            if (!k_idx) continue;
            object_prep(o_ptr, k_idx);
            if (o_ptr->tval == TV_STAFF)
                apply_magic(o_ptr, depth + 10, AM_GOOD);
            else if (o_ptr->tval == TV_POTION)
                o_ptr->number = (byte)((roll == 3) ? 1 : 3);
            else
                o_ptr->number = 1;
            break;
        }
    }

    if (!o_ptr->k_idx)
    {
        int k_idx = lookup_kind(TV_POTION, SV_POTION_HEALING);
        object_prep(o_ptr, k_idx);
        o_ptr->number = 2;
    }
    obj_identify_fully(o_ptr);
    o_ptr->marked |= (OM_FOUND | OM_SPRINT_DRAFT);
}

static void _spawn_draft_pedestals(int depth)
{
    int i;
    static const int dy[3] = { -1, -1, -1 };
    static const int dx[3] = { -2,  0,  2 };

    _draft_pending = TRUE;
    cmsg_print(TERM_YELLOW, "Wave cleared! 3 Draft Pedestals materialize -- inspect them and pick ONE!");

    for (i = 0; i < 3; i++)
    {
        object_type forge;
        int ty = py + dy[i];
        int tx = px + dx[i];
        if (!in_bounds(ty, tx) || !cave_have_flag_bold(ty, tx, FF_FLOOR))
        {
            if (!_find_spawn_tile(1, &ty, &tx))
            {
                ty = py;
                tx = px;
            }
        }
        _make_draft_item(&forge, i, depth);
        drop_near(&forge, -1, ty, tx);
    }
    p_ptr->window |= PW_OBJECT_LIST;
}

static void _run_mutagen_shrine(void)
{
    static const int pool[] = {
        MUT_HYPER_STR, MUT_HYPER_INT, MUT_RESILIENT, MUT_STEEL_SKIN,
        MUT_SCALES, MUT_REGEN, MUT_LIMBER, MUT_MOTION,
        MUT_WARNING, MUT_UNYIELDING, MUT_ARCANE_MASTERY, MUT_GOOD_LUCK
    };
    int pool_n = (int)(sizeof(pool) / sizeof(pool[0]));
    int picks[3] = { 0, 0, 0 };
    int ct = 0, tries;
    char names[3][80];

    for (tries = 0; tries < 200 && ct < 3; tries++)
    {
        int m = pool[randint0(pool_n)];
        int j;
        bool dup = FALSE;
        if (mut_present(m)) continue;
        for (j = 0; j < ct; j++)
            if (picks[j] == m) dup = TRUE;
        if (dup) continue;
        picks[ct] = m;
        mut_name(m, names[ct]);
        ct++;
    }

    if (ct == 0)
    {
        msg_print("The Mutagen Shrine restores your vitality!");
        hp_player(p_ptr->mhp / 2);
        return;
    }

    msg_print(NULL);
    screen_save();
    Term_clear();
    c_put_str(TERM_L_GREEN, "=== Mutagen Shrine: Choose 1 Evolution Blessing ===", 2, 4);
    {
        int i;
        for (i = 0; i < ct; i++)
            c_put_str(TERM_YELLOW, format("  %d) %s", i + 1, names[i]), 4 + i * 2, 4);
    }
    c_put_str(TERM_L_WHITE, "Press 1-3 to accept your mutation (ESC for +50% heal): ", 12, 4);

    for (;;)
    {
        int ch = inkey();
        if (ch == ESCAPE)
        {
            screen_load();
            hp_player(p_ptr->mhp / 2);
            return;
        }
        if (ch >= '1' && ch < '1' + ct)
        {
            int idx = ch - '1';
            screen_load();
            mut_gain(picks[idx]);
            cmsg_format(TERM_L_GREEN, "The Mutagen Shrine imbues you with: %s!", names[idx]);
            p_ptr->update |= (PU_BONUS | PU_HP | PU_MANA);
            return;
        }
    }
}

void sprint_on_mon_kill(monster_type *m_ptr)
{
    const sprint_def_t *d = sprint_current();
    int i;
    if (!d || !m_ptr) return;

    /* 1. Direct Boss Win Condition */
    if (d->win_type == SPRINT_WIN_KILL_BOSS && m_ptr->r_idx == d->win_target)
    {
        _sprint_trigger_victory();
        return;
    }

    /* 2. Four Vaults: Wing Guardian Counter */
    if (d->vault_seal && !_vault_unsealed)
    {
        for (i = 0; i < d->num_guardians; i++)
        {
            if (d->wing_guardians[i] == m_ptr->r_idx)
            {
                _guardians_slain++;
                cmsg_format(TERM_YELLOW, "Wing Guardian defeated (%d/2 to unseal Central Vault)!",
                    _guardians_slain);
                if (_guardians_slain >= 2)
                    _sprint_unseal_vault("2 Wing Guardians slain");
                break;
            }
        }
    }

    /* 3. Wave Modes (draft, ziggurat) */
    if (d->mode == SPRINT_MODE_WAVES && !_draft_pending)
    {
        if (_count_hostiles() == 0)
        {
            if (!_sprint_won && d->win_type == SPRINT_WIN_CLEAR_WAVES && _cur_wave >= d->win_target)
            {
                _sprint_trigger_victory();
                return;
            }
            if (d->draft_mode)
            {
                int depth = (_cur_wave >= 1 && _cur_wave <= d->num_waves)
                    ? d->waves[_cur_wave - 1].depth : d->base_depth;
                _spawn_draft_pedestals(depth);
            }
            else
            {
                hp_player(MAX(20, p_ptr->mhp / 3));
                p_ptr->csp = MIN(p_ptr->msp, p_ptr->csp + p_ptr->msp / 3);
                p_ptr->redraw |= PR_MANA;
                _cur_wave++;
                _spawn_wave(_cur_wave);
            }
        }
    }

    /* 4. Multi-Stage Modes (predator, dojo) */
    if (d->mode == SPRINT_MODE_STAGES && !_stage_cleared)
    {
        if (_count_hostiles() == 0)
        {
            _stage_cleared = TRUE;
            if (!_sprint_won && d->win_type == SPRINT_WIN_CLEAR_STAGES && _cur_stage >= d->win_target)
            {
                _sprint_trigger_victory();
                return;
            }
            if (d->mutagen_shrine)
                _run_mutagen_shrine();
            /* Place unlocked downstairs '>' nearby so player advances when ready */
            {
                int y = py, x = px;
                if (!have_flag(f_info[cave[py][px].feat].flags, FF_MORE))
                {
                    if (_find_spawn_tile(1, &y, &x))
                    {
                        cave_set_feat(y, x, feat_down_stair);
                        lite_spot(y, x);
                    }
                    else
                    {
                        cave_set_feat(py, px, feat_down_stair);
                        lite_spot(py, px);
                    }
                }
                cmsg_format(TERM_L_GREEN, "Stage %d cleared! Descend '>' to advance to Stage %d.",
                    _cur_stage, _cur_stage + 1);
            }
        }
    }
}

void sprint_on_pickup(object_type *o_ptr)
{
    const sprint_def_t *d = sprint_current();
    int i;
    if (!d || !o_ptr) return;

    if (o_ptr->marked & OM_SPRINT_DRAFT)
    {
        o_ptr->marked &= ~OM_SPRINT_DRAFT;
        _draft_pending = FALSE;

        /* Dissolve the other 2 unchosen draft pedestals on the floor */
        for (i = o_max - 1; i >= 1; i--)
        {
            object_type *q = &o_list[i];
            if (!q->k_idx) continue;
            if (q->marked & OM_SPRINT_DRAFT)
                delete_object_idx(i);
        }

        cmsg_print(TERM_L_BLUE, "Choice locked in! The remaining draft pedestals dissolve.");
        sdl2_audio_play(SFX_ARTIFACT);
        hp_player(MAX(25, p_ptr->mhp / 3));
        p_ptr->csp = MIN(p_ptr->msp, p_ptr->csp + p_ptr->msp / 3);
        p_ptr->redraw |= PR_MANA;

        _cur_wave++;
        _spawn_wave(_cur_wave);
    }
}

static void _check_draft_obj_cb(obj_ptr o_ptr)
{
    if (o_ptr && (o_ptr->marked & OM_SPRINT_DRAFT))
        sprint_on_pickup(o_ptr);
}

void sprint_on_turn(void)
{
    const sprint_def_t *d = sprint_current();
    int s;
    if (!d) return;

    if (_draft_pending)
    {
        pack_for_each(_check_draft_obj_cb);
        equip_for_each(_check_draft_obj_cb);
        quiver_for_each(_check_draft_obj_cb);
    }

    /* Four Vaults: unseal Central Vault if player completes ANY M4 Artifact Set */
    if (d->vault_seal && !_vault_unsealed)
    {
        for (s = 0; s < CRAWLBAND_SET_COUNT; s++)
        {
            const crawlband_set_info_t *info = crawlband_set_info(s);
            if (info && crawlband_set_count_worn(s) >= info->num_pieces)
            {
                _sprint_unseal_vault(format("%s completed", info->name));
                break;
            }
        }
    }
}

bool sprint_handle_downstairs(void)
{
    const sprint_def_t *d = sprint_current();
    if (!d) return FALSE;

    if (d->mode == SPRINT_MODE_STAGES)
    {
        if (!_stage_cleared && _count_hostiles() > 0)
        {
            msg_print("Clear all enemies in this chamber before descending!");
            return TRUE;
        }
        if (_cur_stage < d->num_stages)
        {
            _cur_stage++;
            dun_level = d->stages[_cur_stage - 1].depth;
            base_level = dun_level;
            p_ptr->leaving = TRUE;
            return TRUE;
        }
        return TRUE;
    }

    if (d->mode == SPRINT_MODE_TOWER)
    {
        if (dun_level == 0)
            _cur_floor = 1;
        else if (_cur_floor < d->num_floors)
            _cur_floor++;
        else
        {
            msg_print("You have reached the bottom of Pocket Band!");
            return TRUE;
        }
        dungeon_type = DUNGEON_ANGBAND;
        dun_level = d->floors[_cur_floor - 1].depth;
        base_level = dun_level;
        p_ptr->leaving = TRUE;
        return TRUE;
    }

    return FALSE;
}

bool sprint_handle_upstairs(void)
{
    const sprint_def_t *d = sprint_current();
    if (!d) return FALSE;

    if (d->mode == SPRINT_MODE_TOWER)
    {
        if (dun_level == 0) return FALSE;
        if (_cur_floor <= 1)
        {
            _cur_floor = 0;
            dun_level = 0;
            base_level = 0;
            p_ptr->town_num = TOWN_OUTPOST;
            p_ptr->leaving = TRUE;
            return TRUE;
        }
        _cur_floor--;
        dun_level = d->floors[_cur_floor - 1].depth;
        base_level = dun_level;
        p_ptr->leaving = TRUE;
        return TRUE;
    }

    if (!d->allow_recall)
    {
        msg_print("There is no retreat in this Sprint!");
        return TRUE;
    }
    return FALSE;
}

bool sprint_birth_ui(void)
{
    int i, sel = 0;
    doc_ptr doc;

    sprint_init();
    if (_sprint_count <= 0)
    {
        msg_print("No Sprint definitions found in lib/edit/sprints/index.txt.");
        return FALSE;
    }

    if (_active_idx >= 0 && _active_idx < _sprint_count)
        sel = _active_idx;

    screen_save();
    for (;;)
    {
        int ch;
        doc = doc_alloc(80);
        doc_insert(doc, "<color:B>================ CrawlBand Sprints & Micro-Games (15-30 min) ================</color>\n");
        doc_insert(doc, "Choose a self-contained Sprint or Micro-Game (uses its own separate save slot):\n\n");

        for (i = 0; i < _sprint_count; i++)
        {
            const sprint_def_t *d = &_sprints[i];
            char col = (i == sel) ? 'y' : 'w';
            char badge_col = streq(d->category, "Sprint") ? 'G' : 'v';
            doc_printf(doc, "  <color:%c>%c) %-22s</color> <color:%c>[%-10s]</color> <color:U>%-10s</color> <color:W>%s</color>\n",
                col, 'a' + i, d->name, badge_col, d->category, d->duration, d->difficulty);
        }

        if (sel >= 0 && sel < _sprint_count)
        {
            const sprint_def_t *d = &_sprints[sel];
            doc_insert(doc, "\n<color:B>-----------------------------------------------------------------------------</color>\n");
            doc_printf(doc, "<color:y>%s</color> -- %s\n", d->name, d->tagline);
            if (d->desc[0])
                doc_printf(doc, "<indent>%s</indent>\n", d->desc);
            doc_printf(doc, "<color:G>Rules:</color> %d.%dx XP | %d.%dx Gold | Start Lv %d%s%s%s\n",
                d->xp_mult / 100, (d->xp_mult % 100) / 10,
                d->gold_mult / 100, (d->gold_mult % 100) / 10,
                d->start_level,
                (d->race_filter == SPRINT_RACE_MONSTER_ONLY) ? " | Monster Races Only" : "",
                d->draft_mode ? " | Pick-1-of-3 Draft" : "",
                d->allow_endless ? " | Endless Option" : "");
        }

        doc_insert(doc, "\n<color:W>[a-h] Select   [Up/Down] Preview   [Enter] Play Sprint   [ESC] Back</color>\n");
        Term_clear();
        doc_sync_term(doc, doc_range_all(doc), doc_pos_create(0, 0));
        doc_free(doc);

        ch = inkey_special(FALSE);
        if (ch == ESCAPE)
        {
            screen_load();
            return FALSE;
        }
        else if (ch == '\r' || ch == '\n')
        {
            screen_load();
            return sprint_select(_sprints[sel].slug);
        }
        else if (ch == SKEY_UP || ch == '8' || ch == 'k')
        {
            sel = (sel + _sprint_count - 1) % _sprint_count;
        }
        else if (ch == SKEY_DOWN || ch == '2' || ch == 'j')
        {
            sel = (sel + 1) % _sprint_count;
        }
        else if (ch >= 'a' && ch < 'a' + _sprint_count)
        {
            sel = ch - 'a';
            screen_load();
            return sprint_select(_sprints[sel].slug);
        }
    }
}

void sprint_save(savefile_ptr file)
{
    const sprint_def_t *d = sprint_current();
    savefile_write_cptr(file, d ? d->slug : "");
    savefile_write_s16b(file, (s16b)_cur_wave);
    savefile_write_s16b(file, (s16b)_cur_stage);
    savefile_write_s16b(file, (s16b)_cur_floor);
    savefile_write_s16b(file, (s16b)_guardians_slain);
    savefile_write_byte(file, (byte)(_vault_unsealed ? 1 : 0));
    savefile_write_byte(file, (byte)(_sprint_won ? 1 : 0));
    savefile_write_byte(file, (byte)(_sprint_endless ? 1 : 0));
    savefile_write_byte(file, (byte)(_draft_pending ? 1 : 0));
    savefile_write_byte(file, (byte)(_stage_cleared ? 1 : 0));
    savefile_write_u32b(file, _win_turn);
    savefile_write_u32b(file, _stage_items_granted_mask);
}

void sprint_load(savefile_ptr file)
{
    char slug[SPRINT_SLUG_LEN];
    sprint_clear();

    if (savefile_is_older_than(file, 7, 3, 0, 5))
        return;

    savefile_read_cptr(file, slug, sizeof(slug));
    if (slug[0])
        sprint_select(slug);

    _cur_wave = savefile_read_s16b(file);
    _cur_stage = savefile_read_s16b(file);
    _cur_floor = savefile_read_s16b(file);
    _guardians_slain = savefile_read_s16b(file);
    _vault_unsealed = (savefile_read_byte(file) != 0);
    _sprint_won = (savefile_read_byte(file) != 0);
    _sprint_endless = (savefile_read_byte(file) != 0);
    _draft_pending = (savefile_read_byte(file) != 0);
    _stage_cleared = (savefile_read_byte(file) != 0);
    _win_turn = savefile_read_u32b(file);
    _stage_items_granted_mask = savefile_read_u32b(file);
}

void sprint_dump_summary(doc_ptr doc)
{
    const sprint_def_t *d = sprint_current();
    if (!d || !doc) return;

    doc_printf(doc, " Sprint Mode : <color:y>%s</color> (<color:B>%s</color>)\n", d->name, d->category);
    if (d->mode == SPRINT_MODE_WAVES)
        doc_printf(doc, " Progress    : Wave %d/%d%s\n", _cur_wave, d->win_target, _sprint_endless ? " (Endless)" : "");
    else if (d->mode == SPRINT_MODE_STAGES)
        doc_printf(doc, " Progress    : Stage %d/%d\n", _cur_stage, d->win_target);
    else if (d->mode == SPRINT_MODE_TOWER)
        doc_printf(doc, " Progress    : Floor %d/%d (DL %d)\n", _cur_floor, d->num_floors, dun_level);

    if (_sprint_won)
        doc_printf(doc, " Status      : <color:G>VICTORIOUS in %d turns!</color>\n", (int)_win_turn);
    else
        doc_printf(doc, " Status      : In Progress (Turn %d)\n", (int)game_turn);
}
