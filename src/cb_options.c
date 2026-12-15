/*
 * CrawlBand Options UX, Live Explainers, Scoring Badges, Birth Presets,
 * Unified 3-Mode Item Identification, Mouse Bridge & Auto-Persistence.
 */
#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#endif

#include "angband.h"
#include "cb_options.h"

/* =========================================================================
 * Mouse Event Ring Buffer (SDL2 & Web WASM)
 * ========================================================================= */

bool cb_options_ui_active = FALSE;

typedef struct {
    int  col;
    int  row;
    int  button;
    bool motion;
} cb_mouse_ev_t;

#define CB_MOUSE_Q_SIZE 16
static cb_mouse_ev_t _mouse_q[CB_MOUSE_Q_SIZE];
static int _mouse_head = 0;
static int _mouse_tail = 0;

void cb_options_push_mouse(int col, int row, int button, bool motion)
{
    int next = (_mouse_tail + 1) % CB_MOUSE_Q_SIZE;
    if (next == _mouse_head)
    {
        /* Drop oldest event if queue is full */
        _mouse_head = (_mouse_head + 1) % CB_MOUSE_Q_SIZE;
    }
    _mouse_q[_mouse_tail].col = col;
    _mouse_q[_mouse_tail].row = row;
    _mouse_q[_mouse_tail].button = button;
    _mouse_q[_mouse_tail].motion = motion;
    _mouse_tail = next;
}

bool cb_options_pop_mouse(int *col, int *row, int *button, bool *motion)
{
    if (_mouse_head == _mouse_tail) return FALSE;
    if (col)    *col    = _mouse_q[_mouse_head].col;
    if (row)    *row    = _mouse_q[_mouse_head].row;
    if (button) *button = _mouse_q[_mouse_head].button;
    if (motion) *motion = _mouse_q[_mouse_head].motion;
    _mouse_head = (_mouse_head + 1) % CB_MOUSE_Q_SIZE;
    return TRUE;
}

/* =========================================================================
 * Item Identification 3-Mode Abstraction
 * ========================================================================= */

int cb_get_id_mode(void)
{
    if (easy_id && auto_id_gear)  return CB_ID_STANDARD;
    if (easy_id && !auto_id_gear) return CB_ID_AUTO_ALL;
    if (!easy_id && !auto_id_gear) return CB_ID_CLASSIC;
    return CB_ID_GEAR_ONLY;
}

static void _sync_all_option_flags(void)
{
    int i;
    for (i = 0; option_info[i].o_desc; i++)
    {
        if (!option_info[i].o_var) continue;
        if (*option_info[i].o_var)
            option_flag[option_info[i].o_set] |= (1L << option_info[i].o_bit);
        else
            option_flag[option_info[i].o_set] &= ~(1L << option_info[i].o_bit);
    }
}

void cb_set_id_mode(int mode)
{
    switch (mode)
    {
    case CB_ID_AUTO_ALL:
        easy_id = TRUE;
        auto_id_gear = FALSE;
        break;
    case CB_ID_CLASSIC:
        easy_id = FALSE;
        auto_id_gear = FALSE;
        break;
    case CB_ID_STANDARD:
    default:
        easy_id = TRUE;
        auto_id_gear = TRUE;
        break;
    }
    _sync_all_option_flags();
}

void cb_cycle_id_mode(int delta)
{
    int cur = cb_get_id_mode();
    if (cur == CB_ID_GEAR_ONLY)
    {
        cb_set_id_mode(delta > 0 ? CB_ID_STANDARD : CB_ID_CLASSIC);
        return;
    }
    cur = (cur + (delta > 0 ? 1 : 2)) % 3;
    cb_set_id_mode(cur);
}

cptr cb_id_mode_label(void)
{
    switch (cb_get_id_mode())
    {
    case CB_ID_STANDARD:  return "Standard";
    case CB_ID_AUTO_ALL:  return "Auto-ID All";
    case CB_ID_CLASSIC:   return "Classic";
    default:              return "Gear Only";
    }
}

/* =========================================================================
 * Scoring & Mid-Game Editability Helpers (mirrors files.c:score_mult)
 * ========================================================================= */

int cb_birth_score_pct(void)
{
    int mult = 10000;

    if (p_ptr->noscore) return 0;
    if (p_ptr->personality == PERS_MUNCHKIN) return 0;

    if (!smart_learn) mult -= 1500;
    if (power_tele)   mult -= 500;
    if (!preserve_mode) mult += 500;
    if (smart_cheat)  mult += 500;
    if (ironman_shops) mult += 500;
    if (generate_empty == EMPTY_ALWAYS) mult += 500;
    if (no_artifacts) mult += 1500;
    if (no_egos)      mult += 1500;
    if (no_artifacts && no_egos) mult += 3000;
    if (ironman_downward && !coffee_break && !wacky_rooms)
    {
        mult += 2500;
        if (no_wilderness) mult += 2500;
    }
    if (coffee_break == SPEED_INSTA_COFFEE) mult += 1000;
    if (melee_challenge && p_ptr->pclass != CLASS_BERSERKER) mult += 500;
    if (no_melee_challenge && p_ptr->pclass != CLASS_SORCERER &&
        !prace_is_(RACE_MON_QUYLTHULG) && !prace_is_(RACE_MON_RING))
        mult += 500;
    if (thrall_mode) mult += (p_ptr->personality == PERS_SEXY) ? 3000 : 1000;

    if (mult < 100) mult = 100;
    return mult / 100;
}

void cb_format_run_scoring_banner(char *buf, size_t max, byte *attr)
{
    int pct = cb_birth_score_pct();
    int whole = pct / 100;
    int frac  = pct % 100;

    if (p_ptr->noscore)
    {
        strnfmt(buf, max, "UNSCORED (Cheat/Wizard)");
        if (attr) *attr = TERM_L_RED;
    }
    else if (p_ptr->personality == PERS_MUNCHKIN)
    {
        strnfmt(buf, max, "UNSCORED (Munchkin)");
        if (attr) *attr = TERM_L_RED;
    }
    else if (pct > 100)
    {
        strnfmt(buf, max, "CHALLENGE (%d.%02dx Scored)", whole, frac);
        if (attr) *attr = TERM_YELLOW;
    }
    else if (pct < 100)
    {
        strnfmt(buf, max, "MODIFIED (%d.%02dx Scored)", whole, frac);
        if (attr) *attr = TERM_ORANGE;
    }
    else
    {
        strnfmt(buf, max, "STANDARD (1.00x Scored)");
        if (attr) *attr = TERM_L_GREEN;
    }
}

