#ifndef INCLUDED_SDL2_AUDIO_H
#define INCLUDED_SDL2_AUDIO_H

#include "h-basic.h"

/*
 * CrawlBand Original CC0 Procedural Retro Audio Contract (v1.3.0)
 *
 * Native desktop: lightweight 22050 Hz mono PCM synth via SDL_OpenAudioDevice.
 * WebAssembly (__EMSCRIPTEN__): forwards cue ID to window.crawlbandPlaySfx(id)
 * in site/js/audio.js. Zero external audio asset downloads required.
 */

enum {
    SFX_NONE        = 0,
    SFX_MELEE_HIT   = 1,
    SFX_MELEE_CRIT  = 2,
    SFX_MELEE_MISS  = 3,
    SFX_FIRE        = 4,
    SFX_COLD        = 5,
    SFX_ELEC        = 6,
    SFX_ACID        = 7,
    SFX_POIS        = 8,
    SFX_MAGIC       = 9,
    SFX_BOWLING     = 10,
    SFX_WINDUP      = 11,
    SFX_WINDUP_FIRE = 12,
    SFX_GOLD        = 13,
    SFX_ARTIFACT    = 14,
    SFX_LEVELUP     = 15,
    SFX_STAIRS      = 16,
    SFX_LOW_HP      = 17,
    SFX_DOOR        = 18,
    SFX_VICTORY     = 19,
    SFX_COUNT       = 20
};

#ifdef USE_SDL2

extern void sdl2_audio_init(void);
extern void sdl2_audio_quit(void);
extern void sdl2_audio_set_enabled(bool enabled);
extern void sdl2_audio_set_volume(int vol_0_to_100);
extern void sdl2_audio_play(int sfx_id);
extern int  sdl2_audio_sfx_for_gf(int gf_type);

#else /* !USE_SDL2: zero-cost no-op stubs for GCU-only builds */

#define sdl2_audio_init()                ((void)0)
#define sdl2_audio_quit()                ((void)0)
#define sdl2_audio_set_enabled(en)       ((void)(en))
#define sdl2_audio_set_volume(vol)       ((void)(vol))
#define sdl2_audio_play(id)              ((void)(id))
#define sdl2_audio_sfx_for_gf(gf)        (SFX_NONE)

#endif /* USE_SDL2 */

#endif /* INCLUDED_SDL2_AUDIO_H */
