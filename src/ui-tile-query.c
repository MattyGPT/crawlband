/* File: ui-tile-query.c */

/*
 * CrawlBand M3: Read-Only 5-Layer Map Query Bridge & Hover Inspection
 *
 * Copyright (c) 2026 CrawlBand contributors.
 *
 * This file may be redistributed under the terms of the GNU General Public
 * License, version 2 or (at your option) any later version.
 */

#include "angband.h"
#include "equip.h"
#include "crawlband_ux.h"
#include "ui-tile-query.h"


static bool ui_cell_darkened(const cave_type *c_ptr)
{
    if ((c_ptr->info & (CAVE_VIEW | CAVE_LITE | CAVE_MNLT | CAVE_MNDK)) == (CAVE_VIEW | CAVE_MNDK))
        return TRUE;
    return FALSE;
}

static bool ui_cell_is_known(const cave_type *c_ptr, const feature_type *f_ptr)
{
    if (!have_flag(f_ptr->flags, FF_REMEMBER))
    {
        if (!p_ptr->blind &&
            ((c_ptr->info & (CAVE_MARK | CAVE_LITE | CAVE_MNLT)) ||
             ((c_ptr->info & CAVE_VIEW) &&
              (((c_ptr->info & (CAVE_GLOW | CAVE_MNDK)) == CAVE_GLOW) || p_ptr->see_nocto))))
        {
            if (ui_cell_darkened(c_ptr))
                return FALSE;
            return TRUE;
        }
        return FALSE;
    }

    if (c_ptr->info & CAVE_MARK)
    {
        if (ui_cell_darkened(c_ptr) && !p_ptr->blind &&
            have_flag(f_ptr->flags, FF_LOS) && have_flag(f_ptr->flags, FF_PROJECT))
            return FALSE;
        return TRUE;
    }
    return FALSE;
}

static void ui_fill_player_paperdoll(tile_cell_t *out)
{
    int slot;
    int max_slot = equip_max();

    for (slot = 1; slot <= max_slot; slot++)
    {
        object_type *o_ptr = equip_obj(slot);
        int stype;

        if (!o_ptr) continue;
        stype = equip_slot_type(slot);

        switch (stype)
        {
        case EQUIP_SLOT_BODY_ARMOR:
            if (o_ptr->tval == TV_DRAG_ARMOR)
                out->pd_armor = PAPERDOLL_ARMOR_DRAGON;
            else if (o_ptr->tval == TV_HARD_ARMOR)
            {
                if (o_ptr->ac >= 20)
                    out->pd_armor = PAPERDOLL_ARMOR_PLATE;
                else
                    out->pd_armor = PAPERDOLL_ARMOR_CHAIN;
            }
            else if (o_ptr->tval == TV_SOFT_ARMOR)
            {
                if (o_ptr->sval == SV_ROBE)
                    out->pd_armor = PAPERDOLL_ARMOR_ROBE;
                else
                    out->pd_armor = PAPERDOLL_ARMOR_LEATHER;
            }
            break;

        case EQUIP_SLOT_CLOAK:
            if (o_ptr->tval == TV_CLOAK)
            {
                if (object_is_artifact(o_ptr) || object_is_ego(o_ptr) || o_ptr->sval >= 2)
                    out->pd_cloak = PAPERDOLL_CLOAK_MAGIC;
                else
                    out->pd_cloak = PAPERDOLL_CLOAK_BASIC;
            }
            break;

        case EQUIP_SLOT_HELMET:
            if (o_ptr->tval == TV_CROWN)
                out->pd_helm = PAPERDOLL_HELM_CROWN;
            else if (o_ptr->tval == TV_HELM)
            {
                if (o_ptr->ac >= 5)
                    out->pd_helm = PAPERDOLL_HELM_IRON;
                else
                    out->pd_helm = PAPERDOLL_HELM_CAP;
            }
            break;

        case EQUIP_SLOT_BOOTS:
            if (o_ptr->tval == TV_BOOTS)
                out->pd_boots = PAPERDOLL_BOOTS_BASIC;
            break;

        case EQUIP_SLOT_WEAPON_SHIELD:
        case EQUIP_SLOT_WEAPON:
            if (o_ptr->tval == TV_SHIELD)
            {
                if (out->pd_shield == PAPERDOLL_SHIELD_NONE)
                {
                    if (o_ptr->ac >= 10)
                        out->pd_shield = PAPERDOLL_SHIELD_TOWER;
                    else if (o_ptr->ac >= 5)
                        out->pd_shield = PAPERDOLL_SHIELD_KITE;
                    else
                        out->pd_shield = PAPERDOLL_SHIELD_BUCKLER;
                }
            }
            else if (out->pd_weapon == PAPERDOLL_WEAPON_NONE)
            {
                if (o_ptr->tval == TV_SWORD)
                    out->pd_weapon = PAPERDOLL_WEAPON_SWORD;
                else if (o_ptr->tval == TV_POLEARM)
                    out->pd_weapon = (o_ptr->sval <= 15) ? PAPERDOLL_WEAPON_POLEARM : PAPERDOLL_WEAPON_AXE;
                else if (o_ptr->tval == TV_HAFTED)
                {
                    if (o_ptr->sval == SV_WIZSTAFF || o_ptr->sval == SV_QUARTERSTAFF)
                        out->pd_weapon = PAPERDOLL_WEAPON_STAFF;
                    else
                        out->pd_weapon = PAPERDOLL_WEAPON_MACE;
                }
                else if (o_ptr->tval == TV_DIGGING)
                    out->pd_weapon = PAPERDOLL_WEAPON_AXE;
            }
            break;

        case EQUIP_SLOT_BOW:
            if (out->pd_weapon == PAPERDOLL_WEAPON_NONE && o_ptr->tval == TV_BOW)
                out->pd_weapon = PAPERDOLL_WEAPON_BOW;
            break;

        default:
            break;
        }
    }
}