bool cb_birth_option_midgame_safe(const bool *o_var)
{
    if (!o_var) return FALSE;
    return (o_var == &easy_damage ||
            o_var == &allow_spoilers ||
            o_var == &classic_hunger ||
            o_var == &classic_item_destruction ||
            o_var == &classic_sticky_curses ||
            o_var == &no_scrambling ||
            o_var == &no_chris ||
            o_var == &easy_thalos);
}

bool cb_option_is_editable(const option_type *opt)
{
    if (!opt || !opt->o_var) return FALSE;
    if (opt->o_page != OPT_PAGE_BIRTH) return TRUE;

    /* Wizard mode with debug opts can edit anything */
    if (p_ptr->wizard && allow_debug_opts) return TRUE;

    /* Mid-game: only safe non-worldgen / non-scoring toggles remain live */
    if (character_generated)
        return cb_birth_option_midgame_safe(opt->o_var);

    /* During character birth: Beginner Mode locks hardcore worldgen rules */
    if (game_mode == GAME_MODE_BEGINNER)
        return cb_birth_option_midgame_safe(opt->o_var);

    return TRUE;
}

void cb_option_score_badge(const option_type *opt, char *buf, size_t max, byte *attr)
{
    const bool *v;
    buf[0] = '\0';
    if (attr) *attr = TERM_SLATE;
    if (!opt || !opt->o_var) return;
    v = opt->o_var;

    if (v == &smart_learn)
    {
        strnfmt(buf, max, smart_learn ? "Scored" : "-15%% Score");
        if (attr) *attr = smart_learn ? TERM_SLATE : TERM_ORANGE;
    }
    else if (v == &power_tele)
    {
        strnfmt(buf, max, power_tele ? "-5%% Score" : "Scored");
        if (attr) *attr = power_tele ? TERM_ORANGE : TERM_SLATE;
    }
    else if (v == &smart_cheat)
    {
        strnfmt(buf, max, smart_cheat ? "+5%% Score" : "+5%% if ON");
        if (attr) *attr = smart_cheat ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &preserve_mode)
    {
        strnfmt(buf, max, preserve_mode ? "+5%% if OFF" : "+5%% Score");
        if (attr) *attr = preserve_mode ? TERM_SLATE : TERM_YELLOW;
    }
    else if (v == &ironman_shops)
    {
        strnfmt(buf, max, ironman_shops ? "+5%% Score" : "+5%% if ON");
        if (attr) *attr = ironman_shops ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &ironman_downward)
    {
        strnfmt(buf, max, ironman_downward ? (no_wilderness ? "+50%% Score" : "+25%% Score") : "+25%% if ON");
        if (attr) *attr = ironman_downward ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &ironman_empty_levels)
    {
        strnfmt(buf, max, (generate_empty == EMPTY_ALWAYS) ? "+5%% Score" : "+5%% Always");
        if (attr) *attr = (generate_empty == EMPTY_ALWAYS) ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &no_artifacts)
    {
        strnfmt(buf, max, no_artifacts ? (no_egos ? "+60%% Combo" : "+15%% Score") : "+15%% if ON");
        if (attr) *attr = no_artifacts ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &no_egos)
    {
        strnfmt(buf, max, no_egos ? (no_artifacts ? "+60%% Combo" : "+15%% Score") : "+15%% if ON");
        if (attr) *attr = no_egos ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &thrall_mode)
    {
        strnfmt(buf, max, thrall_mode ? "+10%% Score" : "+10%% if ON");
        if (attr) *attr = thrall_mode ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &melee_challenge || v == &no_melee_challenge)
    {
        bool on = *v;
        strnfmt(buf, max, on ? "+5%% Score" : "+5%% if ON");
        if (attr) *attr = on ? TERM_YELLOW : TERM_SLATE;
    }
    else if (v == &ironman_nightmare)
    {
        strnfmt(buf, max, ironman_nightmare ? "Extreme" : "Challenge");
        if (attr) *attr = ironman_nightmare ? TERM_L_RED : TERM_SLATE;
    }
    else if (v == &easy_id)
    {
        strnfmt(buf, max, "Scored");
        if (attr) *attr = TERM_L_GREEN;
    }
    else if (opt->o_page == OPT_PAGE_BIRTH)
    {
        if (cb_birth_option_midgame_safe(v))
        {
            strnfmt(buf, max, "Live QoL");
            if (attr) *attr = TERM_L_GREEN;
        }
        else if (!cb_option_is_editable(opt))
        {
            strnfmt(buf, max, "Locked");
            if (attr) *attr = TERM_L_DARK;
        }
        else
        {
            strnfmt(buf, max, "World");
            if (attr) *attr = TERM_SLATE;
        }
    }
}

/* =========================================================================
 * Birth Presets (Modern / Classic / Challenge / Relaxed)
 * ========================================================================= */

static void _reset_birth_defaults_internal(void)
{
    int i;
    for (i = 0; option_info[i].o_desc; i++)
    {
        if (option_info[i].o_page == OPT_PAGE_BIRTH && option_info[i].o_var)
            *option_info[i].o_var = option_info[i].o_norm;
    }
    if (game_mode != GAME_MODE_BEGINNER)
        coffee_break = 0;

    random_artifact_pct = 100;
    generate_empty = EMPTY_SOMETIMES;
    reduce_uniques_pct = 100;
    pantheon_count = PANTHEON_MAX - 1;
    game_pantheon = 0;
    small_level_type = 0;

    random_artifacts = FALSE;
    ironman_empty_levels = FALSE;
    reduce_uniques = FALSE;
    single_pantheon = FALSE;
    guaranteed_pantheon = FALSE;
    always_small_levels = FALSE;
}

cptr cb_preset_name(int preset_id)
{
    switch (preset_id)
    {
    case CB_PRESET_MODERN:    return "Modern";
    case CB_PRESET_CLASSIC:   return "Classic";
    case CB_PRESET_CHALLENGE: return "Challenge";
    case CB_PRESET_RELAXED:   return "Relaxed";
    default:                  return "Custom";
    }
}

