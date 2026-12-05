/*
 * File: sdl2-audio.c
 * Purpose: Original CC0 procedural retro SFX synthesizer for CrawlBand (v1.3.0)
 *
 * Native desktop: lightweight 22050 Hz mono PCM mixer via SDL_OpenAudioDevice
 * (zero external audio files, zero heap allocations, graceful silent fallback
 * on headless/dummy audio environments).
 * Emscripten WASM: forwards SFX cue IDs directly to site/js/audio.js Web Audio.
 */

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#endif

#include "angband.h"

#ifdef USE_SDL2

#include "sdl2-vfx.h"
#include "sdl2-audio.h"
#include <math.h>

#ifndef __EMSCRIPTEN__
#ifndef SDL_MAIN_HANDLED
#define SDL_MAIN_HANDLED
#endif
#include <SDL.h>
#endif

int sdl2_audio_sfx_for_gf(int gf_type)
{
    switch (gf_type)
    {
    case GF_FIRE:
    case GF_PLASMA:
    case GF_HELL_FIRE:
    case GF_METEOR:
        return SFX_FIRE;
    case GF_COLD:
    case GF_ICE:
        return SFX_COLD;
    case GF_ELEC:
        return SFX_ELEC;
    case GF_ACID:
        return SFX_ACID;
    case GF_POIS:
    case GF_NUKE:
        return SFX_POIS;
    default:
        return SFX_MAGIC;
    }
}

#ifdef __EMSCRIPTEN__

void sdl2_audio_init(void)
{
    /* Web Audio context is owned and unlocked on user gesture by site/js/audio.js */
}

void sdl2_audio_quit(void)
{
}

void sdl2_audio_set_enabled(bool enabled)
{
    sdl2_vfx_opts.audio_enabled = enabled ? TRUE : FALSE;
    EM_ASM({
        if (typeof window !== 'undefined' && typeof window.crawlbandSetAudio === 'function') {
            window.crawlbandSetAudio($0 ? true : false, $1);
        }
    }, sdl2_vfx_opts.audio_enabled ? 1 : 0, sdl2_vfx_opts.audio_volume);
}

void sdl2_audio_set_volume(int vol_0_to_100)
{
    if (vol_0_to_100 < 0) vol_0_to_100 = 0;
    if (vol_0_to_100 > 100) vol_0_to_100 = 100;
    sdl2_vfx_opts.audio_volume = vol_0_to_100;
    EM_ASM({
        if (typeof window !== 'undefined' && typeof window.crawlbandSetAudio === 'function') {
            window.crawlbandSetAudio($0 ? true : false, $1);
        }
    }, sdl2_vfx_opts.audio_enabled ? 1 : 0, sdl2_vfx_opts.audio_volume);
}

void sdl2_audio_play(int sfx_id)
{
    if (!sdl2_vfx_opts.audio_enabled) return;
    if (sfx_id <= SFX_NONE || sfx_id >= SFX_COUNT) return;
    EM_ASM({
        if (typeof window !== 'undefined' && typeof window.crawlbandPlaySfx === 'function') {
            window.crawlbandPlaySfx($0);
        }
    }, sfx_id);
}

#else /* Native SDL2 procedural PCM synthesizer */

#define AUDIO_SAMPLE_RATE 22050
#define AUDIO_MAX_VOICES  8

enum {
    WAVE_SINE = 0,
    WAVE_SQUARE,
    WAVE_TRIANGLE,
    WAVE_NOISE
};

typedef struct {
    bool  active;
    int   wave;
    int   pos;
    int   len;
    int   delay;
    float freq0;
    float freq1;
    float phase;
    float amp;
    u32b  rng;
} sfx_voice_t;

static SDL_AudioDeviceID _audio_dev = 0;
static bool              _audio_ready = FALSE;
static sfx_voice_t       _voices[AUDIO_MAX_VOICES];
static u32b              _last_play_ms[SFX_COUNT];

static float _voice_sample(sfx_voice_t *v)
{
    float t = (v->len > 0) ? ((float)v->pos / (float)v->len) : 1.0f;
    float freq = v->freq0 + (v->freq1 - v->freq0) * t;
    float env = (t < 0.08f) ? (t / 0.08f) : (1.0f - (t - 0.08f) / 0.92f);
    float s = 0.0f;

    if (env < 0.0f) env = 0.0f;
    v->phase += freq / (float)AUDIO_SAMPLE_RATE;
    if (v->phase >= 1.0f) v->phase -= (float)((int)v->phase);

    switch (v->wave)
    {
    case WAVE_SINE:
        s = sinf(v->phase * 6.2831853f);
        break;
    case WAVE_SQUARE:
        s = (v->phase < 0.5f) ? 0.75f : -0.75f;
        break;
    case WAVE_TRIANGLE:
        s = (v->phase < 0.5f) ? (4.0f * v->phase - 1.0f) : (3.0f - 4.0f * v->phase);
        break;
    case WAVE_NOISE:
        v->rng = v->rng * 1664525u + 1013904223u;
        s = ((float)((s32b)(v->rng >> 16) - 32768) / 32768.0f);
        break;
    }
    return s * env * v->amp;
}