static object_type *ui_top_floor_object(const cave_type *c_ptr, int *out_count)
{
    object_type *first = NULL;
    s16b this_o_idx;
    int count = 0;

    for (this_o_idx = c_ptr->o_idx; this_o_idx; this_o_idx = o_list[this_o_idx].next_o_idx)
    {
        object_type *o_ptr = &o_list[this_o_idx];
        if (!(o_ptr->marked & OM_FOUND)) continue;
        if (!first) first = o_ptr;
        count++;
    }

    if (out_count) *out_count = count;
    return first;
}

static void ui_sanitize_ascii(char *s)
{
    unsigned char *p = (unsigned char *)s;
    while (*p)
    {
        if (*p < 0x20 || *p >= 0x7F)
            *p = ' ';
        p++;
    }
}

static void ui_tooltip_add(hover_tooltip_t *out, byte color, cptr fmt, ...)
{
    va_list vp;
    char buf[HOVER_LINE_LEN];

    if (out->line_count >= HOVER_MAX_LINES) return;

    va_start(vp, fmt);
    vstrnfmt(buf, sizeof(buf), fmt, vp);
    va_end(vp);

    ui_sanitize_ascii(buf);
    my_strcpy(out->lines[out->line_count], buf, HOVER_LINE_LEN);
    out->colors[out->line_count] = color;
    out->line_count++;
}


bool map_viewport_active(void)
{
    if (!character_dungeon) return FALSE;
    if (character_icky != 0) return FALSE;
    if (!p_ptr) return FALSE;
    if (p_ptr->wild_mode) return FALSE;
    if (world_map_overview_active) return FALSE;
    if (cur_wid <= 0 || cur_hgt <= 0) return FALSE;
    if (!angband_term[0]) return FALSE;
    if (angband_term[0]->map_overlay) return FALSE;
    return TRUE;
}

rect_t ui_main_map_rect(void)
{
    int wid = angband_term[0] ? angband_term[0]->wid : 80;
    int hgt = angband_term[0] ? angband_term[0]->hgt : 24;
    return rect(0, 1, MAX(1, wid - 12 - 1), MAX(1, hgt - 1 - 1));
}

bool ui_tile_has_windup_danger(int cy, int cx)
{
    int i;

    if (!map_viewport_active()) return FALSE;
    if (!in_bounds2(cy, cx)) return FALSE;

    for (i = 1; i < m_max; i++)
    {
        monster_type *m_ptr = &m_list[i];
        int fx, fy, wx, wy;
        int dx, dy, minx, maxx, miny, maxy, adx, ady, cross;

        if (!m_ptr->r_idx) continue;
        if (!(m_ptr->mflag2 & MFLAG2_WINDUP)) continue;
        if (m_ptr->windup_timer == 0) continue;
        if (!m_ptr->ml) continue;

        fx = (int)m_ptr->fx;
        fy = (int)m_ptr->fy;
        wx = (int)m_ptr->windup_x;
        wy = (int)m_ptr->windup_y;

        if (cx == wx && cy == wy) return TRUE;
        if (cx == fx && cy == fy) continue;

        minx = (fx < wx) ? fx : wx;
        maxx = (fx > wx) ? fx : wx;
        miny = (fy < wy) ? fy : wy;
        maxy = (fy > wy) ? fy : wy;
        if (cx < minx || cx > maxx || cy < miny || cy > maxy) continue;

        dx = wx - fx;
        dy = wy - fy;
        adx = (dx < 0) ? -dx : dx;
        ady = (dy < 0) ? -dy : dy;
        cross = (cx - fx) * dy - (cy - fy) * dx;
        if (cross < 0) cross = -cross;

        if (cross * 2 <= MAX(adx, ady))
            return TRUE;
    }

    return FALSE;
}