void cb_apply_birth_preset(int preset_id)
{
    _reset_birth_defaults_internal();

    switch (preset_id)
    {
    case CB_PRESET_MODERN:
        /* CrawlBand defaults: Standard ID, Easy Lore, modern anti-tedium */
        cb_set_id_mode(CB_ID_STANDARD);
        break;

    case CB_PRESET_CLASSIC:
        /* Traditional Angband / FrogComposband purist ruleset */
        cb_set_id_mode(CB_ID_CLASSIC);
        easy_lore = FALSE;
        classic_hunger = TRUE;
        classic_item_destruction = TRUE;
        classic_sticky_curses = TRUE;
        no_selling = FALSE;
        break;

    case CB_PRESET_CHALLENGE:
        /* Scored Challenge (+15%): Smarter foes, no shops, no artifact preserve */
        cb_set_id_mode(CB_ID_STANDARD);
        smart_learn = TRUE;
        smart_cheat = TRUE;
        ironman_shops = TRUE;
        preserve_mode = FALSE;
        break;

    case CB_PRESET_RELAXED:
        /* Maximum comfort, neutral 1.00x score */
        cb_set_id_mode(CB_ID_AUTO_ALL);
        easy_lore = TRUE;
        easy_damage = TRUE;
        easy_thalos = TRUE;
        never_forget = TRUE;
        no_scrambling = TRUE;
        no_chris = TRUE;
        break;

    default:
        break;
    }
    _sync_all_option_flags();
}

int cb_detect_birth_preset(void)
{
    int idm = cb_get_id_mode();
    bool base_challenges_off = !smart_cheat && !ironman_shops && !ironman_downward &&
        !ironman_nightmare && !thrall_mode && !wacky_rooms && !melee_challenge &&
        !no_melee_challenge && !no_artifacts && !no_egos && !power_tele &&
        smart_learn && !no_wilderness;

    if (base_challenges_off && preserve_mode && no_selling &&
        idm == CB_ID_STANDARD && easy_lore && !easy_damage &&
        !classic_hunger && !classic_item_destruction && !classic_sticky_curses &&
        !never_forget && !no_scrambling && !no_chris)
        return CB_PRESET_MODERN;

    if (base_challenges_off && preserve_mode && !no_selling &&
        idm == CB_ID_CLASSIC && !easy_lore &&
        classic_hunger && classic_item_destruction && classic_sticky_curses)
        return CB_PRESET_CLASSIC;

    if (idm == CB_ID_STANDARD && smart_learn && smart_cheat && ironman_shops &&
        !preserve_mode && !ironman_downward && !thrall_mode && !no_artifacts && !no_egos)
        return CB_PRESET_CHALLENGE;

    if (base_challenges_off && preserve_mode &&
        idm == CB_ID_AUTO_ALL && easy_lore && easy_damage &&
        easy_thalos && never_forget && no_scrambling && no_chris)
        return CB_PRESET_RELAXED;

    return -1; /* Custom */
}

/* =========================================================================
 * Featured Tab Selection
 * ========================================================================= */

bool cb_option_is_featured(cptr o_text)
{
    static const char *featured[] = {
        "easy_id",
        "easy_lore",
        "easy_damage",
        "classic_hunger",
        "classic_item_destruction",
        "classic_sticky_curses",
        "classic_parody_content",
        "no_selling",
        "explore_auto_rest",
        "warn_lethal_monster",
        "pet_no_friendly_fire",
        "no_screen_flash",
        "center_player",
        "display_percentages",
        "rogue_like_commands",
        "autorun_max_steps",
        "always_small_levels",
        "single_pantheon",
        "show_item_markers",
        "monlist_range"
    };
    int i;
    if (!o_text) return FALSE;
    for (i = 0; i < (int)(sizeof(featured) / sizeof(featured[0])); i++)
    {
        if (streq(o_text, featured[i])) return TRUE;
    }
    return FALSE;
}

/* =========================================================================
 * Live Value-Aware Explainers
 * ========================================================================= */

typedef struct {
    cptr key;
    cptr text;
} cb_opt_desc_t;

