/* ==========================================================================
   CrawlBand Clean-Room Procedural Retro SFX Engine (site/js/audio.js)
   100% original CC0 Web Audio API synthesizer matching src/sdl2-audio.h
   SFX_* enum (0..19). Zero external audio files, strict CSP-clean.
   ========================================================================== */

(function () {
  'use strict';

  const STORAGE_KEY = 'crawlband_audio_prefs_v1';

  const SFX = {
    NONE: 0,
    MELEE_HIT: 1,
    MELEE_CRIT: 2,
    MELEE_MISS: 3,
    FIRE: 4,
    COLD: 5,
    ELEC: 6,
    ACID: 7,
    POIS: 8,
    MAGIC: 9,
    BOWLING: 10,
    WINDUP: 11,
    WINDUP_FIRE: 12,
    GOLD: 13,
    ARTIFACT: 14,
    LEVELUP: 15,
    STAIRS: 16,
    LOW_HP: 17,
    DOOR: 18,
    VICTORY: 19
  };

  let enabled = false;
  let volume = 35; // 0..100
  let audioCtx = null;
  let noiseBuffer = null;
  const lastPlayedAt = new Map();

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (typeof parsed.enabled === 'boolean') enabled = parsed.enabled;
      if (typeof parsed.volume === 'number') {
        volume = Math.max(0, Math.min(100, Math.round(parsed.volume)));
      }
    }
  } catch (_) {
    // defaults
  }

  function persist() {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ enabled, volume }));
    } catch (_) {
      // ignore
    }
  }

  function ensureContext() {
    if (!audioCtx) {
      const Ctor = window.AudioContext || window.webkitAudioContext;
      if (!Ctor) return null;
      try {
        audioCtx = new Ctor();
      } catch (_) {
        return null;
      }
    }
    if (audioCtx.state === 'suspended') {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function getNoiseBuffer(ctx) {
    if (noiseBuffer) return noiseBuffer;
    const len = Math.floor(ctx.sampleRate * 0.25);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const ch = buf.getChannelData(0);
    // Deterministic xorshift white noise
    let seed = 0x51a7c3d1;
    for (let i = 0; i < len; i += 1) {
      seed ^= seed << 13;
      seed ^= seed >>> 17;
      seed ^= seed << 5;
      ch[i] = ((seed >>> 0) / 0xFFFFFFFF) * 2 - 1;
    }
    noiseBuffer = buf;
    return buf;
  }

  function masterGain() {
    return Math.max(0, Math.min(1, volume / 100)) * 0.32;
  }

  function tone(ctx, type, f0, f1, startOffset, dur, gainScale) {
    const t0 = ctx.currentTime + startOffset;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(Math.max(30, f0), t0);
    if (f1 && f1 !== f0) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(30, f1), t0 + dur);
    }
    const peak = Math.max(0.001, masterGain() * (gainScale || 1));
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.linearRampToValueAtTime(peak, t0 + Math.min(0.008, dur * 0.2));
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t0 + dur + 0.01);
  }

  function noiseBurst(ctx, filterType, freq, startOffset, dur, gainScale) {
    const t0 = ctx.currentTime + startOffset;
    const src = ctx.createBufferSource();
    src.buffer = getNoiseBuffer(ctx);
    const filter = ctx.createBiquadFilter();
    filter.type = filterType || 'bandpass';
    filter.frequency.setValueAtTime(freq || 1200, t0);
    const g = ctx.createGain();
    const peak = Math.max(0.001, masterGain() * (gainScale || 0.7));
    g.gain.setValueAtTime(peak, t0);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    src.connect(filter);
    filter.connect(g);
    g.connect(ctx.destination);
    src.start(t0);
    src.stop(t0 + dur + 0.01);
  }

  function playSfxInternal(id, ignoreEnabled) {
    if (!ignoreEnabled && !enabled) return;
    if (volume <= 0) return;
    if (!id || id <= 0) return;

    const now = performance.now();
    const prev = lastPlayedAt.get(id) || 0;
    // Coalesce rapid repeated hits/AoEs cleanly (45ms per-effect cooldown)
    if (now - prev < 45) return;
    lastPlayedAt.set(id, now);

    const ctx = ensureContext();
    if (!ctx) return;

    switch (id) {
      case SFX.MELEE_HIT:
        tone(ctx, 'triangle', 190, 72, 0, 0.075, 0.9);
        noiseBurst(ctx, 'bandpass', 950, 0, 0.05, 0.55);
        break;
      case SFX.MELEE_CRIT:
        tone(ctx, 'sawtooth', 320, 95, 0, 0.11, 0.95);
        tone(ctx, 'square', 640, 220, 0.02, 0.09, 0.6);
        noiseBurst(ctx, 'highpass', 1400, 0, 0.08, 0.65);
        break;
      case SFX.MELEE_MISS:
        noiseBurst(ctx, 'bandpass', 1700, 0, 0.055, 0.32);
        tone(ctx, 'sine', 420, 240, 0, 0.045, 0.25);
        break;
      case SFX.FIRE:
        noiseBurst(ctx, 'lowpass', 780, 0, 0.16, 0.85);
        tone(ctx, 'sawtooth', 165, 68, 0, 0.14, 0.5);
        break;
      case SFX.COLD:
        tone(ctx, 'sine', 1320, 1760, 0, 0.09, 0.55);
        tone(ctx, 'triangle', 1980, 1100, 0.04, 0.11, 0.45);
        break;
      case SFX.ELEC:
        tone(ctx, 'square', 980, 240, 0, 0.06, 0.55);
        tone(ctx, 'sawtooth', 1480, 390, 0.045, 0.075, 0.5);
        noiseBurst(ctx, 'highpass', 2600, 0, 0.09, 0.45);
        break;
      case SFX.ACID:
        noiseBurst(ctx, 'bandpass', 2200, 0, 0.14, 0.65);
        tone(ctx, 'triangle', 340, 150, 0.02, 0.11, 0.35);
        break;
      case SFX.POIS:
        tone(ctx, 'sine', 280, 440, 0, 0.07, 0.45);
        tone(ctx, 'sine', 360, 560, 0.06, 0.08, 0.4);
        break;
      case SFX.MAGIC:
        tone(ctx, 'sine', 520, 880, 0, 0.11, 0.55);
        tone(ctx, 'triangle', 780, 1170, 0.04, 0.12, 0.45);
        break;
      case SFX.BOWLING:
        tone(ctx, 'triangle', 150, 52, 0, 0.14, 1.0);
        noiseBurst(ctx, 'lowpass', 620, 0.03, 0.11, 0.8);
        break;
      case SFX.WINDUP:
        tone(ctx, 'sawtooth', 220, 660, 0, 0.18, 0.5);
        tone(ctx, 'sine', 440, 880, 0.03, 0.15, 0.35);
        break;
      case SFX.WINDUP_FIRE:
        tone(ctx, 'sawtooth', 840, 160, 0, 0.18, 0.85);
        noiseBurst(ctx, 'bandpass', 1500, 0, 0.15, 0.7);
        break;
      case SFX.GOLD:
        tone(ctx, 'sine', 1318, 1568, 0, 0.06, 0.55);
        tone(ctx, 'sine', 1975, 2093, 0.055, 0.09, 0.5);
        break;
      case SFX.ARTIFACT:
        tone(ctx, 'triangle', 523, 523, 0, 0.1, 0.65);
        tone(ctx, 'triangle', 659, 659, 0.08, 0.1, 0.65);
        tone(ctx, 'triangle', 784, 784, 0.16, 0.11, 0.7);
        tone(ctx, 'sine', 1046, 1046, 0.24, 0.22, 0.75);
        break;
      case SFX.LEVELUP:
        tone(ctx, 'square', 440, 440, 0, 0.08, 0.45);
        tone(ctx, 'square', 554, 554, 0.075, 0.08, 0.45);
        tone(ctx, 'square', 659, 659, 0.15, 0.09, 0.5);
        tone(ctx, 'triangle', 880, 880, 0.23, 0.22, 0.7);
        break;
      case SFX.STAIRS:
        tone(ctx, 'triangle', 392, 330, 0, 0.07, 0.5);
        tone(ctx, 'triangle', 330, 262, 0.07, 0.09, 0.5);
        break;
      case SFX.LOW_HP:
        tone(ctx, 'sine', 110, 82, 0, 0.1, 0.65);
        tone(ctx, 'sine', 110, 78, 0.14, 0.11, 0.55);
        break;
      case SFX.DOOR:
        tone(ctx, 'triangle', 175, 115, 0, 0.08, 0.55);
        noiseBurst(ctx, 'lowpass', 520, 0.01, 0.06, 0.4);
        break;
      case SFX.VICTORY:
        tone(ctx, 'triangle', 523, 523, 0, 0.12, 0.7);
        tone(ctx, 'triangle', 659, 659, 0.11, 0.12, 0.7);
        tone(ctx, 'triangle', 784, 784, 0.22, 0.12, 0.75);
        tone(ctx, 'triangle', 1046, 1046, 0.34, 0.32, 0.85);
        break;
      default:
        tone(ctx, 'sine', 440, 330, 0, 0.06, 0.35);
        break;
    }
  }

  window.crawlbandPlaySfx = function (sfxId) {
    playSfxInternal(Number(sfxId) || 0, false);
  };

  window.crawlbandSetAudio = function (en, vol) {
    // Ignore early C init defaults before play.js finishes authoritative boot sync
    if (!window._crawlbandWebAudioReady) return;
    enabled = Boolean(en);
    if (typeof vol === 'number' && !Number.isNaN(vol)) {
      volume = Math.max(0, Math.min(100, Math.round(vol)));
    }
    persist();
    window.dispatchEvent(new CustomEvent('crawlband:audiochange'));
  };

  window.CrawlBandAudio = {
    SFX,
    isEnabled() { return enabled; },
    getVolume() { return volume; },
    setEnabled(val) {
      enabled = Boolean(val);
      persist();
      if (enabled) ensureContext();
    },
    setVolume(val) {
      volume = Math.max(0, Math.min(100, Math.round(Number(val) || 0)));
      persist();
    },
    testSfx() {
      ensureContext();
      playSfxInternal(SFX.ARTIFACT, true);
    }
  };
})();
