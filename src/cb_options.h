#ifndef INCLUDED_CB_OPTIONS_H
#define INCLUDED_CB_OPTIONS_H

#include "angband.h"

/*
 * Sentinel keycode pushed via Term_keypress() exclusively while the
 * CrawlBand tabbed options screen is active, signaling a queued mouse event.
 */
#define CB_OPT_MOUSE_KEY    0x1E

/* Item Identification 3-Mode abstraction over (easy_id, auto_id_gear) */
enum {
    CB_ID_STANDARD = 0,   /* easy_id=TRUE,  auto_id_gear=TRUE  (default) */
    CB_ID_AUTO_ALL = 1,   /* easy_id=TRUE,  auto_id_gear=FALSE */
    CB_ID_CLASSIC  = 2,   /* easy_id=FALSE, auto_id_gear=FALSE */
    CB_ID_GEAR_ONLY = 3   /* easy_id=FALSE, auto_id_gear=TRUE  (legacy) */
};

/* Birth option presets */
enum {
    CB_PRESET_MODERN = 0,
    CB_PRESET_CLASSIC = 1,
    CB_PRESET_CHALLENGE = 2,
    CB_PRESET_RELAXED = 3,
    CB_PRESET_COUNT = 4
};

/* Mouse event bridge (SDL2 & Emscripten WASM) */
extern bool cb_options_ui_active;
extern void cb_options_push_mouse(int col, int row, int button, bool motion);
extern bool cb_options_pop_mouse(int *col, int *row, int *button, bool *motion);

/* Item Identification 3-mode helpers (100% savefile-compatible) */
extern int  cb_get_id_mode(void);
extern void cb_set_id_mode(int mode);
extern void cb_cycle_id_mode(int delta);
extern cptr cb_id_mode_label(void);

/* Scoring, mid-game safety, and presets */
extern int  cb_birth_score_pct(void);
extern void cb_format_run_scoring_banner(char *buf, size_t max, byte *attr);
extern void cb_option_score_badge(const option_type *opt, char *buf, size_t max, byte *attr);
extern bool cb_birth_option_midgame_safe(const bool *o_var);
extern bool cb_option_is_editable(const option_type *opt);

extern cptr cb_preset_name(int preset_id);
extern int  cb_detect_birth_preset(void);
extern void cb_apply_birth_preset(int preset_id);

/* Live value-aware explainer */
extern void cb_option_explainer(const option_type *opt, char *buf, size_t max);
extern bool cb_option_is_featured(cptr o_text);

/* Auto-persistence of user QoL/UI preferences (ANGBAND_DIR_USER/crawlband-opts.prf) */
extern void cb_save_user_options(void);
extern void cb_load_user_options(void);

#endif /* INCLUDED_CB_OPTIONS_H */