static const cb_opt_desc_t _opt_descs[] = {
    /* Birth & World Rules */
    { "easy_lore",
      "Start with complete monster memory (attacks, resistances, spells). Makes town Research redundant while keeping Probe useful for individual pets." },
    { "easy_damage",
      "Fnord-mode: displays exact melee/spell damage numbers and upgrades percentage status bars with precise monster health and status readouts. Live QoL." },
    { "classic_hunger",
      "Restore the classic Angband food clock (hunger, fainting, starvation). OFF by default in CrawlBand so you can focus on tactics rather than rations." },
    { "classic_item_destruction",
      "Restore classic elemental attacks randomly burning, shattering, or melting potions, scrolls, staves and spellbooks in your backpack. OFF by default." },
    { "classic_parody_content",
      "Enable classic FrogComposband parody quests, humorous flavor text and pop-culture references across the world." },
    { "classic_sticky_curses",
      "Restore classic sticky light curses that prevent unequipping cursed gear until Remove Curse is cast. When OFF, only heavy/permanent curses lock slots." },
    { "allow_spoilers",
      "Allow viewing built-in spoiler tables in-game via Ctrl-Z. Live QoL toggle with no score impact." },
    { "power_tele",
      "Enhanced telepathy reveals exact monster races and colors instead of fuzzy symbols. Makes runs slightly easier (-5% Score)." },
    { "easy_thalos",
      "Inns offer safe teleportation to the island town of Thalos as soon as you visit any major town, avoiding deadly early overworld crossings." },
    { "never_forget",
      "Removes monster Amnesia attacks and makes the Labyrinth dungeon mappable like normal dungeons." },
    { "empty_lore",
      "Forget inherited item/ego lore when starting a new character from a dead savefile (no meta-progression)." },
    { "smart_learn",
      "Monsters observe your resistances during combat and switch to more effective spells. Turning this OFF applies a -15% Score penalty." },
    { "smart_cheat",
      "Monsters know all your resistances and weaknesses immediately without needing to test them first. Challenge bonus: +5% Score." },
    { "no_wilderness",
      "Removes the 7-town overworld and plays with a single town above Angband only. Combines with Ironman Downward for +50% total Score." },
    { "ironman_shops",
      "All town stores are permanently closed; survive solely on dungeon loot (your Home and town services still work). Challenge bonus: +5% Score." },
    { "ironman_downward",
      "Disables Recall and upward stairs -- every stair and level teleport takes you deeper! Huge challenge bonus: +25% Score (+50% with No Wilderness)." },
    { "ironman_nightmare",
      "Extreme challenge mode: monsters become dramatically faster and deadlier, with bizarre nightly events. Strictly for masochists!" },
    { "thrall_mode",
      "Start as an escaped slave on DL90 of R'lyeh with a few stolen survival tools. Survive and escape to the surface! Challenge bonus: +10% (+30% Sexy)." },
    { "wacky_rooms",
      "Turns nearly every room into a vault with wild out-of-depth monsters and loot. Purposely unbalanced fun for experienced players." },
    { "melee_challenge",
      "Hostile monsters can only be damaged by player melee attacks and auras (status effects still work). Challenge bonus: +5% Score." },
    { "no_melee_challenge",
      "Disables player melee attacks completely -- rely on spells, archery, devices or pets. Challenge bonus: +5% Score." },
    { "enable_virtues",
      "Enables the 8-virtue alignment system, which modifies spell fail rates, magical effects, and monster friendliness based on your deeds." },
    { "no_wanted_points",
      "When ON, deeper wanted bounty uniques grant better rewards regardless of turn-in count. Keep ON if using Reduce Uniques." },
    { "preserve_mode",
      "When ON, missed undiscovered artifacts can spawn again later. Turning OFF makes missed artifacts gone forever (+5% Score)." },
    { "allow_friendly_monster",
      "Allows certain monsters (and virtue-aligned creatures) to spawn friendly to you." },
    { "allow_hostile_monster",
      "Allows hostile monsters of opposing alignments to fight each other in the dungeon." },
    { "allow_pets",
      "Allows summoning and charming pets. Keep ON for Beastmaster, Cavalry, Quylthulg and summoning builds." },
    { "quest_unique",
      "Ensures all 10 random quests in Angband target unique bosses instead of groups of normal monsters." },
    { "no_artifacts",
      "Prevents all artifacts from generating. Major challenge bonus: +15% Score (+60% total when combined with Never Create Ego Items!)." },
    { "no_egos",
      "Prevents random non-jewelry ego items from generating. Major challenge bonus: +15% Score (+60% total when combined with Never Create Artifacts!)." },
    { "no_selling",
      "Disables selling junk to shops and boosts dungeon/quest gold drops instead (eliminates tedious town haul trips). ON by default." },
    { "increase_density",
      "Uses the higher PosChengband 6.1.0 monster density formula on small dungeon levels." },
    { "no_big_dungeons",
      "Allows small levels to generate in dungeons that normally force full-size floors (except Arena)." },
    { "even_proportions",
      "Reshapes extremely wide, thin 'pipe' levels into more balanced dungeon proportions." },
    { "no_chris",
      "Prevents Nexus attacks from teleporting you into another random dungeon (substitutes stat scramble or Baby Foul Curse instead)." },
    { "no_scrambling",
      "Prevents monster attacks from permanently swapping two of your six stats (substitutes a temporary Baby Foul Curse instead)." },
    { "comp_mode",
      "Blocks permanent player race changes (such as polymorphing) except monster evolution; designed for competition/ladder consistency." },

    /* Input Options */
    { "rogue_like_commands",
      "Switches to the vi/roguelike keyset (hjkl/yubn movement). Recommended on laptops and keyboards without a number pad." },
    { "always_pickup",
      "Automatically pick up items when walking onto them (instead of pressing 'g'). Pairs best with Easy Auto-Destroyer or Mogaminator rules." },
    { "online_macros",
      "Reinterprets running macros as walking/direction macros for legacy online terminals. Leave OFF for local/web play." },
    { "quick_messages",
      "Lets any key dismiss -more- prompts, and treats most keys as 'no' at (y/n) prompts for faster play." },
    { "command_menu",
      "Pressing Enter in-game opens a browsable command selection menu. Great for learning keybindings." },
    { "use_old_target",
      "Spells and ranged attacks default to aiming at your previous target if still valid." },
    { "auto_target",
      "Automatically targets the nearest visible hostile monster when firing or casting." },
    { "confirm_destroy",
      "Prompts for confirmation before manually destroying known worthless items." },
    { "confirm_wear",
      "Prompts for confirmation before wielding or wearing a known cursed item." },
    { "confirm_hit_unseen",
      "Prompts before melee-attacking an unseen/invisible monster." },
    { "confirm_hit_visible",
      "Prompts before every melee attack against a visible monster (safety net against accidental bumps)." },
    { "target_pet",
      "Allows targeting your own pets with spells and ranged attacks." },
    { "easy_open",
      "Automatically opens closed doors and chests simply by walking into them." },
    { "easy_disarm",
      "Automatically attempts to disarm known floor traps when walking onto them." },
    { "auto_detect_traps",
      "Automatically uses a trap-detection scroll/device when running outside a trap-detected region." },
    { "auto_map_area",
      "Automatically uses a magic-mapping scroll/device when running into an unmapped region." },
    { "auto_get_ammo",
      "Pressing Ctrl-G automatically travels to pick up nearby visible ammunition." },
    { "auto_get_objects",
      "Pressing Ctrl-G automatically travels to nearby wanted items registered in your autopick rules." },
    { "explore_auto_rest",
      "Auto-Explore (Ctrl-O) automatically Smart-Rests first when injured, low on SP, or suffering recoverable debuffs. ON by default." },
    { "limit_shop_prompts",
      "Caps shop buy/reserve quantity prompts to what you can actually afford." },
    { "numpad_as_cursorkey",
      "Uses numpad keys as cursor arrows instead of digits inside text editors (Mogaminator, macros)." },
    { "use_pack_slots",
      "Keeps each backpack item's letter slot consistent across Read/Quaff/Use prompts instead of re-lettering from 'a'." },

    /* Map Screen Options */
    { "center_player",
      "Keeps the map smoothly centered on your character as you walk." },
    { "center_running",
      "Recenters the map on every step while running/travelling (requires center_player)." },
    { "center_stair_tele",
      "Recenters the map automatically after taking stairs or long teleports." },
    { "view_yellow_lite",
      "Draws torch-lit floor and wall grids in warm yellow tint." },
    { "view_bright_lite",
      "Dims explored grids outside current line-of-sight so your active vision cone stands out clearly." },
    { "view_granite_lite",
      "Applies lighting/LOS color shading to dungeon walls." },
    { "view_special_lite",
      "Applies lighting/LOS color shading to dungeon floors." },
    { "view_perma_grids",
      "Map remembers all permanently lit floor grids you have seen." },
    { "view_torch_grids",
      "Map remembers dark floor grids illuminated only by your torch/light." },
    { "view_unsafe_grids",
      "Marks areas outside Detect Traps coverage on the map (when OFF, uses the green DTrap status indicator instead)." },
    { "fresh_before",
      "Redraws the screen before automated actions (running, resting, macros)." },
    { "fresh_after",
      "Redraws the screen after every monster turn (gives extra feedback; slightly slower)." },
    { "fresh_message",
      "Redraws the screen immediately after every individual message." },
    { "hilite_player",
      "Places the terminal cursor highlight directly over the player symbol." },
    { "display_path",
      "Previews the live projection trajectory line while aiming spells and ranged weapons." },
    { "square_delays",
      "Uses delay^2 ms instead of delay^3 ms for finer control of short animation speeds." },
    { "no_screen_flash",
      "Disables intense full-screen flashes and camera shakes for calmer, photosensitive-friendly visuals." },

    /* Text Display Options */
    { "plain_descriptions",
      "Hides flavor words once identified (e.g. 'Potion of Speed' instead of 'Blue Potion of Speed')." },
    { "depth_in_feet",
      "Shows dungeon depth in classic Angband feet (50 ft per level) instead of dungeon level numbers." },
    { "effective_speed",
      "Shows speed as effective energy multipliers (e.g. 1.50x) instead of raw +10/+20 offsets." },
    { "equippy_chars",
      "Displays miniature colored equipment glyphs on the left sidebar." },
    { "suppress_main_msgs",
      "Hides routine combat messages from the top row when you use a dedicated Messages subwindow." },
    { "display_hp_bar",
      "Shows a visual HP bar on the left character sidebar." },
    { "display_sp_bar",
      "Shows a visual SP (Mana) bar on the left character sidebar." },
    { "display_food_bar",
      "Shows detailed food/satiety status on the sidebar (useful with Classic Hunger)." },
    { "display_upkeep_bar",
      "Displays your remaining pet upkeep capacity on the sidebar." },
    { "display_percentages",
      "Shows numeric percentages instead of star bars for player and monster health." },
    { "decimal_stats",
      "Shows stats above 18 as clean decimals (e.g. 18.50) instead of classic 18/50." },
    { "percentage_life",
      "Displays character life rating as a clear percentage (85% to 115%)." },
    { "show_rogue_keys",
      "Shows a compact roguelike movement key reminder on screen." },
    { "show_energy_cost",
      "Displays the exact turn energy cost of your most recent action." },
    { "compress_savefile",
      "Compresses saved message history inside savefiles to reduce file size." },
    { "abbrev_extra",
      "Abbreviates extra ego/artifact resistances on item descriptions." },
    { "abbrev_all",
      "Abbreviates all item attributes for ultra-compact inventory rows." },
    { "mark_dragon",
      "Marks unknown random dragon armor resistances with '?'." },
    { "exp_need",
      "Shows experience still needed for next level instead of cumulative total XP." },
    { "ignore_unview",
      "Suppresses combat/spell messages from monsters outside your line of sight." },
    { "display_race",
      "Renders the player '@' symbol in a race-specific glyph/color." },
    { "show_origins",
      "Displays where each item was found (monster drop, vault, quest, shop) when inspecting it." },
    { "show_discovery",
      "Displays the turn/time you discovered each item when inspecting it." },
    { "final_dump_origins",
      "Includes item origin tags in final death/victory character dumps." },
    { "always_dump_origins",
      "Includes item origin tags in all manual character dumps." },
    { "easy_mimics",
      "Displays mimic/object-disguised monsters with an obvious 'x' glyph instead of item glyphs." },
    { "display_skill_num",
      "Shows numeric skill ratings alongside verbal tiers (e.g. Superb (82)) on the character sheet." },
    { "reforge_details",
      "Shows detailed success/stat previews and a confirmation prompt before reforging items." },
    { "show_damage_range",
      "Shows spell/breath damage as min-max ranges instead of averages in monster recall." },
    { "show_damage_hp",
      "Uses a visible monster's current live HP when estimating HP-scaled breath damage." },

    /* Gameplay Options */
    { "stack_force_notes",
      "Merges identical items into one stack even if only one has an inscription." },
    { "stack_force_costs",
      "Merges identical items with different shop discounts (keeping the largest discount)." },
    { "expand_list",
      "Allows Look, Target, and Identify-Symbol lists to wrap around from end back to start." },
    { "bound_walls_perm",
      "Draws outer dungeon border walls with the permanent-wall visual." },
    { "last_words",
      "Prompts you to enter famous last words for the Hall of Fame upon character death." },
    { "pet_no_friendly_fire",
      "Prevents your own area spells, balls and breaths from harming your friendly pets. ON by default." },
    { "allow_debug_opts",
      "Unlocks Wizard mode (^W), Debug (^A), and Cheat Options (C). Using any marks the run UNSCORED." },

    /* Disturbance & Alert Options */
    { "find_ignore_stairs",
      "Continue running past staircases instead of stopping." },
    { "find_ignore_doors",
      "Continue running straight through already-open doors." },
    { "find_ignore_veins",
      "Continue running past visible treasure veins." },
    { "find_cut",
      "Cut corners diagonally when running around known hallways (faster, slightly riskier)." },
    { "find_ignore_side",
      "Don't stop running merely because walls open or close beside your corridor." },
    { "travel_ignore_items",
      "Ignore already-identified floor items while auto-travelling so Mogaminator won't interrupt travel." },
    { "check_abort",
      "Allow pressing any key to cancel running, resting, or repeated commands." },
    { "flush_failure",
      "Clear queued keypresses/macros whenever a command fails." },
    { "flush_disturb",
      "Clear queued keypresses/macros whenever movement or resting is disturbed." },
    { "disturb_move",
      "Stop running/resting whenever any monster moves in sight." },
    { "disturb_high",
      "Stop running/resting when a high-level dangerous monster appears in sight." },
    { "disturb_near",
      "Stop running/resting whenever any monster is within sight." },
    { "disturb_pets",
      "Stop running/resting when one of your pets moves in sight." },
    { "disturb_panel",
      "Stop running when the map viewport scrolls to a new panel." },
    { "disturb_state",
      "Stop running/resting whenever your status changes (poison, stun, buffs expiring)." },
    { "disturb_minor",
      "Stop running/resting on minor events (such as monsters opening doors)." },
    { "disturb_town",
      "Stop running when town citizens move in sight." },
    { "disturb_wakeup",
      "Stop running/resting immediately when a sleeping monster wakes up in sight." },
    { "ring_bell",
      "Audibly beep/bell on invalid keypresses or warnings." },
    { "alert_hitpoint",
      "Pause with a warning alert when HP drops below your Hitpoint Warning threshold." },
    { "alert_failure",
      "Show an explicit alert when a command or device fails." },
    { "alert_item_major",
      "Pause with a -more- alert when an artifact or major item drops in view." },
    { "alert_item_minor",
      "Alert when noteworthy minor items drop in view." },
    { "alert_insc_gone",
      "Pause with a -more- alert if an inscribed item is damaged, stolen, or destroyed." },
    { "alert_device_gone",
      "Pause with a -more- alert if a carried wand, staff or rod is destroyed or stolen." },
    { "alert_trap_detect",
      "Alert when stepping outside your Detect Traps safe zone." },
    { "alert_wanted_kill",
      "Pause with a -more- alert when you slay a wanted bounty unique (don't forget its corpse!)." },
    { "alert_poison",
      "Warn before moving if your poison counter is dangerously high relative to your HP." },
    { "warn_lethal_monster",
      "Automatically pause and warn when spotting a monster whose burst damage can one-shot you. ON by default." },

    /* Auto-Destroyer Options */
    { "destroy_items",
      "Enables the Easy Auto-Destroyer (destroys floor/pack clutter not protected by leave_* options below)." },
    { "destroy_feeling",
      "Trigger Easy Auto-Destroyer / Mogaminator rules when an item is sensed by pseudo-ID." },
    { "destroy_identify",
      "Trigger Easy Auto-Destroyer / Mogaminator rules immediately upon identifying an item." },
    { "destroy_debug",
      "Prints the exact Mogaminator rule that matched each auto-pickup or auto-destroy action." },
    { "disable_mogaminator",
      "Temporarily disables the advanced Mogaminator autopick/autodestroy rule engine." },
    { "leave_mogaminator",
      "Never destroy items with the Mogaminator -- simply leave unwanted items on the floor instead." },
    { "check_full_pack",
      "Suppresses multi-item pickup prompts when your backpack is already full." },
    { "delay_autopick",
      "Lets manual pickup take priority before automatic autopick triggers." },
    { "leave_worth",
      "Protects known sellable/valuable items from Easy Auto-Destroyer." },
    { "leave_equip",
      "Protects weapons and armor from Easy Auto-Destroyer." },
    { "leave_chest",
      "Protects unopened chests from Easy Auto-Destroyer." },
    { "leave_wanted",
      "Protects wanted bounty unique corpses from Easy Auto-Destroyer." },
    { "leave_corpse",
      "Protects all corpses and skeletons from Easy Auto-Destroyer." },
    { "leave_junk",
      "Protects junk items (broken sticks, pottery shards) from Easy Auto-Destroyer." },
    { "leave_special",
      "Protects class/race-specific necessities (bones for Archers, corpses for Balrogs, dark lights for Ninjas)." },

    /* List Options */
    { "describe_slots",
      "Shows equipment slot names (Right Hand, Left Ring, Neck, etc.) on the equipment screen." },
    { "show_weights",
      "Displays item weights in inventory, equipment, shop and floor lists." },
    { "show_discounts",
      "Displays shop discount tags on items when selling is enabled." },
    { "show_power",
      "Shows known device damage/heal power right inside inventory lists for quick comparison." },
    { "show_item_graph",
      "Shows item symbols/icons next to each entry in object listings." },
    { "show_item_markers",
      "Prepends compact item markers: ! cursed, * fixed artifact, X randart, ? partial ID, ?? unknown." },
    { "show_special_bags",
      "Includes special race/class pack tabs in the standard 'i' inventory menu." },
    { "shops_mark_unseen",
      "Marks potions, scrolls and mushrooms whose flavor you haven't identified yet as {unseen} in shops." },
    { "black_curses",
      "Renders cursed sticky items in dark/black text on the unwield menu." },
    { "monlist_range",
      "Shows tile distance ('Rng 4') instead of relative X/Y coords for visible monsters in the monster list." },
    { "monlist_range_all",
      "Shows tile distance for all listed monsters, including sensed monsters outside line of sight." },
    { "monlist_los",
      "Splits the nearby monster list into a top Line-of-Sight section and a lower sensed section." },
    { "monlist_awake",
      "Sorts awake monsters ahead of sleeping ones in the monster list." },
    { "monlist_distance",
      "Sorts nearby monsters by closest distance instead of monster level." },
    { "monlist_ungroup",
      "Shows one row per individual monster instead of grouping identical monsters together." },
    { "list_stairs",
      "Includes visible staircases in the nearby Objects list (O / ])." },
    { "show_future_powers",
      "Shows upcoming race/class powers (grayed out) in the 'U' powers menu before you reach their level." },
    { "show_future_spells",
      "Shows upcoming class spells (grayed out) in the 'm' magic menu before you reach their level." },
    { "auto_sticky_labels",
      "Automatically assigns permanent letter keys to race/class powers for consistent muscle memory." },
    { NULL, NULL }
};