static bool ui_neighbor_is_wall(int cy, int cx)
{
    cave_type *nc_ptr;
    feature_type *nf_ptr;
    s16b nfeat;

    if (!in_bounds2(cy, cx)) return FALSE;
    nc_ptr = &cave[cy][cx];
    nfeat = get_feat_mimic(nc_ptr);
    if (nfeat < 0 || nfeat >= max_f_idx) return FALSE;
    nf_ptr = &f_info[nfeat];
    if (!ui_cell_is_known(nc_ptr, nf_ptr)) return FALSE;
    return have_flag(nf_ptr->flags, FF_WALL) ? TRUE : FALSE;
}

static bool ui_neighbor_is_known_floor(int cy, int cx)
{
    cave_type *nc_ptr;
    feature_type *nf_ptr;
    s16b nfeat;

    if (!in_bounds2(cy, cx)) return FALSE;
    nc_ptr = &cave[cy][cx];
    nfeat = get_feat_mimic(nc_ptr);
    if (nfeat < 0 || nfeat >= max_f_idx) return FALSE;
    nf_ptr = &f_info[nfeat];
    if (!ui_cell_is_known(nc_ptr, nf_ptr)) return FALSE;
    return !have_flag(nf_ptr->flags, FF_WALL) ? TRUE : FALSE;
}