static void SDLCALL _audio_callback(void *userdata, Uint8 *stream, int len_bytes)
{
    Sint16 *out = (Sint16 *)stream;
    int samples = len_bytes / (int)sizeof(Sint16);
    float master = (sdl2_vfx_opts.audio_enabled ? (float)sdl2_vfx_opts.audio_volume / 100.0f : 0.0f);
    int i, v;
    (void)userdata;

    for (i = 0; i < samples; i++)
    {
        float mix = 0.0f;
        for (v = 0; v < AUDIO_MAX_VOICES; v++)
        {
            sfx_voice_t *vc = &_voices[v];
            if (!vc->active) continue;
            if (vc->delay > 0)
            {
                vc->delay--;
                continue;
            }
            mix += _voice_sample(vc);
            vc->pos++;
            if (vc->pos >= vc->len)
                vc->active = FALSE;
        }
        mix *= master * 0.45f;
        if (mix > 0.98f) mix = 0.98f;
        if (mix < -0.98f) mix = -0.98f;
        out[i] = (Sint16)(mix * 32767.0f);
    }
}

static void _add_voice(int wave, int delay_ms, int dur_ms, float f0, float f1, float amp)
{
    int i, slot = -1;
    for (i = 0; i < AUDIO_MAX_VOICES; i++)
    {
        if (!_voices[i].active)
        {
            slot = i;
            break;
        }
    }
    if (slot < 0) slot = 0;

    _voices[slot].active = TRUE;
    _voices[slot].wave = wave;
    _voices[slot].pos = 0;
    _voices[slot].delay = (delay_ms * AUDIO_SAMPLE_RATE) / 1000;
    _voices[slot].len = MAX(1, (dur_ms * AUDIO_SAMPLE_RATE) / 1000);
    _voices[slot].freq0 = f0;
    _voices[slot].freq1 = f1;
    _voices[slot].phase = 0.0f;
    _voices[slot].amp = amp;
    _voices[slot].rng = 0x12345678u ^ (u32b)(slot * 2654435761u) ^ SDL_GetTicks();
}

void sdl2_audio_init(void)
{
    SDL_AudioSpec want, have;

    if (_audio_ready) return;
    memset(_voices, 0, sizeof(_voices));
    memset(_last_play_ms, 0, sizeof(_last_play_ms));

    if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0)
        return;

    memset(&want, 0, sizeof(want));
    want.freq = AUDIO_SAMPLE_RATE;
    want.format = AUDIO_S16SYS;
    want.channels = 1;
    want.samples = 512;
    want.callback = _audio_callback;

    _audio_dev = SDL_OpenAudioDevice(NULL, 0, &want, &have, 0);
    if (_audio_dev == 0)
        return;

    _audio_ready = TRUE;
    SDL_PauseAudioDevice(_audio_dev, 0);
}

void sdl2_audio_quit(void)
{
    if (_audio_ready && _audio_dev)
    {
        SDL_CloseAudioDevice(_audio_dev);
        _audio_dev = 0;
    }
    _audio_ready = FALSE;
}

void sdl2_audio_set_enabled(bool enabled)
{
    sdl2_vfx_opts.audio_enabled = enabled ? TRUE : FALSE;
    if (enabled && !_audio_ready)
        sdl2_audio_init();
}

void sdl2_audio_set_volume(int vol_0_to_100)
{
    if (vol_0_to_100 < 0) vol_0_to_100 = 0;
    if (vol_0_to_100 > 100) vol_0_to_100 = 100;
    sdl2_vfx_opts.audio_volume = vol_0_to_100;
}