void cb_option_explainer(const option_type *opt, char *buf, size_t max)
{
    int i;
    const bool *v;

    if (!opt || !opt->o_var)
    {
        buf[0] = '\0';
        return;
    }
    v = opt->o_var;

    /* Dynamic, value-aware explainers for multi-choice & numeric options */
    if (v == &easy_id)
    {
        switch (cb_get_id_mode())
        {
        case CB_ID_STANDARD:
            strnfmt(buf, max, "Standard (Default): Weapons, armor, jewelry, ammo & devices auto-ID on pickup/wield. Potions & scrolls still need use or Scroll of Identify.");
            return;
        case CB_ID_AUTO_ALL:
            strnfmt(buf, max, "Auto-ID All: Every item (including potions, scrolls & hidden flags) automatically *identifies* on walkover/pickup. Identify scrolls won't spawn.");
            return;
        case CB_ID_CLASSIC:
            strnfmt(buf, max, "Classic (Manual ID): Traditional Angband rules -- try consumables or use Identify/*Identify* scrolls, staves & spells to learn items.");
            return;
        default:
            strnfmt(buf, max, "Gear Only (Legacy): Equipment basic-identifies on pickup while consumables and hidden flags require manual *Identify*.");
            return;
        }
    }
    if (v == &single_pantheon)
    {
        strnfmt(buf, max, "Currently %d of %d divine pantheons active in this world. Lower counts focus unique bosses & god-themed vaults around fewer mythologies.",
            pantheon_count, PANTHEON_MAX - 1);
        return;
    }
    if (v == &guaranteed_pantheon)
    {
        if (pantheon_count >= PANTHEON_MAX - 1)
            strnfmt(buf, max, "All pantheons are active (set Active Pantheons < %d to guarantee a specific pantheon such as Greek, Norse, Hindu or Egyptian).", PANTHEON_MAX - 1);
        else if (game_pantheon > 0 && game_pantheon < PANTHEON_MAX)
            strnfmt(buf, max, "Guarantees the %s pantheon will appear in this world even with reduced Active Pantheons.", pant_list[game_pantheon].name);
        else
            strnfmt(buf, max, "No specific pantheon guaranteed; active pantheons are chosen randomly at character birth.");
        return;
    }
    if (v == &always_small_levels)
    {
        strnfmt(buf, max, "Level size mode: '%s'. Controls how frequently compact dungeon levels generate instead of full-sized floors (press ? for details).",
            lv_size_options[small_level_type]);
        return;
    }
    if (v == &ironman_empty_levels)
    {
        if (generate_empty == EMPTY_ALWAYS)
            strnfmt(buf, max, "Always: Every dungeon level is an open 'arena' floor with little cover! Challenge bonus: +5%% Score.");
        else if (generate_empty == EMPTY_SOMETIMES)
            strnfmt(buf, max, "Sometimes (Default): Open 'arena' levels appear occasionally in select dungeons. Set to Always for +5%% Score.");
        else
            strnfmt(buf, max, "Never: Open 'arena' dungeon levels will never generate.");
        return;
    }
    if (v == &random_artifacts)
    {
        if (random_artifacts)
            strnfmt(buf, max, "Replaces %d%% of fixed standard artifacts with freshly rolled random artifacts (core quest artifacts remain fixed).", random_artifact_pct);
        else
            strnfmt(buf, max, "OFF: All standard fixed artifacts keep their classic stats (additional randarts still spawn normally). Cycle Right to set 10%%-100%%.");
        return;
    }
    if (v == &reduce_uniques)
    {
        if (reduce_uniques)
            strnfmt(buf, max, "Removes %d%% of non-quest unique bosses randomly from this world for a leaner, less crowded roster.", reduce_uniques_pct);
        else
            strnfmt(buf, max, "OFF: Full unique boss roster active. Cycle Right to thin out 10%%-90%% of non-quest uniques.");
        return;
    }
    if (v == &inscriptions_first_dummy)
    {
        if (inscriptions_first == INSCRIPTIONS_FIRST_OFF)
            strnfmt(buf, max, "None (Default): Item inscriptions like {@m1} appear at the end of item names.");
        else if (inscriptions_first == 1)
            strnfmt(buf, max, "User: Places your custom inscriptions before item names while keeping game feelings/curses at the end.");
        else
            strnfmt(buf, max, "All: Places both your custom inscriptions and game pseudo-inscriptions before item names.");
        return;
    }
    if (v == &monlist_zzz_dummy)
    {
        if (monlist_zzz == MONSTER_ZZZ_NONE)
            strnfmt(buf, max, "None: Sleeping monsters in the monster list do not show a Zzz prefix.");
        else if (monlist_zzz == 1)
            strnfmt(buf, max, "Uniq: Marks sleeping unique bosses with a Zzz prefix in the monster list.");
        else
            strnfmt(buf, max, "All: Marks every sleeping monster row with a Zzz prefix in the monster list.");
        return;
    }
    if (v == &temp_file_policy_dummy)
    {
        if (temp_file_policy == TEMP_FILE_POLICY_PROMPT)
            strnfmt(buf, max, "ask: Prompts for confirmation before cleaning leftover temporary floor files from an interrupted session.");
        else if (temp_file_policy == TEMP_FILE_POLICY_FORCE)
            strnfmt(buf, max, "wipe: Automatically deletes leftover temporary floor files without prompting.");
        else
            strnfmt(buf, max, "auto (Default): Safely reconciles or cleans leftover temporary floor files automatically.");
        return;
    }
    if (v == &autorun_max_steps_dummy)
    {
        if (!autorun_max_steps)
            strnfmt(buf, max, "off: Running continues until disturbed by terrain, monsters, or items. Set a cap (6-100) to pause periodically.");
        else
            strnfmt(buf, max, "Pauses running every %d steps to confirm before continuing down long corridors.", autorun_max_steps);
        return;
    }
    if (v == &always_repeat)
    {
        if (!always_repeat_count)
            strnfmt(buf, max, "off: Obvious actions (open/disarm/bash/tunnel) execute once per keypress.");
        else
            strnfmt(buf, max, "Automatically repeats obvious actions (open/disarm/tunnel) up to %d times until complete or disturbed.", always_repeat_count);
        return;
    }
    if (v == &failed_item_retry_count_dummy)
    {
        if (!failed_item_retry_count)
            strnfmt(buf, max, "off: Failed device/item-use attempts do not retry automatically.");
        else
            strnfmt(buf, max, "Automatically retries failed item/device-use commands up to %d times.", failed_item_retry_count);
        return;
    }
    if (v == &map_edge_center_dummy)
    {
        int d = map_edge_center_distance_normalize(map_edge_center_distance);
        strnfmt(buf, max, "Recenters the viewport when within %d tiles of N/S edges or %d tiles of E/W edges (when center_player is off).", d, d * 2);
        return;
    }
    if (v == &msg_pane_wrap_width)
    {
        if (messages_wrap_width > 150)
            strnfmt(buf, max, "off: Messages subwindow wraps naturally at its full pane width.");
        else
            strnfmt(buf, max, "Wraps lines in the Messages subwindow at %d columns.", messages_wrap_width);
        return;
    }
    if (v == &obj_list_width)
    {
        strnfmt(buf, max, "Maximum display width (%d columns) for the inline nearby Objects list.", object_list_width);
        return;
    }
    if (v == &mon_list_width)
    {
        strnfmt(buf, max, "Maximum display width (%d columns) for the inline nearby Monsters list.", monster_list_width);
        return;
    }

    /* Static curated lookup table */
    if (opt->o_text)
    {
        for (i = 0; _opt_descs[i].key; i++)
        {
            if (streq(opt->o_text, _opt_descs[i].key))
            {
                strnfmt(buf, max, "%s", _opt_descs[i].text);
                return;
            }
        }
    }

    /* Graceful fallback */
    strnfmt(buf, max, "%s. Press ? to view the full manual entry in option.txt.", opt->o_desc ? opt->o_desc : "Option");
}