bool map_tile_query_cave(int cy, int cx, tile_cell_t *out)
{
    cave_type *c_ptr;
    feature_type *f_ptr;
    object_type *top_obj;
    int item_ct = 0;
    s16b feat;

    if (!out) return FALSE;
    (void)WIPE(out, tile_cell_t);
    out->hp_pct = -1;

    if (!map_viewport_active()) return FALSE;
    if (!in_bounds2(cy, cx)) return FALSE;

    c_ptr = &cave[cy][cx];
    feat = get_feat_mimic(c_ptr);
    if (feat < 0 || feat >= max_f_idx) feat = feat_none;
    f_ptr = &f_info[feat];

    out->cave_y = (s16b)cy;
    out->cave_x = (s16b)cx;
    out->var_hash = ((u32b)cy * 2654435761u) ^ ((u32b)cx * 2246822519u);
    out->dun_type = (dun_level > 0) ? dungeon_type : 0;
    out->base_floor_feat = feat_floor;
    out->known = ui_cell_is_known(c_ptr, f_ptr);

    if (out->known)
    {
        bool lit_now;

        out->feat = feat;
        out->is_wall = have_flag(f_ptr->flags, FF_WALL) ? TRUE : FALSE;
        if (out->is_wall)
        {
            out->south_is_floor = ui_neighbor_is_known_floor(cy + 1, cx);
            out->east_is_floor  = ui_neighbor_is_known_floor(cy, cx + 1);
        }
        else
        {
            out->north_is_wall = ui_neighbor_is_wall(cy - 1, cx);
            out->west_is_wall  = ui_neighbor_is_wall(cy, cx - 1);
        }
        out->torch_lit = (!p_ptr->blind && (c_ptr->info & (CAVE_LITE | CAVE_MNLT))) ? TRUE : FALSE;
        lit_now = (!p_ptr->blind &&
            ((c_ptr->info & (CAVE_LITE | CAVE_MNLT)) ||
             ((c_ptr->info & CAVE_VIEW) &&
              (((c_ptr->info & (CAVE_GLOW | CAVE_MNDK)) == CAVE_GLOW) || p_ptr->see_nocto)))) ? TRUE : FALSE;
        out->in_los = (!p_ptr->blind && (c_ptr->info & CAVE_VIEW)) ? TRUE : FALSE;
        out->dim_fog = (!out->in_los || !lit_now || p_ptr->blind) ? TRUE : FALSE;

        /* Eligible for dungeon branch atmosphere override */
        if (dun_level > 0 && dungeon_type > 0)
        {
            if (feat == feat_floor)
                out->use_branch_floor = TRUE;
            else if (feat == feat_granite || feat == feat_wall_outer ||
                     feat == feat_wall_inner || feat == feat_wall_solid)
                out->use_branch_wall = TRUE;
        }

        out->translucent_water = have_flag(f_ptr->flags, FF_WATER) ? TRUE : FALSE;
        out->translucent_lava = have_flag(f_ptr->flags, FF_LAVA) ? TRUE : FALSE;
        out->has_trap = have_flag(f_ptr->flags, FF_TRAP) ? TRUE : FALSE;
        out->needs_floor_underlay = (
            have_flag(f_ptr->flags, FF_TRAP) ||
            have_flag(f_ptr->flags, FF_DOOR) ||
            have_flag(f_ptr->flags, FF_STAIRS) ||
            have_flag(f_ptr->flags, FF_SHAFT) ||
            have_flag(f_ptr->flags, FF_TREE) ||
            have_flag(f_ptr->flags, FF_PLANT) ||
            have_flag(f_ptr->flags, FF_STORE) ||
            have_flag(f_ptr->flags, FF_BLDG) ||
            have_flag(f_ptr->flags, FF_MIRROR) ||
            have_flag(f_ptr->flags, FF_GLYPH) ||
            have_flag(f_ptr->flags, FF_MON_TRAP) ||
            have_flag(f_ptr->flags, FF_WEB) ||
            have_flag(f_ptr->flags, FF_QUEST_ENTER) ||
            have_flag(f_ptr->flags, FF_ENTRANCE) ||
            have_flag(f_ptr->flags, FF_TOWN)
        ) ? TRUE : FALSE;
    }
    else
    {
        out->feat = feat_none;
        out->in_los = FALSE;
        out->dim_fog = TRUE;
    }

    /* Layer 2: Memorized / visible floor object */
    top_obj = ui_top_floor_object(c_ptr, &item_ct);
    if (top_obj)
    {
        out->has_item = TRUE;
        out->item_stack_plus = (item_ct >= 2) ? TRUE : FALSE;
        out->obj_k_idx = top_obj->k_idx;
        out->obj_name1 = top_obj->name1;
        out->obj_tval = top_obj->tval;
        out->obj_sval = top_obj->sval;
        out->obj_tier_attr = crawlband_obj_tier_attr(top_obj);
        if (!out->known)
        {
            out->known = TRUE;
            out->feat = feat_floor;
        }
    }

    /* Layer 3 & 4: Player or Monster or Known Invisible Ghost */
    if (cy == py && cx == px)
    {
        out->known = TRUE;
        out->in_los = TRUE;
        out->dim_fog = FALSE;
        out->actor_kind = TILE_ACTOR_PLAYER;
        out->mon_can_fly = p_ptr->levitation ? TRUE : FALSE;
        if (p_ptr->mimic_form != MIMIC_NONE && p_ptr->mimic_form >= 0 && p_ptr->mimic_form < MAX_RACES)
            out->player_race = p_ptr->mimic_form;
        else if (p_ptr->prace < MAX_RACES)
            out->player_race = p_ptr->prace;
        else
            out->player_race = 0;

        if (!out->mon_can_fly &&
            (out->player_race == RACE_MON_BEHOLDER ||
             out->player_race == RACE_MON_RING ||
             out->player_race == RACE_MON_VORTEX ||
             out->player_race == RACE_MON_SWORD ||
             out->player_race == RACE_MON_ANGEL ||
             out->player_race == RACE_SPECTRE ||
             out->player_race == RACE_SPRITE ||
             out->player_race == RACE_SHADOW_FAIRY ||
             out->player_race == RACE_ARCHON))
        {
            out->mon_can_fly = TRUE;
        }

        ui_fill_player_paperdoll(out);

        if (p_ptr->fast)     out->status_mask |= TILE_STAT_HASTED;
        if (p_ptr->slow)     out->status_mask |= TILE_STAT_SLOWED;
        if (p_ptr->confused) out->status_mask |= TILE_STAT_CONFUSED;
        if (p_ptr->blind)    out->status_mask |= TILE_STAT_BLIND;
        if (p_ptr->afraid)   out->status_mask |= TILE_STAT_FLEEING;
        if (p_ptr->poisoned) out->status_mask |= TILE_STAT_POISONED;
        if (p_ptr->stun)     out->status_mask |= TILE_STAT_STUNNED;
    }
    else if (c_ptr->m_idx > 0 && c_ptr->m_idx < max_m_idx)
    {
        monster_type *m_ptr = &m_list[c_ptr->m_idx];

        if (m_ptr->r_idx > 0 && m_ptr->ml)
        {
            out->known = TRUE;
            out->actor_kind = TILE_ACTOR_MONSTER;
            out->mon_m_idx = c_ptr->m_idx;
            out->mon_id = c_ptr->m_idx;
            out->mon_r_idx = m_ptr->ap_r_idx;
            out->mon_fuzzy = (m_ptr->mflag2 & MFLAG2_FUZZY) ? TRUE : FALSE;
            out->mon_halluc = (p_ptr->image > 0) ? TRUE : FALSE;
            if (m_ptr->ap_r_idx > 0 && m_ptr->ap_r_idx < max_r_idx)
            {
                monster_race *ar_ptr = &r_info[m_ptr->ap_r_idx];
                if ((ar_ptr->flags7 & RF7_CAN_FLY) ||
                    ar_ptr->d_char == 'e' || ar_ptr->d_char == 'v' ||
                    ar_ptr->d_char == 'G' || ar_ptr->d_char == 'W')
                {
                    out->mon_can_fly = TRUE;
                }
            }

            if (MON_CSLEEP(m_ptr) > 0)
                out->status_mask |= TILE_STAT_SLEEPING;
            else if (!(m_ptr->mflag2 & MFLAG2_AWARE))
                out->status_mask |= TILE_STAT_UNAWARE;

            if (is_pet(m_ptr) || is_friendly(m_ptr))
                out->status_mask |= TILE_STAT_FRIENDLY;

            if (m_ptr->mflag2 & (MFLAG2_SUMMONED | MFLAG2_PLAYER_SUMMONED | MFLAG2_DIRECT_PY_SUMMON))
                out->status_mask |= TILE_STAT_SUMMONED;

            if (MON_FAST(m_ptr) > 0)     out->status_mask |= TILE_STAT_HASTED;
            if (MON_SLOW(m_ptr) > 0)     out->status_mask |= TILE_STAT_SLOWED;
            if (MON_CONFUSED(m_ptr) > 0) out->status_mask |= TILE_STAT_CONFUSED;
            if (MON_MONFEAR(m_ptr) > 0)  out->status_mask |= TILE_STAT_FLEEING;
            if (MON_STUNNED(m_ptr) > 0 || MON_PARALYZED(m_ptr) > 0)
                out->status_mask |= TILE_STAT_STUNNED;

            if (m_ptr->maxhp > 0)
            {
                int pct = (m_ptr->hp * 100) / m_ptr->maxhp;
                if (pct < 0) pct = 0;
                if (pct > 100) pct = 100;
                out->hp_pct = pct;
            }

            if (!is_pet(m_ptr) && !is_friendly(m_ptr) && !out->mon_fuzzy && !out->mon_halluc)
            {
                int burst = mon_max_burst_vs_player(m_ptr);
                if (burst > 0)
                {
                    if (burst >= p_ptr->chp)
                        out->threat_tier = 3;
                    else if (p_ptr->mhp > 0 && burst >= p_ptr->mhp / 2)
                        out->threat_tier = 2;
                    else if (p_ptr->mhp > 0 && burst >= p_ptr->mhp / 4)
                        out->threat_tier = 1;
                }
                if ((m_ptr->mflag2 & MFLAG2_WINDUP) && m_ptr->windup_timer > 0)
                    out->threat_tier = 3;
            }
        }
        else if (m_ptr->r_idx > 0 && (m_ptr->mflag2 & MFLAG2_KNOWN_INVIS))
        {
            out->known = TRUE;
            out->actor_kind = TILE_ACTOR_INVIS_GHOST;
            out->mon_m_idx = c_ptr->m_idx;
        }
    }

    /* Targeting & travel destination markers */
    if ((target_who > 0 && target_who == c_ptr->m_idx) ||
        (target_who < 0 && target_row == cy && target_col == cx))
    {
        out->is_target = TRUE;
    }

    if (travel.run > 0 && travel.y == cy && travel.x == cx)
        out->is_travel_dest = TRUE;

    out->windup_danger = ui_tile_has_windup_danger(cy, cx);

    return TRUE;
}