void sdl2_audio_play(int sfx_id)
{
    u32b now;
    if (!sdl2_vfx_opts.audio_enabled) return;
    if (sfx_id <= SFX_NONE || sfx_id >= SFX_COUNT) return;
    if (!_audio_ready)
    {
        sdl2_audio_init();
        if (!_audio_ready) return;
    }

    now = SDL_GetTicks();
    if (_last_play_ms[sfx_id] && (now - _last_play_ms[sfx_id]) < 40)
        return;
    _last_play_ms[sfx_id] = now;

    SDL_LockAudioDevice(_audio_dev);
    switch (sfx_id)
    {
    case SFX_MELEE_HIT:
        _add_voice(WAVE_TRIANGLE, 0, 65, 190.0f, 75.0f, 0.70f);
        _add_voice(WAVE_NOISE,    0, 40, 400.0f, 150.0f, 0.45f);
        break;
    case SFX_MELEE_CRIT:
        _add_voice(WAVE_SQUARE,   0, 95, 280.0f, 95.0f, 0.75f);
        _add_voice(WAVE_TRIANGLE, 25, 110, 660.0f, 990.0f, 0.65f);
        _add_voice(WAVE_NOISE,    0, 55, 500.0f, 120.0f, 0.50f);
        break;
    case SFX_MELEE_MISS:
        _add_voice(WAVE_NOISE,    0, 50, 320.0f, 180.0f, 0.25f);
        break;
    case SFX_FIRE:
        _add_voice(WAVE_NOISE,    0, 140, 260.0f, 90.0f, 0.60f);
        _add_voice(WAVE_TRIANGLE, 0, 130, 170.0f, 70.0f, 0.50f);
        break;
    case SFX_COLD:
        _add_voice(WAVE_SINE,     0, 120, 1050.0f, 1650.0f, 0.55f);
        _add_voice(WAVE_TRIANGLE, 20, 110, 1480.0f, 1980.0f, 0.35f);
        break;
    case SFX_ELEC:
        _add_voice(WAVE_SQUARE,   0, 55, 920.0f, 340.0f, 0.55f);
        _add_voice(WAVE_SQUARE,  45, 65, 760.0f, 220.0f, 0.45f);
        break;
    case SFX_ACID:
        _add_voice(WAVE_NOISE,    0, 115, 650.0f, 240.0f, 0.50f);
        _add_voice(WAVE_SINE,     0, 110, 420.0f, 260.0f, 0.35f);
        break;
    case SFX_POIS:
        _add_voice(WAVE_TRIANGLE, 0, 135, 310.0f, 145.0f, 0.55f);
        break;
    case SFX_MAGIC:
        _add_voice(WAVE_SINE,     0, 130, 520.0f, 1040.0f, 0.55f);
        _add_voice(WAVE_TRIANGLE, 30, 120, 780.0f, 1320.0f, 0.40f);
        break;
    case SFX_BOWLING:
        _add_voice(WAVE_TRIANGLE, 0, 155, 145.0f, 48.0f, 0.85f);
        _add_voice(WAVE_NOISE,    0, 85, 220.0f, 70.0f, 0.60f);
        break;
    case SFX_WINDUP:
        _add_voice(WAVE_SQUARE,   0, 180, 260.0f, 740.0f, 0.50f);
        break;
    case SFX_WINDUP_FIRE:
        _add_voice(WAVE_SQUARE,   0, 190, 1180.0f, 170.0f, 0.70f);
        _add_voice(WAVE_NOISE,    0, 120, 520.0f, 110.0f, 0.45f);
        break;
    case SFX_GOLD:
        _add_voice(WAVE_SINE,     0, 55, 988.0f, 988.0f, 0.45f);
        _add_voice(WAVE_SINE,    45, 75, 1319.0f, 1319.0f, 0.50f);
        break;
    case SFX_ARTIFACT:
        _add_voice(WAVE_TRIANGLE,  0, 90, 523.0f, 523.0f, 0.55f);
        _add_voice(WAVE_TRIANGLE, 70, 90, 659.0f, 659.0f, 0.55f);
        _add_voice(WAVE_TRIANGLE,140, 90, 784.0f, 784.0f, 0.60f);
        _add_voice(WAVE_SINE,    210,160, 1046.0f, 1046.0f, 0.65f);
        break;
    case SFX_LEVELUP:
        _add_voice(WAVE_SQUARE,    0, 80, 440.0f, 440.0f, 0.45f);
        _add_voice(WAVE_SQUARE,   70, 80, 554.0f, 554.0f, 0.45f);
        _add_voice(WAVE_SQUARE,  140, 80, 659.0f, 659.0f, 0.50f);
        _add_voice(WAVE_TRIANGLE,210,160, 880.0f, 880.0f, 0.60f);
        break;
    case SFX_STAIRS:
        _add_voice(WAVE_TRIANGLE,  0, 45, 360.0f, 320.0f, 0.45f);
        _add_voice(WAVE_TRIANGLE, 55, 45, 290.0f, 250.0f, 0.45f);
        _add_voice(WAVE_TRIANGLE,110, 55, 220.0f, 180.0f, 0.45f);
        break;
    case SFX_LOW_HP:
        _add_voice(WAVE_SINE,      0, 75, 82.0f, 62.0f, 0.65f);
        _add_voice(WAVE_SINE,     95, 85, 76.0f, 55.0f, 0.55f);
        break;
    case SFX_DOOR:
        _add_voice(WAVE_TRIANGLE,  0, 65, 220.0f, 125.0f, 0.40f);
        break;
    case SFX_VICTORY:
        _add_voice(WAVE_TRIANGLE,  0, 90, 523.0f, 523.0f, 0.55f);
        _add_voice(WAVE_TRIANGLE, 80, 90, 659.0f, 659.0f, 0.55f);
        _add_voice(WAVE_TRIANGLE,160, 90, 784.0f, 784.0f, 0.60f);
        _add_voice(WAVE_TRIANGLE,240, 90, 988.0f, 988.0f, 0.60f);
        _add_voice(WAVE_SINE,    320,220, 1046.0f, 1046.0f, 0.70f);
        break;
    default:
        break;
    }
    SDL_UnlockAudioDevice(_audio_dev);
}

#endif /* __EMSCRIPTEN__ */
#endif /* USE_SDL2 */