/* =========================================================================
 * Auto-Persistence of Non-Birth User Preferences (crawlband-opts.prf)
 * ========================================================================= */

static bool _opts_file_path(char *buf, size_t max)
{
    if (!ANGBAND_DIR_USER || !ANGBAND_DIR_USER[0]) return FALSE;
    path_build(buf, max, ANGBAND_DIR_USER, "crawlband-opts.prf");
    return TRUE;
}

void cb_save_user_options(void)
{
    char path[1024];
    FILE *fp;
    int i;

    if (arg_test) return;
    if (!_opts_file_path(path, sizeof(path))) return;

    fp = fopen(path, "w");
    if (!fp) return;

    fprintf(fp, "# CrawlBand v1.4.0 Auto-Saved User Preferences\n");
    fprintf(fp, "# Automatically loaded for new characters; saved characters keep their own settings.\n");

    for (i = 0; option_info[i].o_desc; i++)
    {
        if (!option_info[i].o_var || !option_info[i].o_text) continue;
        if (option_info[i].o_page == OPT_PAGE_BIRTH) continue;
        /* Skip dummy holders handled by numeric/mode lines below */
        if (option_info[i].o_var == &map_edge_center_dummy ||
            option_info[i].o_var == &autorun_max_steps_dummy ||
            option_info[i].o_var == &inscriptions_first_dummy ||
            option_info[i].o_var == &monlist_zzz_dummy ||
            option_info[i].o_var == &always_repeat ||
            option_info[i].o_var == &failed_item_retry_count_dummy ||
            option_info[i].o_var == &temp_file_policy_dummy ||
            option_info[i].o_var == &obj_list_width ||
            option_info[i].o_var == &mon_list_width ||
            option_info[i].o_var == &msg_pane_wrap_width)
            continue;

        fprintf(fp, "%c:%s\n", (*option_info[i].o_var) ? 'Y' : 'X', option_info[i].o_text);
    }

    /* Numeric & multi-mode QoL settings */
    fprintf(fp, "N:delay_factor:%d\n", (int)delay_factor);
    fprintf(fp, "N:hitpoint_warn:%d\n", (int)hitpoint_warn);
    fprintf(fp, "N:mana_warn:%d\n", (int)mana_warn);
    fprintf(fp, "N:autosave_l:%d\n", autosave_l ? 1 : 0);
    fprintf(fp, "N:autosave_freq:%d\n", (int)autosave_freq);
    fprintf(fp, "N:map_edge_center:%d\n", (int)map_edge_center_distance_normalize(map_edge_center_distance));
    fprintf(fp, "N:autorun_max_steps:%d\n", (int)autorun_max_steps_normalize(autorun_max_steps));
    fprintf(fp, "N:inscriptions_first:%d\n", (int)inscriptions_first);
    fprintf(fp, "N:monlist_zzz:%d\n", (int)monlist_zzz);
    fprintf(fp, "N:always_repeat_count:%d\n", (int)retry_count_normalize(always_repeat_count));
    fprintf(fp, "N:failed_item_retry_count:%d\n", (int)retry_count_normalize(failed_item_retry_count));
    fprintf(fp, "N:temp_file_policy:%d\n", (int)temp_file_policy);
    fprintf(fp, "N:object_list_width:%d\n", (int)object_list_width);
    fprintf(fp, "N:monster_list_width:%d\n", (int)monster_list_width);
    fprintf(fp, "N:messages_wrap:%d\n", (int)messages_wrap_width_normalize(messages_wrap_width));

    fclose(fp);

#ifdef __EMSCRIPTEN__
    EM_ASM({
        if (window.crawlbandSyncSaves) window.crawlbandSyncSaves();
    });
#endif
}