bool map_tile_query(int screen_col, int screen_row, tile_cell_t *out)
{
    rect_t mr;
    int cx, cy;

    if (!map_viewport_active()) return FALSE;
    mr = ui_main_map_rect();
    if (screen_col < mr.x || screen_col >= mr.x + mr.cx) return FALSE;
    if (screen_row < mr.y || screen_row >= mr.y + mr.cy) return FALSE;

    cx = viewport_origin.x + (screen_col - mr.x);
    cy = viewport_origin.y + (screen_row - mr.y);
    return map_tile_query_cave(cy, cx, out);
}

bool ui_hover_inspect_cave(int cy, int cx, hover_tooltip_t *out)
{
    tile_cell_t cell;
    cave_type *c_ptr;
    feature_type *f_ptr;
    cptr feat_name;

    if (!out) return FALSE;
    (void)WIPE(out, hover_tooltip_t);
    out->cave_y = cy;
    out->cave_x = cx;

    if (!map_tile_query_cave(cy, cx, &cell)) return FALSE;
    if (!cell.known && cell.actor_kind == TILE_ACTOR_NONE && !cell.has_item)
        return FALSE;

    c_ptr = &cave[cy][cx];
    f_ptr = &f_info[cell.feat];
    feat_name = (f_name && f_ptr->name) ? (f_name + f_ptr->name) : "Unknown";

    /* 1. Visible Monster */
    if (cell.actor_kind == TILE_ACTOR_MONSTER && c_ptr->m_idx > 0 && c_ptr->m_idx < max_m_idx)
    {
        monster_type *m_ptr = &m_list[c_ptr->m_idx];
        monster_race *r_ptr = &r_info[m_ptr->ap_r_idx];
        char m_name[80];
        char tags[96];
        int m_spd, p_spd;
        cptr spd_rel;
        byte title_col = TERM_WHITE;

        if (cell.mon_halluc)
        {
            ui_tooltip_add(out, TERM_VIOLET, "Hallucinatory creature");
            ui_tooltip_add(out, TERM_L_DARK, "Your vision is unreliable while hallucinating.");
            return TRUE;
        }
        if (cell.mon_fuzzy)
        {
            ui_tooltip_add(out, TERM_WHITE, "Unidentified creature (telepathy)");
            ui_tooltip_add(out, TERM_SLATE, "Move closer or illuminate to identify.");
            return TRUE;
        }

        monster_desc(m_name, m_ptr, MD_IGNORE_HALLU | MD_ASSUME_VISIBLE | MD_INDEF_HIDDEN);
        if (m_name[0] >= 'a' && m_name[0] <= 'z')
            m_name[0] = (char)(m_name[0] - 'a' + 'A');

        if (is_pet(m_ptr)) title_col = TERM_L_GREEN;
        else if (is_friendly(m_ptr)) title_col = TERM_L_BLUE;
        else if (r_ptr->flags1 & RF1_UNIQUE) title_col = TERM_YELLOW;
        else if (cell.threat_tier >= 3) title_col = TERM_L_RED;

        if (r_ptr->flags1 & RF1_UNIQUE)
            ui_tooltip_add(out, title_col, "%s [Unique]", m_name);
        else if (is_pet(m_ptr))
            ui_tooltip_add(out, title_col, "%s [Pet]", m_name);
        else if (is_friendly(m_ptr))
            ui_tooltip_add(out, title_col, "%s [Friendly]", m_name);
        else
            ui_tooltip_add(out, title_col, "%s", m_name);

        m_spd = (int)m_ptr->mspeed - 110;
        p_spd = (int)p_ptr->pspeed - 110;
        if (m_spd > p_spd) spd_rel = "faster";
        else if (m_spd < p_spd) spd_rel = "slower";
        else spd_rel = "same";

        ui_tooltip_add(out, TERM_L_WHITE, "HP: %d/%d (%d%%)   Speed: %+d (%s)",
            (int)m_ptr->hp, (int)m_ptr->maxhp,
            (cell.hp_pct >= 0) ? cell.hp_pct : 100, m_spd, spd_rel);

        tags[0] = '\0';
        if (cell.status_mask & TILE_STAT_SLEEPING)  my_strcat(tags, "Asleep ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_UNAWARE)   my_strcat(tags, "Unaware ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_FLEEING)   my_strcat(tags, "Fleeing ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_CONFUSED)  my_strcat(tags, "Confused ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_STUNNED)   my_strcat(tags, "Stunned ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_HASTED)    my_strcat(tags, "Hasted ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_SLOWED)    my_strcat(tags, "Slowed ", sizeof(tags));
        if (MON_INVULNER(m_ptr) > 0)                my_strcat(tags, "Invuln ", sizeof(tags));
        if (cell.status_mask & TILE_STAT_SUMMONED)  my_strcat(tags, "Summoned ", sizeof(tags));
        if (m_ptr->venom_shred > 0)
        {
            char vbuf[24];
            strnfmt(vbuf, sizeof(vbuf), "VenomShred:%d ", (int)m_ptr->venom_shred);
            my_strcat(tags, vbuf, sizeof(tags));
        }
        if (tags[0])
            ui_tooltip_add(out, TERM_L_UMBER, "Status: %s", tags);

        if ((m_ptr->mflag2 & MFLAG2_WINDUP) && m_ptr->windup_timer > 0)
            ui_tooltip_add(out, TERM_L_RED, "CHARGING WIND-UP BEAM! Sidestep line to dodge!");

        if (!is_pet(m_ptr) && !is_friendly(m_ptr))
        {
            int burst = mon_max_burst_vs_player(m_ptr);
            if (burst > 0)
            {
                cptr tier_str = "Low";
                byte tier_col = TERM_L_GREEN;
                if (cell.threat_tier >= 3) { tier_str = "LETHAL"; tier_col = TERM_L_RED; }
                else if (cell.threat_tier == 2) { tier_str = "DANGER"; tier_col = TERM_ORANGE; }
                else if (cell.threat_tier == 1) { tier_str = "Caution"; tier_col = TERM_YELLOW; }
                ui_tooltip_add(out, tier_col, "Max burst vs resists: %d dmg (%s)", burst, tier_str);
            }
        }

        if (cell.has_item)
        {
            int ict = 0;
            object_type *o_ptr = ui_top_floor_object(c_ptr, &ict);
            if (o_ptr)
            {
                char o_name[80];
                object_desc(o_name, o_ptr, OD_NAME_ONLY);
                if (ict > 1)
                    ui_tooltip_add(out, TERM_SLATE, "Floor: %s (+%d more)", o_name, ict - 1);
                else
                    ui_tooltip_add(out, TERM_SLATE, "Floor: %s", o_name);
            }
        }

        ui_tooltip_add(out, TERM_L_DARK, "Right-click: Monster recall");
        return TRUE;
    }

    /* 2. Known Invisible Ghost */
    if (cell.actor_kind == TILE_ACTOR_INVIS_GHOST)
    {
        ui_tooltip_add(out, TERM_VIOLET, "Unseen invisible creature (?)");
        ui_tooltip_add(out, TERM_SLATE, "Detected here recently without See Invisible.");
        ui_tooltip_add(out, TERM_L_DARK, "Terrain: %s", feat_name);
        return TRUE;
    }

    /* 3. Player */
    if (cell.actor_kind == TILE_ACTOR_PLAYER)
    {
        race_t *r_ptr = get_race();
        class_t *cl_ptr = get_class();
        int ict = 0;
        object_type *o_ptr = ui_top_floor_object(c_ptr, &ict);

        ui_tooltip_add(out, TERM_L_WHITE, "%s (%s %s)",
            player_name[0] ? player_name : "Adventurer",
            r_ptr ? r_ptr->name : "Unknown",
            cl_ptr ? cl_ptr->name : "Unknown");
        ui_tooltip_add(out, TERM_L_GREEN, "HP: %d/%d   SP: %d/%d   AC: %d   Speed: %+d",
            (int)p_ptr->chp, (int)p_ptr->mhp,
            (int)p_ptr->csp, (int)p_ptr->msp,
            (int)(p_ptr->ac + p_ptr->to_a),
            (int)p_ptr->pspeed - 110);
        if (cell.windup_danger)
            ui_tooltip_add(out, TERM_L_RED, "DANGER: Targeted by wind-up beam! Sidestep!");
        if (o_ptr)
        {
            char o_name[80];
            object_desc(o_name, o_ptr, 0);
            if (ict > 1)
                ui_tooltip_add(out, TERM_YELLOW, "Underfoot: %s (+%d more)", o_name, ict - 1);
            else
                ui_tooltip_add(out, TERM_YELLOW, "Underfoot: %s", o_name);
        }
        ui_tooltip_add(out, TERM_SLATE, "Standing on: %s", feat_name);
        return TRUE;
    }

    /* 4. Floor Item(s) */
    if (cell.has_item)
    {
        int ict = 0;
        object_type *o_ptr = ui_top_floor_object(c_ptr, &ict);
        if (o_ptr)
        {
            char o_name[80];
            byte tier_col = crawlband_obj_tier_attr(o_ptr);
            cptr tier_lbl = crawlband_obj_tier_label(o_ptr);

            object_desc(o_name, o_ptr, 0);
            ui_tooltip_add(out, tier_col ? tier_col : object_attr(o_ptr), "%s", o_name);

            if (tier_lbl && tier_lbl[0])
                ui_tooltip_add(out, tier_col ? tier_col : TERM_L_BLUE, "Tier: %s", tier_lbl);

            if (ict > 1)
                ui_tooltip_add(out, TERM_YELLOW, "Stack: %d items on this tile", ict);

            ui_tooltip_add(out, TERM_SLATE, "Terrain: %s", feat_name);
            ui_tooltip_add(out, TERM_L_DARK, "Left-click: Travel   Right-click: Inspect");
            return TRUE;
        }
    }

    /* 5. Known Terrain */
    if (cell.known)
    {
        byte col = TERM_L_WHITE;
        cptr hint = "Left-click: Travel here";

        if (have_flag(f_ptr->flags, FF_LAVA))
        {
            col = TERM_L_RED;
            hint = "Hazard: Molten lava (fire damage)";
        }
        else if (have_flag(f_ptr->flags, FF_WATER))
        {
            col = TERM_L_BLUE;
            hint = "Water terrain (may slow or impede non-swimmers)";
        }
        else if (have_flag(f_ptr->flags, FF_TRAP))
        {
            col = TERM_ORANGE;
            hint = "Hazard: Detected trap (disarm with 'D')";
        }
        else if (have_flag(f_ptr->flags, FF_STAIRS))
        {
            col = TERM_YELLOW;
            hint = "Stairway (use '<' or '>' when standing on it)";
        }
        else if (have_flag(f_ptr->flags, FF_STORE) || have_flag(f_ptr->flags, FF_BLDG))
        {
            col = TERM_L_UMBER;
            hint = "Entrance (walk onto tile to enter)";
        }
        else if (have_flag(f_ptr->flags, FF_DOOR))
        {
            col = TERM_UMBER;
            hint = "Doorway (walk into to open, 'c' to close)";
        }
        else if (have_flag(f_ptr->flags, FF_WALL))
        {
            col = TERM_SLATE;
            hint = "Solid wall (impassable)";
        }

        ui_tooltip_add(out, col, "%s", feat_name);
        if (cell.windup_danger)
            ui_tooltip_add(out, TERM_L_RED, "DANGER: Wind-up beam line! Sidestep to dodge!");
        if (cell.dim_fog)
            ui_tooltip_add(out, TERM_L_DARK, "Out of sight (remembered)");
        ui_tooltip_add(out, TERM_SLATE, "%s", hint);
        return TRUE;
    }

    return FALSE;
}

