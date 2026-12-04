/* ==========================================================================
   CrawlBand Browser-Playable Workstation Controller (site/js/play.js)
   Implements the M6 Emscripten WASM Module Contract (#200):
   - Factory: window.createCrawlBandModule(config)
   - Persistent IDBFS mounted at /persist/{user,save,apex,bone,data,script}
   - C Callbacks: crawlbandOnReady, crawlbandSyncSaves, crawlbandOnExit
   - C Helpers: crawlband_web_toggle_tiles, crawlband_web_resize,
     crawlband_web_get_tile_mode
   - Savefile Export/Import + Gameplay Key Interception (strict CSP-clean)
   ========================================================================== */

(function () {
  'use strict';

  const ASSET_VER = '1.1.0';
  const PERSIST_ROOT = '/persist';
  const PERSIST_SUBDIRS = ['user', 'save', 'apex', 'bone', 'data', 'script'];

  const GAMEPLAY_CTRL_KEYS = new Set([
    'a', 'd', 'e', 'f', 'g', 'o', 'p', 'r', 's', 'x'
  ]);
  const GAMEPLAY_SINGLE_KEYS = new Set([
    'Tab', ' ', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
    'PageUp', 'PageDown', 'Home', 'End', 'Backspace', '/', "'", 'F10'
  ]);

  let wasmModule = null;
  let runtimeReady = false;
  let sessionExited = false;
  let syncTimer = 0;
  let syncInFlight = false;
  let syncPendingAgain = false;
  let resizeTimer = 0;
  let maxRunDeps = 1;

  const els = {};

  function focusCanvas() {
    if (els.canvas && !isAnyModalOpen()) {
      els.canvas.focus({ preventScroll: true });
    }
  }

  function isAnyModalOpen() {
    return (
      (els.controlsModal && !els.controlsModal.classList.contains('hidden')) ||
      (els.savesModal && !els.savesModal.classList.contains('hidden')) ||
      (els.exitOverlay && !els.exitOverlay.classList.contains('hidden'))
    );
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
    try {
      M.FS.mkdir(PERSIST_ROOT);
    } catch (_) {
      // already exists
    }
    PERSIST_SUBDIRS.forEach((sub) => {
      try {
        M.FS.mkdir(PERSIST_ROOT + '/' + sub);
      } catch (_) {
        // already exists
      }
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
    setSavePill('syncing', 'Syncing saves...');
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

  function updateTileModeLabel() {
    if (!els.tilesLabel || !wasmModule || !runtimeReady) return;
    try {
      const mode = wasmModule.ccall('crawlband_web_get_tile_mode', 'number', [], []);
      els.tilesLabel.textContent = mode ? 'Tiles (ON)' : 'ASCII (ON)';
    } catch (_) {
      els.tilesLabel.textContent = 'Tiles / ASCII';
    }
  }

  function syncCanvasSize() {
    if (!els.stage || !wasmModule || !runtimeReady) return;
    const rect = els.stage.getBoundingClientRect();
    const cssW = Math.max(320, Math.floor(rect.width));
    const cssH = Math.max(240, Math.floor(rect.height));
    const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
    try {
      wasmModule.ccall(
        'crawlband_web_resize',
        null,
        ['number', 'number', 'number'],
        [cssW, cssH, dpr]
      );
    } catch (_) {
      // Fallback if helper unavailable
    }
  }

  function scheduleResize() {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(syncCanvasSize, 80);
  }

  function toggleTilesMode() {
    if (!wasmModule || !runtimeReady) return;
    try {
      wasmModule.ccall('crawlband_web_toggle_tiles', null, [], []);
      updateTileModeLabel();
    } catch (_) {
      // Fallback synthetic F10 event if ccall helper isn't present
      const evt = new KeyboardEvent('keydown', {
        key: 'F10',
        code: 'F10',
        keyCode: 121,
        which: 121,
        bubbles: true,
        cancelable: true
      });
      els.canvas.dispatchEvent(evt);
    }
    focusCanvas();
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
    } catch (e) {
      if (els.saveImportStatus) {
        els.saveImportStatus.textContent = 'Export failed: ' + e.message;
      }
    }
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
      const sz = document.createElement('span');
      sz.className = 'save-row-size';
      sz.textContent = formatBytes(size);
      meta.appendChild(title);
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
     Global C -> JS Callbacks (#200 Contract)
     ------------------------------------------------------------------------ */

  window.crawlbandOnReady = function () {
    runtimeReady = true;
    hideBootOverlay();
    syncCanvasSize();
    updateTileModeLabel();
    focusCanvas();
  };

  window.crawlbandSyncSaves = function () {
    scheduleSaveSync();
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
      // Allow Escape to close open modals first
      if (evt.key === 'Escape') {
        if (els.controlsModal && !els.controlsModal.classList.contains('hidden')) {
          els.controlsModal.classList.add('hidden');
          focusCanvas();
          return;
        }
        if (els.savesModal && !els.savesModal.classList.contains('hidden')) {
          els.savesModal.classList.add('hidden');
          focusCanvas();
          return;
        }
      }

      if (isAnyModalOpen()) return;

      // Always keep F11 (browser fullscreen) & F12 / Ctrl+Shift+I (DevTools) usable
      if (evt.key === 'F11' || evt.key === 'F12') return;
      if (evt.ctrlKey && evt.shiftKey && evt.key.toLowerCase() === 'i') return;

      const onCanvas = document.activeElement === els.canvas || document.activeElement === document.body;
      if (!onCanvas) return;

      if (evt.ctrlKey && !evt.metaKey && !evt.altKey) {
        if (GAMEPLAY_CTRL_KEYS.has(evt.key.toLowerCase())) {
          evt.preventDefault();
        }
        return;
      }

      if (!evt.ctrlKey && !evt.metaKey && !evt.altKey && GAMEPLAY_SINGLE_KEYS.has(evt.key)) {
        evt.preventDefault();
        if (evt.key === 'F10') {
          window.setTimeout(updateTileModeLabel, 60);
        }
      }
    }, { capture: true });
  }

  function initHudControls() {
    if (els.canvas) {
      els.canvas.addEventListener('mousedown', () => focusCanvas());
      els.canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    }

    if (els.btnTiles) {
      els.btnTiles.addEventListener('click', toggleTilesMode);
    }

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

    if (els.btnControls && els.controlsModal) {
      els.btnControls.addEventListener('click', () => {
        els.controlsModal.classList.remove('hidden');
      });
      els.controlsClose.addEventListener('click', () => {
        els.controlsModal.classList.add('hidden');
        focusCanvas();
      });
      els.controlsModal.addEventListener('click', (e) => {
        if (e.target === els.controlsModal) {
          els.controlsModal.classList.add('hidden');
          focusCanvas();
        }
      });
    }

    if (els.btnSaves && els.savesModal) {
      const openSaves = () => {
        refreshSavesList();
        els.savesModal.classList.remove('hidden');
      };
      els.btnSaves.addEventListener('click', openSaves);
      if (els.btnExitOpenSaves) els.btnExitOpenSaves.addEventListener('click', openSaves);

      els.savesClose.addEventListener('click', () => {
        els.savesModal.classList.add('hidden');
        focusCanvas();
      });
      els.savesModal.addEventListener('click', (e) => {
        if (e.target === els.savesModal) {
          els.savesModal.classList.add('hidden');
          focusCanvas();
        }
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

    if (els.btnDismissMobile && els.mobileNotice) {
      els.btnDismissMobile.addEventListener('click', () => {
        els.mobileNotice.classList.add('hidden');
        scheduleResize();
        focusCanvas();
      });
    }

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

    try {
      const mod = await window.createCrawlBandModule({
        canvas: els.canvas,
        arguments: ['-msdl2'],
        locateFile(path) {
          return '/wasm/' + path + '?v=' + ASSET_VER;
        },
        preRun: [
          function (M) {
            wasmModule = M;
            M.addRunDependency('idbfs-sync');
            try {
              try {
                M.FS.mkdir(PERSIST_ROOT);
              } catch (_) {
                // exists
              }
              M.FS.mount(M.IDBFS, {}, PERSIST_ROOT);
              M.FS.syncfs(true, (err) => {
                ensurePersistDirs(M);
                if (err) {
                  console.warn('IDBFS initial load warning:', err);
                }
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
          // Wait briefly for window.crawlbandOnReady() from C first frame;
          // safety fallback hides boot overlay if C didn't fire it.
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
    els.progress = document.getElementById('play-progress');
    els.statusText = document.getElementById('play-status-text');
    els.savePill = document.getElementById('play-save-pill');
    els.exitOverlay = document.getElementById('play-exit-overlay');
    els.exitTitle = document.getElementById('play-exit-title');
    els.exitMsg = document.getElementById('play-exit-msg');
    els.btnExitPlayAgain = document.getElementById('btn-exit-play-again');
    els.btnExitOpenSaves = document.getElementById('btn-exit-open-saves');
    els.btnTiles = document.getElementById('btn-play-tiles');
    els.tilesLabel = document.getElementById('btn-play-tiles-label');
    els.btnFullscreen = document.getElementById('btn-play-fullscreen');
    els.btnControls = document.getElementById('btn-play-controls');
    els.btnSaves = document.getElementById('btn-play-saves');
    els.btnRestart = document.getElementById('btn-play-restart');
    els.controlsModal = document.getElementById('controls-modal');
    els.controlsClose = document.getElementById('controls-modal-close');
    els.savesModal = document.getElementById('saves-modal');
    els.savesClose = document.getElementById('saves-modal-close');
    els.savesList = document.getElementById('saves-list');
    els.saveImportInput = document.getElementById('save-import-input');
    els.saveImportStatus = document.getElementById('save-import-status');
    els.mobileNotice = document.getElementById('play-mobile-notice');
    els.btnDismissMobile = document.getElementById('btn-dismiss-mobile');

    initKeyGuards();
    initHudControls();
    bootWasm();
  });
})();
