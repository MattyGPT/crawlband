/* ==========================================================================
   CrawlBand Browser-Playable Workstation Controller (site/js/play.js)
   v1.3.0:
   - Offline PWA Service Worker registration + Install App prompt
   - Persistent IDBFS at /persist + ?sprint=<slug> isolated save slots
   - Visual/Audio Settings synced to C WASM helpers + Web Audio SFX
   - Mobile & Tablet Touch HUD (8-way compass, Melee/Caster/Ranged presets,
     collapsible drawer, pinch-to-zoom, automatic <=820px compact mode)
   - Browser Gamepad API poller mirroring native SDL_GameController bindings
   - Strict CSP-clean (zero inline styles / zero .style mutations)
   ========================================================================== */

(function () {
  'use strict';

  const ASSET_VER = '1.4.0';
  const bootStartMs = performance.now();
  const PERSIST_ROOT = '/persist';
  const PERSIST_SUBDIRS = ['user', 'save', 'apex', 'bone', 'data', 'script'];
  const SPRINT_SLUG_RE = /^[a-z0-9_-]{1,24}$/;
  const PREFS_KEY = 'crawlband_play_prefs_v1';

  const INPUT_MODE = { KEYBOARD: 0, GAMEPAD: 1, TOUCH: 2 };

  const DEFAULT_SPRINTS = [
    {
      slug: 'pits',
      name: 'Crucible of Pits',
      category: 'Flagship Sprint',
      duration: '20-35 min',
      difficulty: 'Challenging',
      tagline: 'Central shop & reforge hub surrounded by 14 escalating glass-walled chambers and a final boss vault.'
    },
    {
      slug: 'linesprint',
      name: 'The Iron Corridor',
      category: 'Flagship Sprint',
      duration: '15-25 min',
      difficulty: 'Intense',
      tagline: '1-tile linear gauntlet with 3x3 sidestep alcoves and 5 milestone shops where Knockback-Bowling & beam dodging shine.'
    },
    {
      slug: 'draft',
      name: 'The Crucible Draft',
      category: 'Micro-Game',
      duration: '15-25 min',
      difficulty: 'Medium',
      tagline: '10-wave roguelite Boss Rush: clear each wave to pick 1 of 3 smart-filtered Draft Pedestals.'
    },
    {
      slug: 'pocket',
      name: 'Pocket Band',
      category: 'Micro-Game',
      duration: '25-35 min',
      difficulty: 'Classic',
      tagline: 'Full Angband arc compressed into 10 compact floors (DL 10-100) + Hub Town with 5x XP.'
    },
    {
      slug: 'predator',
      name: 'Apex Predator',
      category: 'Micro-Game',
      duration: '15-25 min',
      difficulty: 'Exotic',
      tagline: 'Monster-Races-Only 8x XP evolution gauntlet across 6 predator arenas with Mutagen Shrines.'
    },
    {
      slug: 'vaults',
      name: 'The Four Vaults',
      category: 'Micro-Game',
      duration: '20-30 min',
      difficulty: 'Hard',
      tagline: '4 elemental wings guarding CrawlBand\'s 4 Multi-Piece Artifact Sets; complete a set to unseal the Crown Vault.'
    },
    {
      slug: 'dojo',
      name: 'Beam & Bowling',
      category: 'Micro-Game',
      duration: '10-20 min',
      difficulty: 'Tactical',
      tagline: '10 handcrafted tactical puzzle rooms teaching Wind-Up Beams, Blunt Bowling, Ice/Lava Bridges & Bunker Shields.'
    },
    {
      slug: 'ziggurat',
      name: 'The Infinite Ziggurat',
      category: 'Micro-Game',
      duration: '20-40 min+',
      difficulty: 'Escalating',
      tagline: '12 themed compact wave floors with an optional Endless Mode after victory.'
    }
  ];

  const TOUCH_PRESETS = {
    melee: [
      { label: 'Inv', sub: 'i', key: 105 },
      { label: 'Swap', sub: 'K', key: 75 },
      { label: 'Evoke', sub: 'h', key: 104 }
    ],
    caster: [
      { label: 'Cast', sub: 'm', key: 109 },
      { label: 'Evoke', sub: 'h', key: 104 },
      { label: 'Buffs', sub: 'P', key: 80 }
    ],
    ranged: [
      { label: 'Fire', sub: 'f', key: 102 },
      { label: 'Inv', sub: 'i', key: 105 },
      { label: 'Evoke', sub: 'h', key: 104 }
    ]
  };

  const GAMEPLAY_CTRL_KEYS = new Set([
    'a', 'd', 'e', 'f', 'g', 'o', 'p', 'r', 's', 'x'
  ]);
  const GAMEPLAY_SINGLE_KEYS = new Set([
    'Tab', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
    'PageUp', 'PageDown', 'Home', 'End', 'Backspace', '/', "'", 'F10'
  ]);

  let sprintCatalog = DEFAULT_SPRINTS.slice();
  let activeSprint = '';
  let wasmModule = null;
  let runtimeReady = false;
  let sessionExited = false;
  let syncTimer = 0;
  let syncInFlight = false;
  let syncPendingAgain = false;
  let resizeTimer = 0;
  let maxRunDeps = 1;
  let deferredInstallPrompt = null;
  let currentInputMode = INPUT_MODE.KEYBOARD;

  const prefs = {
    vfx: true,
    depth25d: true,
    idle: true,
    minimap: false,
    touchMode: 'auto', // 'auto' | 'on' | 'off'
    touchPreset: 'melee' // 'melee' | 'caster' | 'ranged'
  };

  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (raw) {
      const p = JSON.parse(raw);
      if (typeof p.vfx === 'boolean') prefs.vfx = p.vfx;
      if (typeof p.depth25d === 'boolean') prefs.depth25d = p.depth25d;
      if (typeof p.idle === 'boolean') prefs.idle = p.idle;
      if (typeof p.minimap === 'boolean') prefs.minimap = p.minimap;
      if (p.touchMode === 'auto' || p.touchMode === 'on' || p.touchMode === 'off') {
        prefs.touchMode = p.touchMode;
      }
      if (p.touchPreset === 'melee' || p.touchPreset === 'caster' || p.touchPreset === 'ranged') {
        prefs.touchPreset = p.touchPreset;
      }
    }
  } catch (_) {
    // use defaults
  }

  function savePrefs() {
    try {
      window.localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
    } catch (_) {
      // ignore
    }
  }

  const els = {};

  function readSprintParam() {
    try {
      const params = new URLSearchParams(window.location.search || '');
      const raw = (params.get('sprint') || '').trim().toLowerCase();
      if (raw && SPRINT_SLUG_RE.test(raw)) return raw;
    } catch (_) {
      // ignore
    }
    return '';
  }

  function findSprintMeta(slug) {
    if (!slug) return null;
    for (let i = 0; i < sprintCatalog.length; i += 1) {
      if (sprintCatalog[i].slug === slug) return sprintCatalog[i];
    }
    return {
      slug: slug,
      name: slug,
      category: 'Sprint',
      duration: '15-30 min',
      difficulty: 'Custom',
      tagline: 'Custom CrawlBand Sprint mode.'
    };
  }

  function isAnyModalOpen() {
    return (
      (els.controlsModal && !els.controlsModal.classList.contains('hidden')) ||
      (els.modesModal && !els.modesModal.classList.contains('hidden')) ||
      (els.settingsModal && !els.settingsModal.classList.contains('hidden')) ||
      (els.savesModal && !els.savesModal.classList.contains('hidden')) ||
      (els.exitOverlay && !els.exitOverlay.classList.contains('hidden'))
    );
  }

  function focusCanvas() {
    if (els.canvas && !isAnyModalOpen()) {
      els.canvas.focus({ preventScroll: true });
    }
  }

  function setBootStatus(text, pct) {
    if (els.statusText && text !== undefined && text !== null) {
      els.statusText.textContent = text;
    }
    if (els.progress && typeof pct === 'number' && !Number.isNaN(pct)) {
      els.progress.value = Math.max(0, Math.min(100, Math.round(pct)));
    }
  }

  function hideBootOverlay() {
    if (els.bootOverlay) {
      els.bootOverlay.classList.add('hidden');
    }
  }

  function setSavePill(mode, text) {
    if (!els.savePill) return;
    els.savePill.classList.remove('is-saved', 'is-syncing');
    if (mode === 'saved') els.savePill.classList.add('is-saved');
    if (mode === 'syncing') els.savePill.classList.add('is-syncing');
    els.savePill.textContent = text;
  }

  function ensurePersistDirs(M) {
    try { M.FS.mkdir(PERSIST_ROOT); } catch (_) {}
    PERSIST_SUBDIRS.forEach((sub) => {
      try { M.FS.mkdir(PERSIST_ROOT + '/' + sub); } catch (_) {}
    });
  }

  function flushSavesNow(onDone) {
    if (!wasmModule || !wasmModule.FS) {
      if (onDone) onDone();
      return;
    }
    if (syncInFlight) {
      syncPendingAgain = true;
      if (onDone) onDone();
      return;
    }
    syncInFlight = true;
    setSavePill('syncing', 'Syncing...');
    try {
      wasmModule.FS.syncfs(false, (err) => {
        syncInFlight = false;
        if (err) {
          console.warn('CrawlBand IDBFS sync error:', err);
          setSavePill('', 'Save sync warning');
        } else {
          setSavePill('saved', 'Saved');
        }
        if (onDone) onDone();
        if (syncPendingAgain) {
          syncPendingAgain = false;
          flushSavesNow();
        }
      });
    } catch (e) {
      syncInFlight = false;
      console.warn('CrawlBand IDBFS sync exception:', e);
      if (onDone) onDone();
    }
  }

  function scheduleSaveSync() {
    window.clearTimeout(syncTimer);
    setSavePill('syncing', 'Saving...');
    syncTimer = window.setTimeout(() => flushSavesNow(), 200);
  }

  /* ------------------------------------------------------------------------
     WASM C Helper Bridges (safe-guarded for forward/backward compatibility)
     ------------------------------------------------------------------------ */

  function safeCcall(name, retType, argTypes, args) {
    if (!wasmModule || !runtimeReady || typeof wasmModule.ccall !== 'function') return null;
    try {
      return wasmModule.ccall(name, retType, argTypes, args);
    } catch (_) {
      return null;
    }
  }

  function sendGameKey(charCode) {
    if (!runtimeReady || !charCode) return;
    const res = safeCcall('crawlband_web_send_key', null, ['number'], [charCode]);
    if (res === null && els.canvas) {
      // Fallback synthetic keydown if helper unavailable
      const ch = String.fromCharCode(charCode);
      els.canvas.dispatchEvent(new KeyboardEvent('keydown', { key: ch, bubbles: true, cancelable: true }));
    }
  }

  function sendKeySequence(codes) {
    if (!Array.isArray(codes)) return;
    codes.forEach((code, idx) => {
      if (idx === 0) sendGameKey(code);
      else window.setTimeout(() => sendGameKey(code), idx * 45);
    });
  }

  function setInputMode(mode) {
    if (mode === currentInputMode) return;
    currentInputMode = mode;
    safeCcall('crawlband_web_set_input_mode', null, ['number'], [mode]);
  }

  function pushVisualSettingsToWasm() {
    safeCcall(
      'crawlband_web_set_vfx',
      null,
      ['number', 'number', 'number', 'number'],
      [prefs.vfx ? 1 : 0, prefs.depth25d ? 1 : 0, prefs.idle ? 1 : 0, prefs.minimap ? 1 : 0]
    );
  }

  function pushAudioSettingsToWasm() {
    const audioOn = window.CrawlBandAudio ? window.CrawlBandAudio.isEnabled() : false;
    const audioVol = window.CrawlBandAudio ? window.CrawlBandAudio.getVolume() : 35;
    safeCcall('crawlband_web_set_audio', null, ['number', 'number'], [audioOn ? 1 : 0, audioVol]);
  }

  function isTouchHudActive() {
    if (prefs.touchMode === 'on') return true;
    if (prefs.touchMode === 'off') return false;
    const coarse = window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
    return coarse || window.innerWidth <= 820;
  }

  function updateTouchHudVisibility() {
    const active = isTouchHudActive();
    if (els.touchHud) {
      els.touchHud.classList.toggle('hidden', !active);
    }
    const compact = active || window.innerWidth <= 820;
    safeCcall('crawlband_web_set_compact', null, ['number'], [compact ? 1 : 0]);
    if (active) setInputMode(INPUT_MODE.TOUCH);
  }

  function updateTileModeLabel() {
    if (!els.tilesLabel || !wasmModule || !runtimeReady) return;
    const mode = safeCcall('crawlband_web_get_tile_mode', 'number', [], []);
    if (mode !== null) {
      els.tilesLabel.textContent = mode ? 'Tiles (ON)' : 'ASCII (ON)';
    }
  }

  function syncCanvasSize() {
    if (!els.stage || !wasmModule || !runtimeReady) return;
    const rect = els.stage.getBoundingClientRect();
    const cssW = Math.max(320, Math.floor(rect.width));
    const cssH = Math.max(240, Math.floor(rect.height));
    const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
    safeCcall('crawlband_web_resize', null, ['number', 'number', 'number'], [cssW, cssH, dpr]);
    updateTouchHudVisibility();
  }

  function scheduleResize() {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(syncCanvasSize, 80);
  }

  function toggleTilesMode() {
    if (!wasmModule || !runtimeReady) return;
    const ok = safeCcall('crawlband_web_toggle_tiles', null, [], []);
    if (ok !== null) {
      updateTileModeLabel();
      if (window.CrawlBandAnalytics) {
        const mode = safeCcall('crawlband_web_get_tile_mode', 'number', [], []);
        window.CrawlBandAnalytics.track('toggle_tiles', mode ? 'tiles' : 'ascii');
      }
    } else if (els.canvas) {
      els.canvas.dispatchEvent(new KeyboardEvent('keydown', {
        key: 'F10', code: 'F10', keyCode: 121, which: 121, bubbles: true, cancelable: true
      }));
    }
    focusCanvas();
  }

  /* ------------------------------------------------------------------------
     Offline PWA Service Worker + Install Prompt
     ------------------------------------------------------------------------ */

  function initPwa() {
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js', { scope: '/' })
        .then((reg) => {
          const markReady = () => {
            if (els.offlinePill && (!els.btnInstall || els.btnInstall.classList.contains('hidden'))) {
              els.offlinePill.classList.remove('hidden');
            }
          };
          if (reg.active) markReady();
          reg.addEventListener('updatefound', () => {
            const w = reg.installing;
            if (!w) return;
            w.addEventListener('statechange', () => {
              if (w.state === 'activated') markReady();
            });
          });
        })
        .catch(() => {
          // Non-HTTPS or restricted preview origin
        });
    }

    window.addEventListener('beforeinstallprompt', (evt) => {
      evt.preventDefault();
      deferredInstallPrompt = evt;
      if (els.btnInstall) els.btnInstall.classList.remove('hidden');
      if (els.offlinePill) els.offlinePill.classList.add('hidden');
    });

    window.addEventListener('appinstalled', () => {
      deferredInstallPrompt = null;
      if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('pwa_install', 'accepted');
      if (els.btnInstall) els.btnInstall.classList.add('hidden');
      if (els.offlinePill) {
        els.offlinePill.textContent = 'Installed Offline';
        els.offlinePill.classList.remove('hidden');
      }
    });

    if (els.btnInstall) {
      els.btnInstall.addEventListener('click', async () => {
        if (!deferredInstallPrompt) return;
        try {
          deferredInstallPrompt.prompt();
          await deferredInstallPrompt.userChoice;
        } catch (_) {
          // ignore
        }
        deferredInstallPrompt = null;
        els.btnInstall.classList.add('hidden');
        focusCanvas();
      });
    }
  }

  /* ------------------------------------------------------------------------
     Visual & Audio Settings Modal
     ------------------------------------------------------------------------ */

  function isJuiceOn() {
    return Boolean(prefs.vfx || prefs.depth25d || prefs.idle);
  }

  function setMasterJuice(on) {
    const val = Boolean(on);
    prefs.vfx = val;
    prefs.depth25d = val;
    prefs.idle = val;
    savePrefs();
    syncSettingsUi();
    pushVisualSettingsToWasm();
  }

  function syncSettingsUi() {
    const audioOn = window.CrawlBandAudio ? window.CrawlBandAudio.isEnabled() : false;
    const audioVol = window.CrawlBandAudio ? window.CrawlBandAudio.getVolume() : 35;
    const juiceOn = isJuiceOn();

    if (els.btnAudio) els.btnAudio.classList.toggle('is-on', audioOn);
    if (els.btnAudioLabel) els.btnAudioLabel.textContent = audioOn ? 'SFX: ON' : 'SFX: OFF';

    if (els.btnJuice) els.btnJuice.classList.toggle('is-on', juiceOn);
    if (els.btnJuiceLabel) els.btnJuiceLabel.textContent = juiceOn ? 'Juice: ON' : 'Juice: OFF';

    if (els.setAudioToggle) {
      els.setAudioToggle.textContent = audioOn ? 'ON' : 'OFF';
      els.setAudioToggle.classList.toggle('is-on', audioOn);
    }
    if (els.setAudioVol) els.setAudioVol.value = String(audioVol);
    if (els.setAudioVolVal) els.setAudioVolVal.textContent = audioVol + '%';

    const pairs = [
      [els.setVfxToggle, prefs.vfx],
      [els.setDepthToggle, prefs.depth25d],
      [els.setIdleToggle, prefs.idle],
      [els.setMinimapToggle, prefs.minimap]
    ];
    pairs.forEach(([btn, val]) => {
      if (!btn) return;
      btn.textContent = val ? 'ON' : 'OFF';
      btn.classList.toggle('is-on', val);
    });

    if (els.setTouchMode) els.setTouchMode.value = prefs.touchMode;
    if (els.setTouchPreset) els.setTouchPreset.value = prefs.touchPreset;
    applyTouchPreset();
  }

  function applyTouchPreset() {
    const preset = TOUCH_PRESETS[prefs.touchPreset] || TOUCH_PRESETS.melee;
    preset.forEach((item, idx) => {
      const btn = document.getElementById('tq-btn-' + idx);
      if (!btn) return;
      btn.setAttribute('data-key', String(item.key));
      btn.innerHTML = '';
      const s1 = document.createElement('span');
      s1.textContent = item.label;
      const s2 = document.createElement('span');
      s2.className = 'touch-btn-sub';
      s2.textContent = item.sub;
      btn.appendChild(s1);
      btn.appendChild(s2);
    });
  }

  function initSettingsUi() {
    const toggleAudio = () => {
      if (!window.CrawlBandAudio) return;
      const next = !window.CrawlBandAudio.isEnabled();
      window.CrawlBandAudio.setEnabled(next);
      syncSettingsUi();
      pushAudioSettingsToWasm();
      if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('toggle_audio', next ? 'on' : 'off');
      if (next) window.CrawlBandAudio.testSfx();
      focusCanvas();
    };

    if (els.btnAudio) els.btnAudio.addEventListener('click', toggleAudio);
    if (els.btnJuice) {
      els.btnJuice.addEventListener('click', () => {
        const next = !isJuiceOn();
        setMasterJuice(next);
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('toggle_juice', next ? 'on' : 'off');
        focusCanvas();
      });
    }
    if (els.setAudioToggle) els.setAudioToggle.addEventListener('click', toggleAudio);
    if (els.setAudioTest) {
      els.setAudioTest.addEventListener('click', () => {
        if (window.CrawlBandAudio) window.CrawlBandAudio.testSfx();
      });
    }
    if (els.setAudioVol) {
      els.setAudioVol.addEventListener('input', () => {
        const vol = Number(els.setAudioVol.value);
        if (window.CrawlBandAudio) window.CrawlBandAudio.setVolume(vol);
        if (els.setAudioVolVal) els.setAudioVolVal.textContent = vol + '%';
        pushAudioSettingsToWasm();
      });
    }

    function bindBool(btn, key) {
      if (!btn) return;
      btn.addEventListener('click', () => {
        prefs[key] = !prefs[key];
        savePrefs();
        syncSettingsUi();
        pushVisualSettingsToWasm();
      });
    }
    bindBool(els.setVfxToggle, 'vfx');
    bindBool(els.setDepthToggle, 'depth25d');
    bindBool(els.setIdleToggle, 'idle');
    bindBool(els.setMinimapToggle, 'minimap');

    if (els.setTouchMode) {
      els.setTouchMode.addEventListener('change', () => {
        prefs.touchMode = els.setTouchMode.value;
        savePrefs();
        updateTouchHudVisibility();
      });
    }
    if (els.setTouchPreset) {
      els.setTouchPreset.addEventListener('change', () => {
        prefs.touchPreset = els.setTouchPreset.value;
        savePrefs();
        applyTouchPreset();
      });
    }

    if (els.setTilesToggle) {
      els.setTilesToggle.addEventListener('click', toggleTilesMode);
    }

    if (els.setOpenIngameOptions) {
      els.setOpenIngameOptions.addEventListener('click', () => {
        if (els.settingsModal) els.settingsModal.classList.add('hidden');
        focusCanvas();
        sendKeySequence([61]); // '=' opens CrawlBand Options / Birth Rules
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('open_ingame_options', 'settings_modal');
      });
    }

    window.addEventListener('crawlband:audiochange', syncSettingsUi);
    syncSettingsUi();
  }

  /* ------------------------------------------------------------------------
     Mobile & Tablet Touch Controls + Pinch-to-Zoom
     ------------------------------------------------------------------------ */

  function initTouchHud() {
    if (!els.touchHud) return;

    // Hold-to-repeat on 8-way compass buttons
    let repeatDelay = 0;
    let repeatInterval = 0;

    function stopRepeat() {
      window.clearTimeout(repeatDelay);
      window.clearInterval(repeatInterval);
    }

    function triggerTouchBtn(btn) {
      setInputMode(INPUT_MODE.TOUCH);
      const seqAttr = btn.getAttribute('data-keys');
      if (seqAttr) {
        const codes = seqAttr.split(',').map((s) => Number(s.trim())).filter(Boolean);
        sendKeySequence(codes);
        return;
      }
      const keyAttr = btn.getAttribute('data-key');
      if (keyAttr) {
        sendGameKey(Number(keyAttr));
      }
    }

    els.touchHud.querySelectorAll('.touch-btn-compass').forEach((btn) => {
      btn.addEventListener('pointerdown', (evt) => {
        evt.preventDefault();
        stopRepeat();
        triggerTouchBtn(btn);
        repeatDelay = window.setTimeout(() => {
          repeatInterval = window.setInterval(() => triggerTouchBtn(btn), 95);
        }, 230);
      });
      ['pointerup', 'pointercancel', 'pointerleave'].forEach((ev) => {
        btn.addEventListener(ev, stopRepeat);
      });
    });

    els.touchHud.addEventListener('click', (evt) => {
      const btn = evt.target.closest('button');
      if (!btn || btn.classList.contains('touch-btn-compass')) return;
      if (btn.id === 'btn-touch-more') {
        const open = !els.touchDrawer.classList.toggle('hidden');
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        return;
      }
      triggerTouchBtn(btn);
    });

    // Two-finger pinch-to-zoom on #canvas forwarding to SDL2 Ctrl+Wheel zoom
    if (els.canvas) {
      let lastPinchDist = 0;
      els.canvas.addEventListener('touchstart', (evt) => {
        if (evt.touches.length === 2) {
          const dx = evt.touches[0].clientX - evt.touches[1].clientX;
          const dy = evt.touches[0].clientY - evt.touches[1].clientY;
          lastPinchDist = Math.hypot(dx, dy);
        }
      }, { passive: true });

      els.canvas.addEventListener('touchmove', (evt) => {
        if (evt.touches.length === 2 && lastPinchDist > 0) {
          evt.preventDefault();
          const dx = evt.touches[0].clientX - evt.touches[1].clientX;
          const dy = evt.touches[0].clientY - evt.touches[1].clientY;
          const dist = Math.hypot(dx, dy);
          const delta = dist - lastPinchDist;
          if (Math.abs(delta) >= 24) {
            lastPinchDist = dist;
            els.canvas.dispatchEvent(new WheelEvent('wheel', {
              deltaY: delta > 0 ? -120 : 120,
              ctrlKey: true,
              bubbles: true,
              cancelable: true
            }));
          }
        }
      }, { passive: false });

      els.canvas.addEventListener('touchend', (evt) => {
        if (evt.touches.length < 2) lastPinchDist = 0;
      }, { passive: true });
    }
  }

  /* ------------------------------------------------------------------------
     Browser Gamepad Poller (navigator.getGamepads -> native bindings parity)
     ------------------------------------------------------------------------ */

  function initGamepadPoller() {
    if (typeof navigator.getGamepads !== 'function') return;

    const prevButtons = new Array(20).fill(false);
    let lastDir = 0;
    let nextDirAt = 0;
    let targetModeActive = false;
    let nextTargetAt = 0;

    function dirFromAxes(ax, ay, dpadUp, dpadDown, dpadLeft, dpadRight) {
      let dx = 0;
      let dy = 0;
      if (dpadLeft) dx = -1;
      else if (dpadRight) dx = 1;
      else if (ax < -0.38) dx = -1;
      else if (ax > 0.38) dx = 1;

      if (dpadUp) dy = -1;
      else if (dpadDown) dy = 1;
      else if (ay < -0.38) dy = -1;
      else if (ay > 0.38) dy = 1;

      if (dx === 0 && dy === 0) return 0;
      const grid = [
        [55, 56, 57], // 7 8 9
        [52, 53, 54], // 4 5 6
        [49, 50, 51]  // 1 2 3
      ];
      return grid[dy + 1][dx + 1];
    }

    function poll() {
      window.requestAnimationFrame(poll);
      if (!runtimeReady || isAnyModalOpen()) return;
      const pads = navigator.getGamepads();
      if (!pads) return;

      let gp = null;
      for (let i = 0; i < pads.length; i += 1) {
        if (pads[i] && pads[i].connected) {
          gp = pads[i];
          break;
        }
      }
      if (!gp) return;

      const now = performance.now();
      const b = (idx) => Boolean(gp.buttons[idx] && gp.buttons[idx].pressed);
      const lb = b(4);
      const rb = b(5);

      // 8-way movement (D-Pad / Left Stick)
      const dir = dirFromAxes(gp.axes[0] || 0, gp.axes[1] || 0, b(12), b(13), b(14), b(15));
      if (dir !== 0) {
        setInputMode(INPUT_MODE.GAMEPAD);
        if (dir !== lastDir) {
          lastDir = dir;
          nextDirAt = now + 220;
          if (lb) sendKeySequence([46, dir]); // '.' + dir = Run
          else sendGameKey(dir);
        } else if (now >= nextDirAt) {
          nextDirAt = now + 95;
          sendGameKey(dir);
        }
      } else {
        lastDir = 0;
      }

      // Right stick targeting ('*' then directional cursor)
      const rdir = dirFromAxes(gp.axes[2] || 0, gp.axes[3] || 0, false, false, false, false);
      if (rdir !== 0 && now >= nextTargetAt) {
        setInputMode(INPUT_MODE.GAMEPAD);
        if (!targetModeActive) {
          targetModeActive = true;
          sendKeySequence([42, rdir]); // '*' + dir
        } else {
          sendGameKey(rdir);
        }
        nextTargetAt = now + 130;
      } else if (rdir === 0) {
        targetModeActive = false;
      }

      // Edge-triggered face / shoulder / menu buttons
      for (let i = 0; i < Math.min(gp.buttons.length, prevButtons.length); i += 1) {
        const down = b(i);
        const justPressed = down && !prevButtons[i];
        prevButtons[i] = down;
        if (!justPressed) continue;

        setInputMode(INPUT_MODE.GAMEPAD);
        if (i === 0) { // A
          if (rb) sendGameKey(105); // 'i' Inventory
          else sendGameKey(13);     // Enter / Confirm
        } else if (i === 1) { // B
          if (rb) sendGameKey(75);  // 'K' Dualswap
          else sendGameKey(27);     // Esc
        } else if (i === 2) { // X
          if (rb) sendGameKey(124);           // '|' World Atlas
          else if (lb) sendKeySequence([82, 38]); // 'R&' Smart Rest
          else sendGameKey(15);               // '^O' Auto-Explore
        } else if (i === 3) { // Y
          if (rb) sendGameKey(6);   // '^F' Global Stash Search
          else sendGameKey(104);    // 'h' Unified Evoke
        } else if (i === 8) { // Back / View
          toggleTilesMode();
        } else if (i === 9) { // Start / Menu
          sendGameKey(67); // 'C' Character Sheet
        }
      }
    }

    window.requestAnimationFrame(poll);
  }

  /* ------------------------------------------------------------------------
     Export / Import Saves Modal (/persist/save)
     ------------------------------------------------------------------------ */

  function sanitizeSaveName(rawName) {
    const base = String(rawName || 'save')
      .replace(/^.*[\\/]/, '')
      .replace(/[^A-Za-z0-9._-]/g, '_')
      .slice(0, 64);
    return base || 'crawlband.sav';
  }

  function formatBytes(n) {
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KiB';
    return (n / (1024 * 1024)).toFixed(2) + ' MiB';
  }

  function downloadSaveFile(name) {
    if (!wasmModule || !wasmModule.FS) return;
    const path = PERSIST_ROOT + '/save/' + name;
    try {
      const bytes = wasmModule.FS.readFile(path);
      const blob = new Blob([bytes], { type: 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('save_export', activeSprint || 'standard');
    } catch (e) {
      if (els.saveImportStatus) {
        els.saveImportStatus.textContent = 'Export failed: ' + e.message;
      }
    }
  }

  function parseSaveTag(name) {
    const m = String(name || '').match(/(?:^|\.)sprint_([a-z0-9_-]+)/i);
    if (m) {
      const slug = m[1].toLowerCase();
      const meta = findSprintMeta(slug);
      return {
        cls: 'badge badge-violet',
        label: 'Sprint: ' + (meta ? meta.name : slug)
      };
    }
    return { cls: 'badge badge-emerald', label: 'Standard Save' };
  }

  function refreshSavesList() {
    if (!els.savesList) return;
    els.savesList.innerHTML = '';
    if (!wasmModule || !wasmModule.FS) {
      const p = document.createElement('div');
      p.className = 'entry-sub';
      p.textContent = 'Game runtime is still loading...';
      els.savesList.appendChild(p);
      return;
    }

    let names = [];
    try {
      ensurePersistDirs(wasmModule);
      names = wasmModule.FS.readdir(PERSIST_ROOT + '/save')
        .filter((n) => n !== '.' && n !== '..')
        .sort();
    } catch (_) {
      names = [];
    }

    if (names.length === 0) {
      const empty = document.createElement('div');
      empty.className = 'entry-sub';
      empty.textContent = 'No saved characters found yet. Start a character and press Ctrl+S (or Ctrl+X) to save!';
      els.savesList.appendChild(empty);
      refreshDumpsList();
      return;
    }

    names.forEach((name) => {
      const path = PERSIST_ROOT + '/save/' + name;
      let size = 0;
      try {
        const st = wasmModule.FS.stat(path);
        if (wasmModule.FS.isDir(st.mode)) return;
        size = st.size || 0;
      } catch (_) {
        return;
      }

      const row = document.createElement('div');
      row.className = 'save-row';

      const meta = document.createElement('div');
      meta.className = 'save-row-meta';
      const title = document.createElement('strong');
      title.textContent = name;
      const tag = parseSaveTag(name);
      const badge = document.createElement('span');
      badge.className = tag.cls;
      badge.textContent = tag.label;
      const sz = document.createElement('span');
      sz.className = 'save-row-size';
      sz.textContent = formatBytes(size);
      meta.appendChild(title);
      meta.appendChild(badge);
      meta.appendChild(sz);

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn btn-secondary btn-sm';
      btn.textContent = 'Download Backup';
      btn.addEventListener('click', () => downloadSaveFile(name));

      row.appendChild(meta);
      row.appendChild(btn);
      els.savesList.appendChild(row);
    });
    refreshDumpsList();
  }

  function listUserDumps() {
    if (!wasmModule || !wasmModule.FS) return [];
    const userDir = PERSIST_ROOT + '/user';
    const dumps = [];
    try {
      const names = wasmModule.FS.readdir(userDir).filter((n) => n.endsWith('.txt'));
      names.forEach((name) => {
        try {
          const st = wasmModule.FS.stat(userDir + '/' + name);
          if (wasmModule.FS.isFile(st.mode)) {
            dumps.push({
              name,
              path: userDir + '/' + name,
              size: st.size || 0,
              mtime: st.mtime ? Number(st.mtime) : 0,
            });
          }
        } catch (_) {
          // skip unreadable entry
        }
      });
    } catch (_) {
      return [];
    }
    dumps.sort((a, b) => (b.mtime - a.mtime) || a.name.localeCompare(b.name));
    return dumps;
  }

  function readDumpText(dumpPath) {
    if (!wasmModule || !wasmModule.FS) return '';
    try {
      return wasmModule.FS.readFile(dumpPath, { encoding: 'utf8' });
    } catch (_) {
      return '';
    }
  }

  function openDumpInMorgueViewer(dumpEntry) {
    const text = readDumpText(dumpEntry.path);
    if (!text) return;
    try {
      window.sessionStorage.setItem('crawlband_pending_morgue_v1', text.slice(0, 131072));
    } catch (_) {
      // ignore storage failure
    }
    if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('morgue_view', 'crawlband_play');
    window.open('morgues.html#local', '_blank', 'noopener');
  }

  function downloadDumpFile(dumpEntry) {
    const text = readDumpText(dumpEntry.path);
    if (!text) return;
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = dumpEntry.name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('save_export', 'dump');
  }

  function refreshDumpsList() {
    if (!els.dumpsList) return;
    els.dumpsList.innerHTML = '';
    const dumps = listUserDumps();
    if (!dumps.length) {
      const note = document.createElement('div');
      note.className = 'entry-sub';
      note.textContent = 'No .txt character dumps in /persist/user/ yet. Press C then f in-game to save one.';
      els.dumpsList.appendChild(note);
      return;
    }
    dumps.slice(0, 8).forEach((d) => {
      const row = document.createElement('div');
      row.className = 'save-row';
      const meta = document.createElement('div');
      meta.className = 'save-row-meta';
      const strong = document.createElement('strong');
      strong.textContent = d.name;
      const sz = document.createElement('span');
      sz.className = 'save-row-size';
      sz.textContent = formatBytes(d.size);
      meta.appendChild(strong);
      meta.appendChild(sz);

      const actions = document.createElement('div');
      actions.className = 'morgue-actions-row';
      const btnView = document.createElement('button');
      btnView.type = 'button';
      btnView.className = 'btn btn-secondary btn-sm';
      btnView.textContent = 'Inspect';
      btnView.addEventListener('click', () => openDumpInMorgueViewer(d));
      const btnDl = document.createElement('button');
      btnDl.type = 'button';
      btnDl.className = 'btn btn-quiet btn-sm';
      btnDl.textContent = '.txt';
      btnDl.addEventListener('click', () => downloadDumpFile(d));
      actions.appendChild(btnView);
      actions.appendChild(btnDl);

      row.appendChild(meta);
      row.appendChild(actions);
      els.dumpsList.appendChild(row);
    });
  }

  function handleSaveImport(file) {
    if (!file || !wasmModule || !wasmModule.FS) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        ensurePersistDirs(wasmModule);
        const safeName = sanitizeSaveName(file.name);
        const data = new Uint8Array(reader.result);
        wasmModule.FS.writeFile(PERSIST_ROOT + '/save/' + safeName, data);
        flushSavesNow(() => {
          if (els.saveImportStatus) {
            els.saveImportStatus.textContent =
              'Imported "' + safeName + '" (' + formatBytes(data.length) + ') into /persist/save/ and synced to IndexedDB.';
          }
          refreshSavesList();
        });
      } catch (e) {
        if (els.saveImportStatus) {
          els.saveImportStatus.textContent = 'Import failed: ' + e.message;
        }
      }
    };
    reader.readAsArrayBuffer(file);
  }

  /* ------------------------------------------------------------------------
     Mode & Sprint Switcher Modal (#modes-modal)
     ------------------------------------------------------------------------ */

  function applyActiveModeChrome() {
    const meta = findSprintMeta(activeSprint);
    if (els.modePill) {
      els.modePill.textContent = meta ? ('Sprint: ' + meta.name) : 'Standard';
    }
    if (meta) {
      document.title = meta.name + ' — Play CrawlBand in Browser';
      if (els.bootBadge) els.bootBadge.textContent = meta.category + ' • ' + meta.duration;
      if (els.bootTitle) els.bootTitle.textContent = 'Booting ' + meta.name + '...';
      if (els.bootDesc) {
        const rawDesc = String(meta.tagline || meta.description || '').trim();
        const punctuated = rawDesc && !/[.!?]$/.test(rawDesc) ? (rawDesc + '.') : rawDesc;
        els.bootDesc.textContent =
          (punctuated ? punctuated + ' ' : '') +
          'Runs in isolated browser save slot sprint_' + meta.slug + '.';
      }
    }
  }

  function navigateToMode(slug) {
    if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('sprint_select', slug || 'standard');
    const target = slug ? ('play.html?sprint=' + encodeURIComponent(slug)) : 'play.html';
    flushSavesNow(() => {
      window.location.href = target;
    });
  }

  function renderModeSwitcher() {
    if (!els.modeSwitcherGrid) return;
    els.modeSwitcherGrid.innerHTML = '';

    const options = [
      {
        slug: '',
        name: 'Standard CrawlBand',
        category: 'Full Campaign',
        duration: 'Multi-session',
        difficulty: '74 Races x 52 Classes',
        tagline: 'The complete 7-town, 43-dungeon FrogComposband + DCSS sandbox campaign.'
      }
    ].concat(sprintCatalog);

    options.forEach((opt) => {
      const isActive = opt.slug === activeSprint;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'mode-option' + (isActive ? ' is-active' : '');

      const head = document.createElement('div');
      head.className = 'mode-option-head';
      const nameEl = document.createElement('span');
      nameEl.className = 'mode-option-name';
      nameEl.textContent = opt.name;
      const statusBadge = document.createElement('span');
      statusBadge.className = 'badge ' + (isActive ? 'badge-gold' : (opt.slug ? 'badge-violet' : 'badge-cyan'));
      statusBadge.textContent = isActive ? 'ACTIVE' : (opt.category || 'Sprint');
      head.appendChild(nameEl);
      head.appendChild(statusBadge);

      const desc = document.createElement('p');
      desc.className = 'mode-option-desc';
      desc.textContent = opt.tagline || opt.description || '';

      const metaRow = document.createElement('div');
      metaRow.className = 'mode-option-meta';
      if (opt.duration) {
        const d = document.createElement('span');
        d.className = 'stat-chip';
        d.textContent = opt.duration;
        metaRow.appendChild(d);
      }
      if (opt.difficulty) {
        const diff = document.createElement('span');
        diff.className = 'stat-chip';
        diff.textContent = opt.difficulty;
        metaRow.appendChild(diff);
      }
      if (opt.slug) {
        const slot = document.createElement('span');
        slot.className = 'stat-chip';
        slot.textContent = 'save: sprint_' + opt.slug;
        metaRow.appendChild(slot);
      }

      btn.appendChild(head);
      btn.appendChild(desc);
      btn.appendChild(metaRow);

      btn.addEventListener('click', () => {
        if (isActive) {
          if (els.modesModal) els.modesModal.classList.add('hidden');
          focusCanvas();
          return;
        }
        navigateToMode(opt.slug);
      });

      els.modeSwitcherGrid.appendChild(btn);
    });
  }

  async function hydrateSprintCatalog() {
    try {
      const res = await fetch('data/sprints.json?v=' + ASSET_VER);
      if (!res.ok) return;
      const data = await res.json();
      const list = Array.isArray(data) ? data : (Array.isArray(data.sprints) ? data.sprints : null);
      if (list && list.length > 0) {
        sprintCatalog = list.map((s) => ({
          slug: s.slug || s.id || '',
          name: s.name || s.title || s.slug || '',
          category: s.category || s.kind || 'Sprint',
          duration: s.duration || s.est_time || '15-30 min',
          difficulty: s.difficulty || s.badge || '',
          tagline: s.tagline || s.desc || s.description || ''
        })).filter((s) => s.slug);
        applyActiveModeChrome();
        renderModeSwitcher();
      }
    } catch (_) {
      // Built-in DEFAULT_SPRINTS covers all 8 modes gracefully
    }
  }

  /* ------------------------------------------------------------------------
     Global C -> JS Callbacks
     ------------------------------------------------------------------------ */

  window.crawlbandOnReady = function () {
    runtimeReady = true;
    window._crawlbandWebAudioReady = true;
    hideBootOverlay();
    pushVisualSettingsToWasm();
    pushAudioSettingsToWasm();
    syncCanvasSize();
    window.setTimeout(syncCanvasSize, 250);
    updateTileModeLabel();
    focusCanvas();
    if (window.CrawlBandAnalytics) {
      window.CrawlBandAnalytics.track('game_boot', activeSprint || 'standard', Math.round(performance.now() - bootStartMs));
    }
  };

  window.crawlbandSyncSaves = function () {
    scheduleSaveSync();
  };

  window.crawlbandSetJuice = function (on) {
    if (!runtimeReady) return;
    const val = Boolean(on);
    prefs.vfx = val;
    prefs.depth25d = val;
    prefs.idle = val;
    savePrefs();
    syncSettingsUi();
  };

  window.crawlbandOnExit = function (code, msg) {
    sessionExited = true;
    hideBootOverlay();
    flushSavesNow(() => {
      if (els.exitTitle) {
        els.exitTitle.textContent = code === 0
          ? 'Save Synced to Browser Storage'
          : 'Session Ended (Code ' + code + ')';
      }
      if (els.exitMsg) {
        els.exitMsg.textContent = msg
          ? String(msg)
          : 'Your character and layout preferences have been flushed safely to browser IndexedDB storage.';
      }
      if (els.exitOverlay) {
        els.exitOverlay.classList.remove('hidden');
      }
    });
  };

  /* ------------------------------------------------------------------------
     Keyboard Interception & Modal Wiring
     ------------------------------------------------------------------------ */

  function initKeyGuards() {
    window.addEventListener('keydown', (evt) => {
      if (evt.key === 'Escape') {
        const modals = [els.settingsModal, els.modesModal, els.controlsModal, els.savesModal];
        for (let i = 0; i < modals.length; i += 1) {
          if (modals[i] && !modals[i].classList.contains('hidden')) {
            modals[i].classList.add('hidden');
            focusCanvas();
            return;
          }
        }
      }

      if (isAnyModalOpen()) return;

      setInputMode(INPUT_MODE.KEYBOARD);

      if (evt.key === 'F11' || evt.key === 'F12') return;
      if (evt.ctrlKey && evt.shiftKey && evt.key.toLowerCase() === 'i') return;

      const onCanvas = document.activeElement === els.canvas || document.activeElement === document.body;
      if (!onCanvas) return;

      // Alt+M toggles Explored Level Minimap
      if (evt.altKey && !evt.ctrlKey && !evt.metaKey && evt.key.toLowerCase() === 'm') {
        evt.preventDefault();
        prefs.minimap = !prefs.minimap;
        savePrefs();
        syncSettingsUi();
        pushVisualSettingsToWasm();
        return;
      }

      // Alt+J toggles Master Visual Juice (VFX + HD-2D Walls + Idle Motion + Vignette)
      if (evt.altKey && !evt.ctrlKey && !evt.metaKey && evt.key.toLowerCase() === 'j') {
        evt.preventDefault();
        evt.stopImmediatePropagation();
        setMasterJuice(!isJuiceOn());
        return;
      }

      if (evt.ctrlKey && !evt.metaKey && !evt.altKey) {
        if (GAMEPLAY_CTRL_KEYS.has(evt.key.toLowerCase())) {
          evt.preventDefault();
        }
        return;
      }

      if (!evt.ctrlKey && !evt.metaKey && !evt.altKey && GAMEPLAY_SINGLE_KEYS.has(evt.key)) {
        evt.preventDefault();
        if (evt.key === 'F10') {
          evt.stopImmediatePropagation();
          toggleTilesMode();
        }
      }
    }, { capture: true });
  }

  function wireModal(triggerBtn, modalEl, closeBtn, onOpen) {
    if (!modalEl) return;
    if (triggerBtn) {
      triggerBtn.addEventListener('click', () => {
        if (onOpen) onOpen();
        modalEl.classList.remove('hidden');
      });
    }
    if (closeBtn) {
      closeBtn.addEventListener('click', () => {
        modalEl.classList.add('hidden');
        focusCanvas();
      });
    }
    modalEl.addEventListener('click', (e) => {
      if (e.target === modalEl) {
        modalEl.classList.add('hidden');
        focusCanvas();
      }
    });
  }

  function initHudControls() {
    if (els.canvas) {
      els.canvas.addEventListener('mousedown', () => focusCanvas());
      els.canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    }

    if (els.btnTiles) els.btnTiles.addEventListener('click', toggleTilesMode);

    if (els.btnFullscreen) {
      els.btnFullscreen.addEventListener('click', () => {
        if (!document.fullscreenElement) {
          if (els.stage && els.stage.requestFullscreen) {
            els.stage.requestFullscreen().catch(() => {});
          }
        } else if (document.exitFullscreen) {
          document.exitFullscreen().catch(() => {});
        }
        focusCanvas();
      });
      document.addEventListener('fullscreenchange', () => {
        scheduleResize();
        focusCanvas();
      });
    }

    wireModal(els.btnSettings, els.settingsModal, els.settingsClose, syncSettingsUi);
    wireModal(els.btnModes, els.modesModal, els.modesClose, renderModeSwitcher);
    wireModal(els.btnControls, els.controlsModal, els.controlsClose);
    wireModal(els.btnSaves, els.savesModal, els.savesClose, refreshSavesList);

    if (els.btnExitOpenSaves && els.savesModal) {
      els.btnExitOpenSaves.addEventListener('click', () => {
        refreshSavesList();
        els.savesModal.classList.remove('hidden');
      });
    }

    if (els.saveImportInput) {
      els.saveImportInput.addEventListener('change', () => {
        const f = els.saveImportInput.files && els.saveImportInput.files[0];
        if (f) handleSaveImport(f);
        els.saveImportInput.value = '';
      });
    }

    const doRestart = () => {
      flushSavesNow(() => window.location.reload());
    };
    if (els.btnRestart) els.btnRestart.addEventListener('click', doRestart);
    if (els.btnExitPlayAgain) els.btnExitPlayAgain.addEventListener('click', doRestart);

    window.addEventListener('resize', scheduleResize);
    if (typeof ResizeObserver === 'function' && els.stage) {
      const ro = new ResizeObserver(scheduleResize);
      ro.observe(els.stage);
    }
    window.addEventListener('beforeunload', () => {
      if (runtimeReady && !sessionExited) {
        flushSavesNow();
      }
    });
  }

  /* ------------------------------------------------------------------------
     WASM Module Bootstrap
     ------------------------------------------------------------------------ */

  async function bootWasm() {
    if (typeof window.createCrawlBandModule !== 'function') {
      setBootStatus('WebAssembly bundle (/wasm/crawlband.js) not loaded yet. Please refresh or download the desktop build.', 0);
      return;
    }

    setBootStatus('Downloading CrawlBand WASM engine & CC0 tile pack...', 12);

    const launchArgs = activeSprint
      ? ['-msdl2', '-S', activeSprint, '-u', 'sprint_' + activeSprint]
      : ['-msdl2'];

    try {
      const mod = await window.createCrawlBandModule({
        canvas: els.canvas,
        arguments: launchArgs,
        locateFile(path) {
          return '/wasm/' + path + '?v=' + ASSET_VER;
        },
        preRun: [
          function (M) {
            wasmModule = M;
            M.addRunDependency('idbfs-sync');
            try {
              try { M.FS.mkdir(PERSIST_ROOT); } catch (_) {}
              M.FS.mount(M.IDBFS, {}, PERSIST_ROOT);
              M.FS.syncfs(true, (err) => {
                ensurePersistDirs(M);
                if (err) console.warn('IDBFS initial load warning:', err);
                M.removeRunDependency('idbfs-sync');
              });
            } catch (e) {
              console.warn('IDBFS unavailable, using ephemeral memory FS:', e);
              ensurePersistDirs(M);
              M.removeRunDependency('idbfs-sync');
            }
          }
        ],
        setStatus(text) {
          if (!text) {
            setBootStatus('Starting SDL2 5-pane workstation...', 100);
            return;
          }
          const match = text.match(/([^(]+)\((\d+(?:\.\d+)?)\/(\d+)\)/);
          if (match) {
            const label = match[1].trim();
            const cur = Number(match[2]);
            const tot = Number(match[3]);
            const pct = tot > 0 ? (cur / tot) * 100 : 50;
            setBootStatus(label + ' (' + Math.round(pct) + '%)', pct);
          } else {
            setBootStatus(text);
          }
        },
        monitorRunDependencies(left) {
          maxRunDeps = Math.max(maxRunDeps, left);
          if (left > 0) {
            const pct = ((maxRunDeps - left) / maxRunDeps) * 90;
            setBootStatus('Preparing data & saves (' + left + ' remaining)...', pct);
          } else {
            setBootStatus('Launching CrawlBand...', 98);
          }
        },
        onRuntimeInitialized() {
          window.setTimeout(() => {
            if (!runtimeReady) {
              window.crawlbandOnReady();
            }
          }, 1200);
        }
      });

      wasmModule = mod;
    } catch (err) {
      console.error('Failed to boot CrawlBand WASM:', err);
      setBootStatus('Failed to start WebAssembly runtime: ' + (err && err.message ? err.message : String(err)), 0);
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    els.stage = document.getElementById('play-stage');
    els.canvas = document.getElementById('canvas');
    els.bootOverlay = document.getElementById('play-boot-overlay');
    els.bootBadge = document.getElementById('play-boot-badge');
    els.bootTitle = document.getElementById('play-boot-title');
    els.bootDesc = document.getElementById('play-boot-desc');
    els.progress = document.getElementById('play-progress');
    els.statusText = document.getElementById('play-status-text');
    els.modePill = document.getElementById('play-mode-pill');
    els.savePill = document.getElementById('play-save-pill');
    els.offlinePill = document.getElementById('play-offline-pill');
    els.exitOverlay = document.getElementById('play-exit-overlay');
    els.exitTitle = document.getElementById('play-exit-title');
    els.exitMsg = document.getElementById('play-exit-msg');
    els.btnExitPlayAgain = document.getElementById('btn-exit-play-again');
    els.btnExitOpenSaves = document.getElementById('btn-exit-open-saves');
    els.btnInstall = document.getElementById('btn-play-install');
    els.btnModes = document.getElementById('btn-play-modes');
    els.modesModal = document.getElementById('modes-modal');
    els.modesClose = document.getElementById('modes-modal-close');
    els.modeSwitcherGrid = document.getElementById('mode-switcher-grid');
    els.btnAudio = document.getElementById('btn-play-audio');
    els.btnAudioLabel = document.getElementById('btn-play-audio-label');
    els.btnJuice = document.getElementById('btn-play-juice');
    els.btnJuiceLabel = document.getElementById('btn-play-juice-label');
    els.btnTiles = document.getElementById('btn-play-tiles');
    els.tilesLabel = document.getElementById('btn-play-tiles-label');
    els.btnSettings = document.getElementById('btn-play-settings');
    els.settingsModal = document.getElementById('settings-modal');
    els.settingsClose = document.getElementById('settings-modal-close');
    els.setAudioToggle = document.getElementById('set-audio-toggle');
    els.setAudioTest = document.getElementById('set-audio-test');
    els.setAudioVol = document.getElementById('set-audio-vol');
    els.setAudioVolVal = document.getElementById('set-audio-vol-val');
    els.setVfxToggle = document.getElementById('set-vfx-toggle');
    els.setDepthToggle = document.getElementById('set-depth-toggle');
    els.setIdleToggle = document.getElementById('set-idle-toggle');
    els.setMinimapToggle = document.getElementById('set-minimap-toggle');
    els.setTouchMode = document.getElementById('set-touch-mode');
    els.setTouchPreset = document.getElementById('set-touch-preset');
    els.setTilesToggle = document.getElementById('set-tiles-toggle');
    els.setOpenIngameOptions = document.getElementById('set-open-ingame-options');
    els.btnFullscreen = document.getElementById('btn-play-fullscreen');
    els.btnControls = document.getElementById('btn-play-controls');
    els.btnSaves = document.getElementById('btn-play-saves');
    els.btnRestart = document.getElementById('btn-play-restart');
    els.controlsModal = document.getElementById('controls-modal');
    els.controlsClose = document.getElementById('controls-modal-close');
    els.savesModal = document.getElementById('saves-modal');
    els.savesClose = document.getElementById('saves-modal-close');
    els.savesList = document.getElementById('saves-list');
    els.dumpsList = document.getElementById('dumps-list');
    els.btnExportLatestDump = document.getElementById('btn-export-latest-dump');
    if (els.btnExportLatestDump) {
      els.btnExportLatestDump.addEventListener('click', () => {
        const dumps = listUserDumps();
        if (!dumps.length) {
          refreshDumpsList();
          return;
        }
        openDumpInMorgueViewer(dumps[0]);
      });
    }
    els.saveImportInput = document.getElementById('save-import-input');
    els.saveImportStatus = document.getElementById('save-import-status');
    els.touchHud = document.getElementById('touch-hud');
    els.touchDrawer = document.getElementById('touch-drawer');

    activeSprint = readSprintParam();
    applyActiveModeChrome();
    renderModeSwitcher();
    hydrateSprintCatalog();
    initPwa();
    initSettingsUi();
    initTouchHud();
    initGamepadPoller();
    initKeyGuards();
    initHudControls();
    updateTouchHudVisibility();
    bootWasm();
  });
})();