void cb_load_user_options(void)
{
    char path[1024];
    char line[256];
    FILE *fp;

    if (!_opts_file_path(path, sizeof(path))) return;
    fp = fopen(path, "r");
    if (!fp) return;

    while (fgets(line, sizeof(line), fp))
    {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r'))
            line[--len] = '\0';
        if (len < 3 || line[0] == '#') continue;

        if ((line[0] == 'Y' || line[0] == 'X') && line[1] == ':')
        {
            cptr name = line + 2;
            bool val = (line[0] == 'Y');
            int i;
            for (i = 0; option_info[i].o_desc; i++)
            {
                if (option_info[i].o_page == OPT_PAGE_BIRTH) continue;
                if (option_info[i].o_var && option_info[i].o_text &&
                    streq(option_info[i].o_text, name))
                {
                    int os = option_info[i].o_set;
                    int ob = option_info[i].o_bit;
                    *option_info[i].o_var = val;
                    if (val) option_flag[os] |= (1L << ob);
                    else     option_flag[os] &= ~(1L << ob);
                    break;
                }
            }
        }
        else if (line[0] == 'N' && line[1] == ':')
        {
            char *sep = strchr(line + 2, ':');
            int val;
            if (!sep) continue;
            *sep = '\0';
            val = atoi(sep + 1);
            if (streq(line + 2, "delay_factor") && val >= 0 && val <= 9)
                delay_factor = (byte)val;
            else if (streq(line + 2, "hitpoint_warn") && val >= 0 && val <= 9)
                hitpoint_warn = (byte)val;
            else if (streq(line + 2, "mana_warn") && val >= 0 && val <= 9)
                mana_warn = (byte)val;
            else if (streq(line + 2, "autosave_l"))
                autosave_l = (val != 0);
            else if (streq(line + 2, "autosave_freq") && val >= 0 && val <= 25000)
            {
                autosave_freq = autosave_freq_normalize((s16b)val);
                autosave_t = (autosave_freq > 0);
            }
            else if (streq(line + 2, "map_edge_center"))
                map_edge_center_distance = map_edge_center_distance_normalize((byte)val);
            else if (streq(line + 2, "autorun_max_steps"))
                autorun_max_steps = autorun_max_steps_normalize((byte)val);
            else if (streq(line + 2, "inscriptions_first") && val >= 0 && val <= INSCRIPTIONS_FIRST_ON)
                inscriptions_first = (byte)val;
            else if (streq(line + 2, "monlist_zzz") && val >= 0 && val <= MONSTER_ZZZ_ALL)
                monlist_zzz = (byte)val;
            else if (streq(line + 2, "always_repeat_count"))
                always_repeat_count = retry_count_normalize((byte)val);
            else if (streq(line + 2, "failed_item_retry_count"))
                failed_item_retry_count = retry_count_normalize((byte)val);
            else if (streq(line + 2, "temp_file_policy") && val >= 0 && val <= 2)
                temp_file_policy = (byte)val;
            else if (streq(line + 2, "object_list_width") && val >= 24 && val <= 160)
                object_list_width = (byte)val;
            else if (streq(line + 2, "monster_list_width") && val >= 24 && val <= 160)
                monster_list_width = (byte)val;
            else if (streq(line + 2, "messages_wrap") && val >= 20 && val <= 200)
                messages_wrap_width = messages_wrap_width_normalize((byte)val);
        }
    }

    fclose(fp);
}