bool ui_hover_inspect(int screen_col, int screen_row, hover_tooltip_t *out)
{
    rect_t mr;
    int cx, cy;

    if (!map_viewport_active()) return FALSE;
    mr = ui_main_map_rect();
    if (screen_col < mr.x || screen_col >= mr.x + mr.cx) return FALSE;
    if (screen_row < mr.y || screen_row >= mr.y + mr.cy) return FALSE;

    cx = viewport_origin.x + (screen_col - mr.x);
    cy = viewport_origin.y + (screen_row - mr.y);
    return ui_hover_inspect_cave(cy, cx, out);
}

bool ui_inspect_cave_tile(int cy, int cx)
{
    cave_type *c_ptr;
    object_type *o_ptr;

    if (!map_viewport_active()) return FALSE;
    if (!in_bounds2(cy, cx)) return FALSE;

    c_ptr = &cave[cy][cx];

    /* Visible monster -> full monster recall */
    if (c_ptr->m_idx > 0 && c_ptr->m_idx < max_m_idx)
    {
        monster_type *m_ptr = &m_list[c_ptr->m_idx];
        if (m_ptr->r_idx > 0 && m_ptr->ml && !p_ptr->image && !(m_ptr->mflag2 & MFLAG2_FUZZY))
        {
            mon_display_instance(m_ptr);
            return TRUE;
        }
    }

    /* Known floor object -> full object inspect */
    o_ptr = ui_top_floor_object(c_ptr, NULL);
    if (o_ptr)
    {
        obj_display(o_ptr);
        return TRUE;
    }

    return FALSE;
}
