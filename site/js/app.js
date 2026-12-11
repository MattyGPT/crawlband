/* ==========================================================================
   CrawlBand Website Core (site/js/app.js)
   - Shared 32x32 CC0 Atlas Loader & Crisp Canvas Sprite Renderer (CrawlBandSprites)
   - Global F10 Tiles <-> ASCII Display Mode Controller (synced with easter-eggs.js)
   - Live summary.json Hydration
   - Living 24x9 "Outpost Gate to the Depths" Panorama + Combat Juice + Wind-Up Beam
   - Interactive 5-Strata "Descent Through the Depths" Cartography Explorer
   - Field Guide Race Specimen Strip, 8 Expeditions Grid, Copy Command & Lightbox
   - Strict CSP compliant (0 inline styles, 0 element.style.* mutations)
   ========================================================================== */

(function () {
  'use strict';

  const ASSET_VER = '1.3.11';
  const ATLAS_PATHS = [
    '/assets/tiles/atlas_dngn.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_mon.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_item.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_player.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_misc.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_custom.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_frogcrawl_dngn.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_frogcrawl_mons.png?v=' + ASSET_VER,
    '/assets/tiles/atlas_frogcrawl_misc.png?v=' + ASSET_VER
  ];

  const reducedMotionQuery = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  function prefersReducedMotion() {
    return Boolean(reducedMotionQuery && reducedMotionQuery.matches);
  }

  /* ------------------------------------------------------------------------
     Shared CC0 32x32 Atlas Loader & Crisp Sprite Drawing
     ------------------------------------------------------------------------ */
  const atlasPromises = new Map();
  let offscreenCanvas = null;
  let offscreenCtx = null;

  function getOffscreen() {
    if (!offscreenCanvas) {
      offscreenCanvas = document.createElement('canvas');
      offscreenCanvas.width = 32;
      offscreenCanvas.height = 32;
      offscreenCtx = offscreenCanvas.getContext('2d');
    }
    return { canvas: offscreenCanvas, ctx: offscreenCtx };
  }

  function loadAtlas(atlasId) {
    const id = Number(atlasId);
    if (id < 0 || id >= ATLAS_PATHS.length) {
      return Promise.reject(new Error('Invalid atlas id: ' + atlasId));
    }
    if (!atlasPromises.has(id)) {
      const p = new Promise((resolve, reject) => {
        const img = new Image();
        img.decoding = 'async';
        img.onload = () => resolve(img);
        img.onerror = () => reject(new Error('Failed to load ' + ATLAS_PATHS[id]));
        img.src = ATLAS_PATHS[id];
      });
      atlasPromises.set(id, p);
    }
    return atlasPromises.get(id);
  }

  function normalizeTint(tint) {
    if (!tint || typeof tint !== 'string') return null;
    const hex = tint.replace(/^#/, '').trim().toUpperCase();
    if (hex.length !== 6 || hex === 'FFFFFF') return null;
    if (!/^[0-9A-F]{6}$/.test(hex)) return null;
    return '#' + hex;
  }

  function drawSingleSprite(ctx, img, sprite, dx, dy, dw, dh) {
    if (!img || !sprite) return;
    const sx = (sprite.c || 0) * 32;
    const sy = (sprite.r || 0) * 32;
    const tint = normalizeTint(sprite.tint);
    if (!tint) {
      ctx.drawImage(img, sx, sy, 32, 32, dx, dy, dw, dh);
      return;
    }
    const off = getOffscreen();
    off.ctx.globalCompositeOperation = 'source-over';
    off.ctx.clearRect(0, 0, 32, 32);
    off.ctx.drawImage(img, sx, sy, 32, 32, 0, 0, 32, 32);
    off.ctx.globalCompositeOperation = 'multiply';
    off.ctx.fillStyle = tint;
    off.ctx.fillRect(0, 0, 32, 32);
    off.ctx.globalCompositeOperation = 'destination-in';
    off.ctx.drawImage(img, sx, sy, 32, 32, 0, 0, 32, 32);
    off.ctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(off.canvas, 0, 0, 32, 32, dx, dy, dw, dh);
  }

  function drawAsciiCell(ctx, x, y, w, h, ch, color, bg) {
    ctx.fillStyle = bg || '#0b0a0d';
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = color || '#e6b355';
    ctx.font = '700 ' + Math.round(h * 0.64) + 'px "JetBrains Mono", "Liberation Mono", ui-monospace, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(ch || '?', x + w / 2, y + h / 2 + 1);
  }

  function drawAsciiGlyph(ctx, w, h, glyph, color) {
    drawAsciiCell(ctx, 0, 0, w, h, glyph, color || '#e6b355', '#100e13');
  }

  /* ------------------------------------------------------------------------
     Global Display Mode: 'tiles' | 'ascii' (F10 via easter-eggs.js + buttons)
     ------------------------------------------------------------------------ */
  const DISPLAY_KEY = 'crawlband_display_mode';
  let displayMode = 'tiles';
  try {
    const saved = window.sessionStorage.getItem(DISPLAY_KEY);
    if (saved === 'ascii' || saved === 'tiles') displayMode = saved;
  } catch (_) {
    // ignore storage errors
  }

  function getDisplayMode() {
    return displayMode;
  }

  function setDisplayMode(mode, silent) {
    const next = mode === 'ascii' ? 'ascii' : 'tiles';
    displayMode = next;
    try {
      window.sessionStorage.setItem(DISPLAY_KEY, next);
    } catch (_) {
      // ignore
    }
    document.querySelectorAll('[data-display-toggle]').forEach((btn) => {
      const compact = btn.classList.contains('chip-btn');
      if (compact) {
        btn.textContent = next === 'ascii' ? 'F10 \u00b7 ASCII' : 'F10 \u00b7 Tiles';
        btn.classList.toggle('is-active', next === 'ascii');
      } else {
        btn.textContent = next === 'ascii' ? 'F10 \u00b7 Crisp ASCII' : 'F10 \u00b7 32\u00d732 Tiles';
      }
    });
    window.dispatchEvent(new CustomEvent('crawlband:displaymode', { detail: { mode: next, silent: Boolean(silent) } }));
    if (!silent && window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('toggle_tiles', next);
  }

  function toggleDisplayMode(silent) {
    setDisplayMode(displayMode === 'tiles' ? 'ascii' : 'tiles', silent);
  }

  async function renderSpriteCanvas(canvas, sprites, asciiFallback) {
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, w, h);

    if (displayMode === 'ascii' || !sprites) {
      drawAsciiGlyph(
        ctx,
        w,
        h,
        (asciiFallback && asciiFallback.ch) || '?',
        (asciiFallback && asciiFallback.color) || '#e6b355'
      );
      return;
    }

    const list = Array.isArray(sprites) ? sprites.filter(Boolean) : [sprites];
    if (list.length === 0) {
      drawAsciiGlyph(ctx, w, h, (asciiFallback && asciiFallback.ch) || '?', (asciiFallback && asciiFallback.color) || '#e6b355');
      return;
    }

    try {
      const imgs = await Promise.all(list.map((sp) => loadAtlas(sp.a)));
      ctx.clearRect(0, 0, w, h);
      for (let i = 0; i < list.length; i += 1) {
        drawSingleSprite(ctx, imgs[i], list[i], 0, 0, w, h);
      }
    } catch (_) {
      drawAsciiGlyph(
        ctx,
        w,
        h,
        (asciiFallback && asciiFallback.ch) || '?',
        (asciiFallback && asciiFallback.color) || '#e6b355'
      );
    }
  }

  window.CrawlBandSprites = {
    ATLAS_PATHS,
    loadAtlas,
    drawSingleSprite,
    drawAsciiGlyph,
    renderSpriteCanvas,
    getDisplayMode,
    setDisplayMode,
    toggleDisplayMode
  };

  /* ------------------------------------------------------------------------
     Chrome: Mobile Nav, Copy Command, Lightbox & Summary Stats Hydration
     ------------------------------------------------------------------------ */
  function initNav() {
    const toggle = document.getElementById('nav-toggle');
    const links = document.getElementById('topbar-nav') || document.getElementById('nav-links');
    if (toggle && links) {
      toggle.addEventListener('click', () => {
        const open = links.classList.toggle('is-open');
        links.classList.toggle('open', open);
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
      links.querySelectorAll('a').forEach((a) => {
        a.addEventListener('click', () => {
          links.classList.remove('is-open', 'open');
          toggle.setAttribute('aria-expanded', 'false');
        });
      });
    }

    document.querySelectorAll('[data-display-toggle]').forEach((btn) => {
      btn.addEventListener('click', () => toggleDisplayMode(false));
    });
    setDisplayMode(displayMode, true);

    const copyBtn = document.getElementById('btn-copy-install');
    const cmdEl = document.getElementById('install-cmd');
    if (copyBtn && cmdEl) {
      copyBtn.addEventListener('click', async () => {
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('install_copy', 'install_sh');
        try {
          await navigator.clipboard.writeText(cmdEl.textContent.trim());
          copyBtn.textContent = 'Copied!';
          setTimeout(() => { copyBtn.textContent = 'Copy'; }, 1600);
        } catch (_) {
          copyBtn.textContent = 'Select & Copy';
        }
      });
    }

    document.querySelectorAll('.os-link').forEach((link) => {
      link.addEventListener('click', () => {
        if (!window.CrawlBandAnalytics) return;
        const href = (link.getAttribute('href') || '').toLowerCase();
        const os = href.includes('.pkg.tar.zst') ? 'arch'
          : href.includes('macos') ? 'macos'
          : href.includes('windows') ? 'windows'
          : 'linux';
        window.CrawlBandAnalytics.track('download_click', os);
      });
    });
  }

  function initLightbox() {
    const modal = document.getElementById('lightbox-modal');
    const imgEl = document.getElementById('lightbox-img');
    const titleEl = document.getElementById('lightbox-title');
    const capEl = document.getElementById('lightbox-caption');
    const closeBtn = document.getElementById('lightbox-close');
    if (!modal || !imgEl) return;

    function close() {
      modal.classList.add('is-hidden', 'hidden');
    }

    document.querySelectorAll('[data-lightbox-src]').forEach((card) => {
      card.addEventListener('click', () => {
        imgEl.src = card.getAttribute('data-lightbox-src');
        imgEl.alt = card.getAttribute('data-lightbox-title') || 'CrawlBand preview';
        if (titleEl) titleEl.textContent = card.getAttribute('data-lightbox-title') || '';
        if (capEl) capEl.textContent = card.getAttribute('data-lightbox-caption') || '';
        modal.classList.remove('is-hidden', 'hidden');
      });
    });

    if (closeBtn) closeBtn.addEventListener('click', close);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) close();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !modal.classList.contains('is-hidden') && !modal.classList.contains('hidden')) {
        close();
      }
    });
  }

  async function hydrateSummaryStats(preloaded) {
    const targets = document.querySelectorAll('[data-stat], [data-version]');
    if (targets.length === 0) return;
    try {
      const summary = preloaded || await fetch('data/summary.json?v=' + ASSET_VER).then((r) => (r.ok ? r.json() : null));
      if (!summary) return;
      document.querySelectorAll('[data-version]').forEach((el) => {
        if (summary.version) el.textContent = 'v' + summary.version;
      });
      if (summary.counts) {
        document.querySelectorAll('[data-stat]').forEach((el) => {
          const key = el.getAttribute('data-stat');
          if (Object.prototype.hasOwnProperty.call(summary.counts, key)) {
            el.textContent = Number(summary.counts[key]).toLocaleString('en-US');
          }
        });
      }
    } catch (_) {
      // Keep graceful static fallback numbers already in HTML
    }
  }

  /* ------------------------------------------------------------------------
     1. Living Panoramic Diorama ("Outpost Gate to the Depths", 24x9)
     ------------------------------------------------------------------------ */
  const PANO_SP = {
    grass: { a: 0, c: 5, r: 0 },
    flower: { a: 0, c: 6, r: 0 },
    cobble: { a: 0, c: 1, r: 0 },
    dirt: { a: 0, c: 3, r: 0 },
    tree: { a: 0, c: 12, r: 2 },
    water: { a: 0, c: 5, r: 2 },
    home: { a: 5, c: 19, r: 0 },
    shopGen: { a: 0, c: 24, r: 2 },
    shopWep: { a: 0, c: 26, r: 2 },
    gateOpen: { a: 0, c: 28, r: 1 },
    floor: { a: 0, c: 2, r: 0 },
    floorVault: { a: 0, c: 20, r: 0 },
    wall: { a: 0, c: 24, r: 0 },
    wallVault: { a: 0, c: 28, r: 0 },
    lava: { a: 0, c: 9, r: 2 },
    iceBridge: { a: 0, c: 9, r: 0 },
    stairs: { a: 0, c: 30, r: 1 },
    potion: { a: 2, c: 9, r: 16 },
    gold: { a: 2, c: 28, r: 10 },
    artifactPlate: { a: 2, c: 27, r: 6, tint: 'C084FC' },
    heroLayers: [
      { a: 3, c: 24, r: 0 },
      { a: 3, c: 3, r: 0 },
      { a: 3, c: 8, r: 0 },
      { a: 3, c: 11, r: 0 },
      { a: 3, c: 17, r: 0 }
    ],
    beholder: { a: 5, c: 1, r: 0 },
    dragon: { a: 1, c: 11, r: 8 },
    sentinel: { a: 1, c: 2, r: 23, tint: 'E6B355' }
  };

  const PANO_MAP = [
    'TT,..,.T.T##############',
    'T,.H..S..##....##VVVVVV#',
    'T..cccc..#.....##V.D.gV#',
    '...c..c..#..p..+#V....V#',
    'w..cccccccG..@.....B..>#',
    'w..c..W..#...~~I~~....V#',
    'T.,...,.T#...~~I~~.O..V#',
    'TT..,....##..$....VVVVV#',
    'TTTwwT,,TT##############'
  ];

  const PANO_INFO = {
    '@': { tag: 'HERO \u00b7 7-LAYER PAPERDOLL', title: 'Dwarven Paladin (Hero)', body: 'Real 5-layer CC0 paperdoll sprite (race + plate + helm + battleaxe + shield) illuminated by warm torchlight.', ch: '@', color: '#f2eadc', sprites: PANO_SP.heroLayers },
    'H': { tag: 'OUTPOST \u00b7 SANCTUARY', title: 'Your Cozy Player Home', body: 'Bespoke stone-and-thatch cottage in the Outpost where your heirlooms, spare kits, and Artifact Sets stay safe.', ch: '8', color: '#e6b355', sprites: [PANO_SP.grass, PANO_SP.home] },
    'S': { tag: 'OUTPOST \u00b7 MARKET', title: 'Outpost General Store', body: 'One of 7 overland towns with shops, services, and instant World Atlas (|) fast travel.', ch: '1', color: '#d4a359', sprites: [PANO_SP.cobble, PANO_SP.shopGen] },
    'W': { tag: 'OUTPOST \u00b7 SMITHY', title: 'Weapon & Armour Forge', body: 'Browse gear with live equip_sim_diff() deltas before buying or reforging artifacts.', ch: '3', color: '#c48733', sprites: [PANO_SP.cobble, PANO_SP.shopWep] },
    'G': { tag: 'THRESHOLD \u00b7 GATEHOUSE', title: 'The Outpost Dungeon Gate', body: 'Cross from starlit wilderness into 43 distinct dungeons \u2014 from Warrens (DL 1) down to Angband (DL 100).', ch: "'", color: '#e6b355', sprites: [PANO_SP.floor, PANO_SP.gateOpen] },
    'B': { tag: 'MONSTER \u00b7 CAN_FLY', title: 'Beholder (Bespoke CC0 Sprite)', body: 'Hovering eye-tyrant with integer \u00b11px bob, detached flight shadow, and Wind-Up Gaze telegraphs. Playable as a Monster Race!', ch: 'e', color: '#c084fc', sprites: [PANO_SP.floor, PANO_SP.beholder] },
    'D': { tag: 'VAULT GUARDIAN \u00b7 BREATHER', title: 'Ancient Red Dragon (DL 40)', body: 'Guarding an inner rune vault. Watch for elemental breath warnings and trailing HP bars.', ch: 'D', color: '#e85d4a', sprites: [PANO_SP.floorVault, PANO_SP.dragon] },
    'O': { tag: 'CONSTRUCT \u00b7 GUARDIAN', title: 'Obsidian Sentinel', body: 'Armored dungeon construct guarding a molten chasm crossing. Try "Preview Combat Juice" to test a crit strike!', ch: 'g', color: '#e6b355', sprites: [PANO_SP.floor, PANO_SP.sentinel] },
    'g': { tag: 'ARTIFACT SET LOOT', title: 'Golem Plate Piece (Set Bonus)', body: 'Collect 2-to-4 piece Kimchi-inspired Artifact Sets for synergistic defensive and combat powers.', ch: '[', color: '#c084fc', sprites: [PANO_SP.floorVault, PANO_SP.artifactPlate] },
    'p': { tag: 'CONSUMABLE', title: 'Potion of Healing', body: 'Auto-picked by smart default rules; zero hunger/torch tedium.', ch: '!', color: '#f87171', sprites: [PANO_SP.floor, PANO_SP.potion] },
    '$': { tag: 'TREASURE', title: 'Hoard of Gold Coins', body: 'Fund town services, black market finds, and artifact reforging.', ch: '$', color: '#f5c542', sprites: [PANO_SP.floor, PANO_SP.gold] },
    '>': { tag: 'DESCENT \u00b7 DL 2', title: 'Stairs Descending into Angband', body: 'Explore the level effortlessly with ^O Auto-Explore, then descend deeper toward the Serpent of Chaos.', ch: '>', color: '#f2eadc', sprites: [PANO_SP.floor, PANO_SP.stairs] },
    '~': { tag: 'HAZARD \u00b7 MAGMA', title: 'Deep Lava Chasm', body: 'Emits subtle heat shimmer; use Knockback Bowling or bridges to control enemy positioning.', ch: '~', color: '#ea580c', sprites: [PANO_SP.lava] },
    'I': { tag: 'TERRAIN \u00b7 CROSSING', title: 'Frosted Stone Bridge', body: 'A narrow tactical choke point spanning the magma fissure.', ch: '=', color: '#7dd3fc', sprites: [PANO_SP.iceBridge] },
    'T': { tag: 'WILDERNESS \u00b7 OVERLAND', title: 'Twilight Pine Forest', body: 'Explore a full overland wilderness connecting 7 towns and 43 dungeon entrances.', ch: '#', color: '#4d8b66', sprites: [PANO_SP.grass, PANO_SP.tree] },
    'w': { tag: 'WILDERNESS \u00b7 STREAM', title: 'Outpost Brook', body: 'Clear surface water winding beside the town road.', ch: '~', color: '#5fa4c9', sprites: [PANO_SP.water] },
    '#': { tag: 'HD-2D ARCHITECTURE', title: 'Granite Wall (Raised South Face)', body: 'Pure-2D integer-crisp raised wall lips and cast floor shadows give instant tabletop depth without blurring sprites.', ch: '#', color: '#7d756b', sprites: [PANO_SP.wall] },
    'V': { tag: 'VAULT ARCHITECTURE', title: 'Reinforced Vault Masonry', body: 'Seals high-value treasure chambers and deep guardians.', ch: '#', color: '#b89452', sprites: [PANO_SP.wallVault] },
    '+': { tag: 'DUNGEON \u00b7 DOOR', title: 'Heavy Timber Vault Door', body: 'Auto-opens cleanly on bump (easy_open) with zero extra keystrokes.', ch: '+', color: '#c48733', sprites: [PANO_SP.floor, { a: 0, c: 20, r: 1 }] }
  };

  function isWallChar(ch) {
    return ch === '#' || ch === 'V';
  }

  function drawAtlasSprite(ctx, atlases, sp, dx, dy, dw, dh) {
    if (!sp) return;
    const img = atlases[sp.a];
    if (!img) return;
    drawSingleSprite(ctx, img, sp, dx, dy, dw, dh);
  }

  function initPanorama(atlases) {
    const canvas = document.getElementById('panorama-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const inspectCanvas = document.getElementById('inspect-sprite');
    const inspectTag = document.getElementById('inspect-tag');
    const inspectTitle = document.getElementById('inspect-title');
    const inspectBody = document.getElementById('inspect-body');
    const btnJuice = document.getElementById('btn-juice');
    const btnBeam = document.getElementById('btn-beam');

    const COLS = 24;
    const ROWS = 9;
    const CELL = 40;

    const state = {
      hoverCol: -1,
      hoverRow: -1,
      beamActive: false,
      juiceStart: 0,
      juiceDuration: 920,
      beholderHp: 1.0,
      beholderTrailHp: 1.0,
      sparks: [],
      motes: Array.from({ length: 16 }, (_, i) => ({
        x: 430 + ((i * 73) % 510),
        y: 34 + ((i * 47) % 290),
        r: (i % 3 === 0) ? 1.6 : 1.1,
        speed: 0.14 + (i % 4) * 0.05,
        phase: i * 1.1
      }))
    };

    function updateInspector(col, row) {
      if (col < 0 || col >= COLS || row < 0 || row >= ROWS) return;
      const ch = PANO_MAP[row][col];
      let info = PANO_INFO[ch];
      if (!info) {
        if (col < 10) {
          info = ch === 'c'
            ? { tag: 'OUTPOST \u00b7 ROAD', title: 'Cobblestone Town Road', body: 'Leads directly from your Home and town shops to the Dungeon Gate.', ch: '.', color: '#a69f95', sprites: [PANO_SP.cobble] }
            : { tag: 'WILDERNESS \u00b7 MEADOW', title: 'Starlit Outpost Meadow', body: 'Peaceful overland grass and wildflowers outside the Outpost walls.', ch: ',', color: '#4d8b66', sprites: [ch === ',' ? PANO_SP.flower : PANO_SP.grass] };
        } else {
          info = { tag: 'DUNGEON \u00b7 FLOOR', title: 'Torchlit Depthstone Floor', body: 'Illuminated by your warm torchlight halo with smooth 120ms line-of-sight cross-fades.', ch: '.', color: '#8f877d', sprites: [PANO_SP.floor] };
        }
      }
      if (inspectTag) inspectTag.textContent = info.tag;
      if (inspectTitle) inspectTitle.textContent = info.title;
      if (inspectBody) inspectBody.textContent = info.body;
      renderSpriteCanvas(inspectCanvas, info.sprites, { ch: info.ch, color: info.color });
    }

    function triggerJuice() {
      state.juiceStart = performance.now();
      state.beholderHp = state.beholderHp > 0.36 ? Math.max(0.24, state.beholderHp - 0.32) : 1.0;
      if (state.beholderHp === 1.0) state.beholderTrailHp = 1.0;
      state.sparks = [];
      const cx = 19 * CELL + CELL * 0.5;
      const cy = 4 * CELL + CELL * 0.5;
      for (let i = 0; i < 14; i += 1) {
        const ang = (Math.PI * 2 * i) / 14 + (i % 2) * 0.18;
        const spd = 1.1 + (i % 4) * 0.65;
        state.sparks.push({
          x: cx,
          y: cy,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd - 0.35,
          color: i % 3 === 0 ? '#f6d27a' : (i % 3 === 1 ? '#e87a4a' : '#c084fc')
        });
      }
      updateInspector(19, 4);
      if (inspectTag) inspectTag.textContent = 'COMBAT JUICE \u00b7 <120MS NON-BLOCKING VFX';
      if (inspectTitle) inspectTitle.textContent = 'Critical Strike on Beholder! (-84 CRIT)';
      if (inspectBody) inspectBody.textContent = 'Melee lunge, elemental sparks, floating damage popup, and trailing HP bar drain \u2014 zero input lock.';
    }

    if (btnJuice) {
      btnJuice.addEventListener('click', () => {
        triggerJuice();
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('combat_preview', 'juice');
      });
    }
    if (btnBeam) {
      btnBeam.addEventListener('click', () => {
        state.beamActive = !state.beamActive;
        btnBeam.classList.toggle('is-active', state.beamActive);
        btnBeam.setAttribute('aria-pressed', state.beamActive ? 'true' : 'false');
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('combat_preview', state.beamActive ? 'beam_on' : 'beam_off');
        if (state.beamActive) {
          if (inspectTag) inspectTag.textContent = 'TACTICAL TELEGRAPH \u00b7 WIND-UP BEAM';
          if (inspectTitle) inspectTitle.textContent = 'Beholder Winding Up Disintegration Gaze!';
          if (inspectBody) inspectBody.textContent = 'Pulsing beam vector warns you one turn early so you can sidestep, blink, or raise reflection.';
          renderSpriteCanvas(inspectCanvas, [PANO_SP.floor, PANO_SP.beholder], { ch: 'e', color: '#c084fc' });
        }
      });
    }

    function cellFromPointer(evt) {
      const rect = canvas.getBoundingClientRect();
      const x = ((evt.clientX - rect.left) / rect.width) * canvas.width;
      const y = ((evt.clientY - rect.top) / rect.height) * canvas.height;
      return { col: Math.floor(x / CELL), row: Math.floor(y / CELL) };
    }

    canvas.addEventListener('mousemove', (evt) => {
      const pos = cellFromPointer(evt);
      if (pos.col !== state.hoverCol || pos.row !== state.hoverRow) {
        state.hoverCol = pos.col;
        state.hoverRow = pos.row;
        updateInspector(pos.col, pos.row);
      }
    });
    canvas.addEventListener('mouseleave', () => {
      state.hoverCol = -1;
      state.hoverRow = -1;
    });
    canvas.addEventListener('click', (evt) => {
      const pos = cellFromPointer(evt);
      updateInspector(pos.col, pos.row);
      if (pos.col >= 13 && pos.col <= 20 && pos.row >= 3 && pos.row <= 5) {
        triggerJuice();
      }
    });

    function drawFrame(now) {
      const reduce = prefersReducedMotion();
      const t = reduce ? 0 : now * 0.001;
      const hoverBob = reduce ? 0 : (Math.sin(t * 3.1) > 0 ? -1 : 1);

      const elapsed = state.juiceStart ? (now - state.juiceStart) : 99999;
      const juiceT = Math.min(1, elapsed / state.juiceDuration);
      const juiceActive = elapsed < state.juiceDuration;

      if (state.beholderTrailHp > state.beholderHp) {
        state.beholderTrailHp = Math.max(state.beholderHp, state.beholderTrailHp - 0.007);
      }

      ctx.imageSmoothingEnabled = false;
      ctx.fillStyle = '#0b0a0d';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      for (let r = 0; r < ROWS; r += 1) {
        for (let c = 0; c < COLS; c += 1) {
          const ch = PANO_MAP[r][c];
          const x = c * CELL;
          const y = r * CELL;

          if (displayMode === 'ascii') {
            const asciiMap = {
              'T': ['#', '#4d8b66', '#0c100e'],
              'g': ['[', '#c084fc', '#140f1b'],
              ',': [',', '#7bb384', '#0c100e'],
              'c': ['.', '#9c9284', '#12100f'],
              'w': ['~', '#5897bd', '#0b1117'],
              'H': ['8', '#e6b355', '#15120e'],
              'S': ['1', '#d4a359', '#14110f'],
              'W': ['3', '#c48733', '#14110f'],
              'G': ["'", '#e6b355', '#15120f'],
              '#': ['#', '#7d756b', '#0d0c0f'],
              'V': ['#', '#b89452', '#121015'],
              '+': ['+', '#c48733', '#100e13'],
              '~': ['~', '#ea580c', '#1c0c09'],
              'I': ['=', '#7dd3fc', '#0d151c'],
              '>': ['>', '#f2eadc', '#100e13'],
              '@': ['@', '#f2eadc', '#171310'],
              'B': ['e', '#c084fc', '#140f19'],
              'D': ['D', '#e85d4a', '#190e0e'],
              'O': ['g', '#e6b355', '#15120e'],
              'p': ['!', '#f87171', '#100e13'],
              '$': ['$', '#f5c542', '#100e13'],
              '.': ['.', c < 10 ? '#4d6f56' : '#5e5851', c < 10 ? '#0c100e' : '#0f0d12']
            };
            const spec = asciiMap[ch] || ['.', '#66605a', '#0f0d12'];
            drawAsciiCell(ctx, x, y, CELL, CELL, spec[0], spec[1], spec[2]);
            continue;
          }

          let base = c < 10 ? PANO_SP.grass : PANO_SP.floor;
          if (ch === ',') base = PANO_SP.flower;
          else if (ch === 'c' || ch === 'S' || ch === 'W') base = PANO_SP.cobble;
          else if (ch === 'w') base = PANO_SP.water;
          else if (ch === '~') base = PANO_SP.lava;
          else if (ch === 'I') base = PANO_SP.iceBridge;
          else if (ch === '#') base = PANO_SP.wall;
          else if (ch === 'V') base = PANO_SP.wallVault;
          else if (c >= 17 && r >= 1 && r <= 3 && !isWallChar(ch)) base = PANO_SP.floorVault;

          drawAtlasSprite(ctx, atlases, base, x, y, CELL, CELL);

          if (isWallChar(ch)) {
            const southIsOpen = r + 1 < ROWS && !isWallChar(PANO_MAP[r + 1][c]);
            if (southIsOpen) {
              ctx.fillStyle = 'rgba(0, 0, 0, 0.34)';
              ctx.fillRect(x, y + CELL - 5, CELL, 5);
              ctx.fillStyle = ch === 'V' ? 'rgba(230, 179, 85, 0.22)' : 'rgba(255, 240, 214, 0.10)';
              ctx.fillRect(x, y, CELL, 2);
            }
          } else if (c >= 10) {
            if (r > 0 && isWallChar(PANO_MAP[r - 1][c])) {
              const grad = ctx.createLinearGradient(0, y, 0, y + 11);
              grad.addColorStop(0, 'rgba(0, 0, 0, 0.56)');
              grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
              ctx.fillStyle = grad;
              ctx.fillRect(x, y, CELL, 11);
            }
            if (c > 0 && isWallChar(PANO_MAP[r][c - 1])) {
              const grad = ctx.createLinearGradient(x, 0, x + 8, 0);
              grad.addColorStop(0, 'rgba(0, 0, 0, 0.35)');
              grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
              ctx.fillStyle = grad;
              ctx.fillRect(x, y, 8, CELL);
            }
          }

          if (ch === 'T') drawAtlasSprite(ctx, atlases, PANO_SP.tree, x, y, CELL, CELL);
          else if (ch === 'H') drawAtlasSprite(ctx, atlases, PANO_SP.home, x, y, CELL, CELL);
          else if (ch === 'S') drawAtlasSprite(ctx, atlases, PANO_SP.shopGen, x, y, CELL, CELL);
          else if (ch === 'W') drawAtlasSprite(ctx, atlases, PANO_SP.shopWep, x, y, CELL, CELL);
          else if (ch === 'G') drawAtlasSprite(ctx, atlases, PANO_SP.gateOpen, x, y, CELL, CELL);
          else if (ch === '+') drawAtlasSprite(ctx, atlases, { a: 0, c: 20, r: 1 }, x, y, CELL, CELL);
          else if (ch === '>') drawAtlasSprite(ctx, atlases, PANO_SP.stairs, x, y, CELL, CELL);
          else if (ch === 'p') drawAtlasSprite(ctx, atlases, PANO_SP.potion, x + 2, y + 2, CELL - 4, CELL - 4);
          else if (ch === '$') drawAtlasSprite(ctx, atlases, PANO_SP.gold, x + 2, y + 2, CELL - 4, CELL - 4);
          else if (ch === 'g' && c >= 17) drawAtlasSprite(ctx, atlases, PANO_SP.artifactPlate, x + 1, y + 1, CELL - 2, CELL - 2);
        }
      }

      if (displayMode === 'tiles') {
        const twilight = ctx.createLinearGradient(0, 0, 10 * CELL, 0);
        twilight.addColorStop(0, 'rgba(13, 21, 30, 0.34)');
        twilight.addColorStop(0.7, 'rgba(15, 22, 27, 0.16)');
        twilight.addColorStop(1, 'rgba(11, 10, 13, 0.04)');
        ctx.fillStyle = twilight;
        ctx.fillRect(0, 0, 10 * CELL, canvas.height);

        const homeGlow = ctx.createRadialGradient(3.5 * CELL, 1.5 * CELL, 4, 3.5 * CELL, 1.5 * CELL, 78);
        homeGlow.addColorStop(0, 'rgba(240, 184, 84, 0.24)');
        homeGlow.addColorStop(1, 'rgba(240, 184, 84, 0)');
        ctx.fillStyle = homeGlow;
        ctx.fillRect(0, 0, 10 * CELL, canvas.height);

        const flicker = reduce ? 0 : Math.sin(t * 5.2) * 5 + Math.cos(t * 8.7) * 3;
        const hx = 13.5 * CELL;
        const hy = 4.5 * CELL;
        const torch = ctx.createRadialGradient(hx, hy, 12, hx, hy, 190 + flicker);
        torch.addColorStop(0, 'rgba(245, 186, 86, 0.22)');
        torch.addColorStop(0.55, 'rgba(220, 138, 52, 0.08)');
        torch.addColorStop(1, 'rgba(11, 10, 13, 0)');
        ctx.fillStyle = torch;
        ctx.fillRect(10 * CELL, 0, 14 * CELL, canvas.height);

        const lavaGlow = ctx.createRadialGradient(15.5 * CELL, 6 * CELL, 10, 15.5 * CELL, 6 * CELL, 105);
        lavaGlow.addColorStop(0, 'rgba(234, 88, 12, 0.22)');
        lavaGlow.addColorStop(1, 'rgba(234, 88, 12, 0)');
        ctx.fillStyle = lavaGlow;
        ctx.fillRect(10 * CELL, 3 * CELL, 10 * CELL, 6 * CELL);
      }

      if (state.beamActive) {
        const pulse = reduce ? 0.65 : 0.45 + 0.35 * Math.sin(t * 8.5);
        for (let c = 13; c <= 18; c += 1) {
          ctx.fillStyle = 'rgba(232, 93, 74, ' + (0.14 + pulse * 0.14).toFixed(3) + ')';
          ctx.fillRect(c * CELL + 2, 4 * CELL + 2, CELL - 4, CELL - 4);
          ctx.strokeStyle = 'rgba(245, 197, 66, ' + (0.35 + pulse * 0.4).toFixed(3) + ')';
          ctx.lineWidth = 1;
          ctx.strokeRect(c * CELL + 2.5, 4 * CELL + 2.5, CELL - 5, CELL - 5);
        }
        ctx.save();
        ctx.strokeStyle = 'rgba(244, 114, 182, ' + (0.55 + pulse * 0.35).toFixed(3) + ')';
        ctx.lineWidth = 3;
        ctx.setLineDash([7, 5]);
        ctx.beginPath();
        ctx.moveTo(19.2 * CELL, 4.5 * CELL);
        ctx.lineTo(13.5 * CELL, 4.5 * CELL);
        ctx.stroke();
        ctx.restore();
      }

      if (displayMode === 'tiles') {
        let heroDx = 0;
        let beholderDx = 0;
        if (juiceActive) {
          if (elapsed < 130) heroDx = Math.round(Math.sin((elapsed / 130) * Math.PI) * 14);
          if (elapsed >= 70 && elapsed < 240) beholderDx = Math.round(Math.sin(((elapsed - 70) / 170) * Math.PI) * 6);
        }

        const drawShadow = (cx, cy, rx, ry, alpha) => {
          ctx.fillStyle = 'rgba(0, 0, 0, ' + alpha + ')';
          ctx.beginPath();
          ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
          ctx.fill();
        };

        const heroX = 13 * CELL + heroDx;
        const heroY = 4 * CELL;
        drawShadow(heroX + CELL * 0.5, heroY + CELL - 4, 12, 4, 0.45);
        PANO_SP.heroLayers.forEach((layer) => drawAtlasSprite(ctx, atlases, layer, heroX, heroY, CELL, CELL));

        const behX = 19 * CELL + beholderDx;
        const behY = 4 * CELL + hoverBob;
        drawShadow(19 * CELL + beholderDx + CELL * 0.5, 4 * CELL + CELL - 3, 10, 3.5, 0.38);
        drawAtlasSprite(ctx, atlases, PANO_SP.beholder, behX, behY, CELL, CELL);

        if (state.beholderHp < 1.0 || juiceActive) {
          const barX = 19 * CELL + 4;
          const barY = 4 * CELL - 5;
          const barW = CELL - 8;
          ctx.fillStyle = 'rgba(0, 0, 0, 0.78)';
          ctx.fillRect(barX - 1, barY - 1, barW + 2, 5);
          ctx.fillStyle = '#e6b355';
          ctx.fillRect(barX, barY, Math.round(barW * state.beholderTrailHp), 3);
          ctx.fillStyle = '#dc4c3e';
          ctx.fillRect(barX, barY, Math.round(barW * state.beholderHp), 3);
        }

        drawShadow(19 * CELL + CELL * 0.5, 2 * CELL + CELL - 4, 14, 4.5, 0.48);
        drawAtlasSprite(ctx, atlases, PANO_SP.dragon, 19 * CELL, 2 * CELL + hoverBob, CELL, CELL);

        drawShadow(19 * CELL + CELL * 0.5, 6 * CELL + CELL - 4, 12, 4, 0.45);
        drawAtlasSprite(ctx, atlases, PANO_SP.sentinel, 19 * CELL, 6 * CELL, CELL, CELL);

        if (juiceActive) {
          if (elapsed < 160) {
            const p = elapsed / 160;
            const px = (13.6 + p * 5.4) * CELL;
            const py = 4.45 * CELL;
            ctx.fillStyle = '#f6d27a';
            ctx.fillRect(Math.round(px) - 5, Math.round(py) - 2, 10, 4);
            ctx.fillStyle = 'rgba(230, 179, 85, 0.42)';
            ctx.fillRect(Math.round(px) - 22, Math.round(py) - 1, 18, 2);
          }
          if (elapsed >= 90) {
            const st = (elapsed - 90) / 500;
            if (st < 1) {
              ctx.globalAlpha = 1 - st;
              state.sparks.forEach((s) => {
                ctx.fillStyle = s.color;
                ctx.fillRect(
                  Math.round(s.x + s.vx * (elapsed - 90) * 0.08),
                  Math.round(s.y + s.vy * (elapsed - 90) * 0.08),
                  3,
                  3
                );
              });
              ctx.globalAlpha = 1;
            }
            const popAlpha = Math.max(0, 1 - Math.max(0, juiceT - 0.55) / 0.45);
            const popY = 4 * CELL - 8 - Math.round(juiceT * 24);
            ctx.save();
            ctx.globalAlpha = popAlpha;
            ctx.font = '700 13px "JetBrains Mono", "Liberation Mono", monospace';
            ctx.textAlign = 'center';
            ctx.fillStyle = '#0b0a0d';
            ctx.fillText('-84 CRIT!', 19.5 * CELL + 1, popY + 1);
            ctx.fillStyle = '#f6d27a';
            ctx.fillText('-84 CRIT!', 19.5 * CELL, popY);
            ctx.restore();
          }
        }

        if (!reduce) {
          state.motes.forEach((m) => {
            const mx = m.x + Math.sin(t * 0.6 + m.phase) * 14;
            const my = ((m.y - t * 9 * m.speed) % (canvas.height - 40) + (canvas.height - 40)) % (canvas.height - 40) + 20;
            const a = 0.14 + 0.16 * (0.5 + 0.5 * Math.sin(t * 1.8 + m.phase));
            ctx.fillStyle = 'rgba(242, 203, 125, ' + a.toFixed(3) + ')';
            ctx.fillRect(Math.round(mx), Math.round(my), m.r > 1.4 ? 2 : 1, m.r > 1.4 ? 2 : 1);
          });
        }
      }

      ctx.fillStyle = 'rgba(230, 179, 85, 0.16)';
      ctx.fillRect(10 * CELL, 0, 1, canvas.height);

      if (state.hoverCol >= 0 && state.hoverRow >= 0) {
        const hx = state.hoverCol * CELL;
        const hy = state.hoverRow * CELL;
        ctx.strokeStyle = 'rgba(230, 179, 85, 0.85)';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(hx + 1, hy + 1, CELL - 2, CELL - 2);
      }

      if (!reduce) {
        requestAnimationFrame(drawFrame);
      }
    }

    updateInspector(13, 4);
    window.addEventListener('crawlband:displaymode', () => {
      if (state.hoverCol >= 0 && state.hoverRow >= 0) updateInspector(state.hoverCol, state.hoverRow);
      else updateInspector(13, 4);
      if (prefersReducedMotion()) drawFrame(performance.now());
    });

    if (prefersReducedMotion()) {
      drawFrame(performance.now());
    } else {
      requestAnimationFrame(drawFrame);
    }
  }

  /* ------------------------------------------------------------------------
     2. Interactive 5-Strata "Descent Through the Depths" Explorer
     ------------------------------------------------------------------------ */
  const STRATA_CONFIG = {
    surface: {
      biome: 'wilderness',
      kicker: 'Overland Sanctuary & Starting Gates',
      heading: 'Surface \u2014 Seven Wilderness Towns',
      summary: 'Stock up at the Outpost, stash Artifact Sets inside your cozy Player Home cottage, and fast-travel between Morivant, Angwil, Telmora, Zul, Anambar, and Thalos via the World Atlas (|).',
      dungeonNames: ['Warrens', 'Hideout', 'Angband'],
      monsterNames: ['Farmer Maggot', "Grip, Farmer Maggot's dog", 'Smeagol', 'Novice ranger'],
      floor: PANO_SP.grass,
      wall: PANO_SP.tree,
      accentTile: PANO_SP.water,
      glow: 'rgba(102, 168, 126, 0.18)',
      isSurface: true
    },
    early: {
      biome: 'cavern',
      kicker: 'Early Expeditions \u00b7 DL 1\u201320',
      heading: 'DL 1\u201320 \u2014 Warrens, Hideout & Orc Caves',
      summary: 'Forge your opening kit through goblin warrens, thief hideouts, and roaring orc strongholds. Earn your first ego gear, resistances, and early dungeon quests.',
      dungeonNames: ['Warrens', 'Hideout', 'Icky cave', 'Orc cave'],
      monsterNames: ['Mughash the Kobold Lord', 'Skeleton orc', 'Mirkwood spider', 'Orc captain'],
      floor: { a: 0, c: 4, r: 0 },
      wall: { a: 0, c: 6, r: 1 },
      accentTile: { a: 0, c: 7, r: 2 },
      glow: 'rgba(218, 152, 74, 0.18)',
      isSurface: false
    },
    mid: {
      biome: 'citadel',
      kicker: 'Midgame Branches \u00b7 DL 21\u201350',
      heading: 'DL 21\u201350 \u2014 Camelot, Witch Wood & Crystal Castle',
      summary: 'Your build comes online across iconic themed branches: chivalric knights in Camelot, arcane vaults in Crystal Castle, and hovering Beholders guarding ancient relics.',
      dungeonNames: ['Camelot', 'Witch Wood', 'Crystal castle', 'Lonely Mountain'],
      monsterNames: ['Beholder', 'Arthur Pendragon', 'Crystal drake', 'Vampire lord'],
      floor: { a: 0, c: 12, r: 0 },
      wall: { a: 0, c: 3, r: 1 },
      accentTile: { a: 0, c: 20, r: 0 },
      glow: 'rgba(130, 178, 232, 0.20)',
      isSurface: false
    },
    deep: {
      biome: 'inferno',
      kicker: 'High-Stakes Lairs \u00b7 DL 51\u201380',
      heading: 'DL 51\u201380 \u2014 Dragon\u2019s Lair, Volcano & Atlantis',
      summary: 'Full resistances, telepathy, and high speed become mandatory as ancient wyrms, volcanic fissures, sunken temples, and demon lords test every tactical tool you carry.',
      dungeonNames: ["Dragon's lair", 'Volcano', 'Atlantis', 'Arena'],
      monsterNames: ['Great Hell Wyrm', 'Baphomet the Minotaur Lord', 'Cyberdemon', 'The Witch-King of Angmar'],
      floor: { a: 0, c: 17, r: 0, tint: 'FFB090' },
      wall: { a: 0, c: 30, r: 0 },
      accentTile: PANO_SP.lava,
      glow: 'rgba(234, 98, 52, 0.24)',
      isSurface: false
    },
    abyss: {
      biome: 'abyss',
      kicker: 'Endgame Pinnacles \u00b7 DL 81\u2013100',
      heading: 'DL 81\u2013100 \u2014 Olympus, R\u2019lyeh & The Serpent',
      summary: 'Conquer the pantheon of Mount Olympus, brave the sunken madness of R\u2019lyeh, and descend to Angband DL 100 to face Oberon and The Serpent of Chaos.',
      dungeonNames: ['Mount Olympus', "R'lyeh", 'Asgard', 'Angband'],
      monsterNames: ['The Serpent of Chaos', 'Oberon, King of Amber', 'Great Cthulhu', 'Cerberus, Guardian of Hades'],
      floor: { a: 0, c: 15, r: 0 },
      wall: { a: 0, c: 4, r: 1 },
      accentTile: { a: 0, c: 23, r: 0 },
      glow: 'rgba(164, 122, 240, 0.24)',
      isSurface: false
    }
  };

  function initDepthExplorer(atlases, dungeonsData, monstersData) {
    const stage = document.getElementById('strata-stage');
    const canvas = document.getElementById('strata-canvas');
    const kickerEl = document.getElementById('strata-kicker');
    const headingEl = document.getElementById('strata-heading');
    const summaryEl = document.getElementById('strata-summary');
    const dungeonsEl = document.getElementById('strata-dungeons');
    const bestiaryEl = document.getElementById('strata-bestiary');
    const tabs = Array.from(document.querySelectorAll('.stratum-tab'));
    if (!stage || !canvas) return;

    const dungeonMap = new Map((dungeonsData || []).map((d) => [d.name, d]));
    const monsterMap = new Map((monstersData || []).map((m) => [m.name, m]));
    let activeKey = 'surface';

    function drawStrataCanvas(cfg, resolvedMonsters) {
      const ctx = canvas.getContext('2d');
      const COLS = 22;
      const ROWS = 5;
      const CELL = 40;
      ctx.imageSmoothingEnabled = false;
      ctx.fillStyle = '#0b0a0d';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      const layout = cfg.isSurface
        ? [
            'TT,g.H..S..W..g..TT.gT',
            'T..cccccccccccccc..TT.',
            'w..c...M...M...c..G..>',
            'w.,c.....M....Mc....T.',
            'TTww.g,....TT...g,,TTT'
          ]
        : [
            '######################',
            '#....##..~~..##......#',
            '#.@..+..M..M..+..M.M>#',
            '#....##..~~..##......#',
            '######################'
          ];

      let monIdx = 0;
      for (let r = 0; r < ROWS; r += 1) {
        for (let c = 0; c < COLS; c += 1) {
          const ch = layout[r][c];
          const x = c * CELL;
          const y = r * CELL;

          if (displayMode === 'ascii') {
            if (ch === 'M') {
              const mon = resolvedMonsters[monIdx % Math.max(1, resolvedMonsters.length)];
              monIdx += 1;
              drawAsciiCell(ctx, x, y, CELL, CELL, (mon && mon.char) || 'M', '#e6b355', '#131117');
            } else {
              const asciiLook = {
                '#': ['#', '#857d72', '#0e0d11'],
                'T': ['#', '#4d8b66', '#0c110e'],
                '~': ['~', '#c48733', '#15100f'],
                'w': ['~', '#5fa4c9', '#0b1117'],
                'H': ['8', '#e6b355', '#15120e'],
                'S': ['1', '#d4a359', '#14110f'],
                'W': ['3', '#c48733', '#14110f'],
                'G': ["'", '#e6b355', '#15120f'],
                '+': ['+', '#c48733', '#100e13'],
                '>': ['>', '#f2eadc', '#100e13'],
                '@': ['@', '#f2eadc', '#161311'],
                'c': ['.', '#9c9284', '#12100f']
              }[ch] || ['.', '#5f5952', '#0f0d12'];
              drawAsciiCell(ctx, x, y, CELL, CELL, asciiLook[0], asciiLook[1], asciiLook[2]);
            }
            continue;
          }

          let base = cfg.floor;
          if (ch === '#') base = cfg.wall;
          else if (ch === 'c' || ch === 'S' || ch === 'W') base = PANO_SP.cobble;
          else if (ch === 'w' || ch === '~') base = cfg.accentTile;
          else if (ch === ',') base = PANO_SP.flower;

          drawAtlasSprite(ctx, atlases, base, x, y, CELL, CELL);

          if (ch === '#') {
            if (r + 1 < ROWS && layout[r + 1][c] !== '#') {
              ctx.fillStyle = 'rgba(0, 0, 0, 0.36)';
              ctx.fillRect(x, y + CELL - 5, CELL, 5);
              ctx.fillStyle = 'rgba(255, 240, 214, 0.10)';
              ctx.fillRect(x, y, CELL, 2);
            }
          } else if (r > 0 && layout[r - 1][c] === '#') {
            const grad = ctx.createLinearGradient(0, y, 0, y + 10);
            grad.addColorStop(0, 'rgba(0, 0, 0, 0.55)');
            grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
            ctx.fillStyle = grad;
            ctx.fillRect(x, y, CELL, 10);
          }

          if (ch === 'T') drawAtlasSprite(ctx, atlases, PANO_SP.tree, x, y, CELL, CELL);
          else if (ch === 'H') drawAtlasSprite(ctx, atlases, PANO_SP.home, x, y, CELL, CELL);
          else if (ch === 'S') drawAtlasSprite(ctx, atlases, PANO_SP.shopGen, x, y, CELL, CELL);
          else if (ch === 'W') drawAtlasSprite(ctx, atlases, PANO_SP.shopWep, x, y, CELL, CELL);
          else if (ch === 'G') drawAtlasSprite(ctx, atlases, PANO_SP.gateOpen, x, y, CELL, CELL);
          else if (ch === '+') drawAtlasSprite(ctx, atlases, { a: 0, c: 20, r: 1 }, x, y, CELL, CELL);
          else if (ch === '>') drawAtlasSprite(ctx, atlases, PANO_SP.stairs, x, y, CELL, CELL);
          else if (ch === '@') {
            PANO_SP.heroLayers.forEach((l) => drawAtlasSprite(ctx, atlases, l, x, y, CELL, CELL));
          } else if (ch === 'M') {
            const mon = resolvedMonsters[monIdx % Math.max(1, resolvedMonsters.length)];
            monIdx += 1;
            if (mon && mon.sprite) {
              ctx.fillStyle = 'rgba(0, 0, 0, 0.42)';
              ctx.beginPath();
              ctx.ellipse(x + CELL / 2, y + CELL - 4, 11, 3.5, 0, 0, Math.PI * 2);
              ctx.fill();
              drawAtlasSprite(ctx, atlases, mon.sprite, x, y, CELL, CELL);
            }
          }
        }
      }

      if (displayMode === 'tiles') {
        const g = ctx.createRadialGradient(canvas.width * 0.5, canvas.height * 0.5, 30, canvas.width * 0.5, canvas.height * 0.5, canvas.width * 0.52);
        g.addColorStop(0, cfg.glow);
        g.addColorStop(1, 'rgba(11, 10, 13, 0)');
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }
    }

    function renderStratum(key) {
      activeKey = key;
      const cfg = STRATA_CONFIG[key] || STRATA_CONFIG.surface;
      stage.setAttribute('data-biome', cfg.biome);

      tabs.forEach((tab) => {
        const isCurrent = tab.getAttribute('data-stratum') === key;
        tab.classList.toggle('is-active', isCurrent);
        tab.setAttribute('aria-selected', isCurrent ? 'true' : 'false');
      });

      if (kickerEl) kickerEl.textContent = cfg.kicker;
      if (headingEl) headingEl.textContent = cfg.heading;
      if (summaryEl) summaryEl.textContent = cfg.summary;

      const resolvedDungeons = cfg.dungeonNames.map((n) => dungeonMap.get(n)).filter(Boolean);
      const resolvedMonsters = cfg.monsterNames.map((n) => monsterMap.get(n)).filter(Boolean);

      const drawCfg = Object.assign({}, cfg);
      if (!cfg.isSurface && resolvedDungeons.length) {
        if (resolvedDungeons[0].floor_sprite) drawCfg.floor = resolvedDungeons[0].floor_sprite;
        if (resolvedDungeons[0].wall_sprite) drawCfg.wall = resolvedDungeons[0].wall_sprite;
      }
      drawStrataCanvas(drawCfg, resolvedMonsters);

      if (dungeonsEl) {
        dungeonsEl.textContent = '';
        resolvedDungeons.forEach((d) => {
          const item = document.createElement('div');
          item.className = 'dungeon-item';

          const head = document.createElement('div');
          head.className = 'dungeon-head';
          const name = document.createElement('strong');
          name.textContent = d.name;
          const dl = document.createElement('span');
          dl.className = 'dungeon-dl';
          dl.textContent = 'DL ' + d.min_depth + '\u2013' + d.max_depth;
          head.appendChild(name);
          head.appendChild(dl);

          const hint = document.createElement('p');
          hint.className = 'dungeon-hint';
          hint.textContent = d.hint || '';

          item.appendChild(head);
          item.appendChild(hint);

          if (d.reward) {
            const rew = document.createElement('p');
            rew.className = 'dungeon-reward';
            rew.textContent = 'Reward: ' + d.reward;
            item.appendChild(rew);
          }
          dungeonsEl.appendChild(item);
        });
      }

      if (bestiaryEl) {
        bestiaryEl.textContent = '';
        resolvedMonsters.forEach((m) => {
          const card = document.createElement('div');
          card.className = 'bestiary-card';

          const spCanvas = document.createElement('canvas');
          spCanvas.className = 'sprite-64';
          spCanvas.width = 64;
          spCanvas.height = 64;
          spCanvas.setAttribute('aria-hidden', 'true');
          renderSpriteCanvas(spCanvas, m.sprite, { ch: m.char || 'M', color: '#e6b355' });

          const info = document.createElement('div');
          info.className = 'bestiary-info';

          const name = document.createElement('strong');
          name.className = 'bestiary-name';
          name.textContent = m.name;

          const meta = document.createElement('span');
          meta.className = 'bestiary-meta';
          meta.textContent = 'DL ' + m.level + ' \u00b7 HP ' + m.hp;

          const trait = document.createElement('span');
          trait.className = 'bestiary-trait';
          trait.textContent = (m.traits && m.traits.length) ? m.traits.slice(0, 2).join(' \u00b7 ') : (m.family || 'Denizen');

          info.appendChild(name);
          info.appendChild(meta);
          info.appendChild(trait);
          card.appendChild(spCanvas);
          card.appendChild(info);
          bestiaryEl.appendChild(card);
        });
      }
    }

    tabs.forEach((tab) => {
      tab.addEventListener('click', () => renderStratum(tab.getAttribute('data-stratum')));
    });

    window.addEventListener('crawlband:displaymode', () => renderStratum(activeKey));
    renderStratum('surface');
  }

  /* ------------------------------------------------------------------------
     3. Field Guide Race Specimen Strip (from data/builds.json)
     ------------------------------------------------------------------------ */
  function initSpecimens(buildsData) {
    const row = document.getElementById('specimen-row');
    const titleEl = document.getElementById('specimen-title');
    const badgeEl = document.getElementById('specimen-badge');
    const descEl = document.getElementById('specimen-desc');
    if (!row || !buildsData || !buildsData.races) return;

    const featured = ['Beholder', 'Tonberry', 'Dragon', 'Dwarf', 'Demigod', 'Ring'];
    const races = featured
      .map((name) => buildsData.races.find((r) => r.name === name))
      .filter(Boolean);

    let activeIdx = 0;

    function selectSpecimen(idx) {
      activeIdx = idx;
      const r = races[idx];
      if (!r) return;
      row.querySelectorAll('.specimen-btn').forEach((b, i) => {
        b.classList.toggle('is-active', i === idx);
        b.setAttribute('aria-selected', i === idx ? 'true' : 'false');
      });
      if (titleEl) titleEl.textContent = r.name;
      if (badgeEl) badgeEl.textContent = r.group === 'Monster' ? 'Monster Race' : (r.badge || r.group);
      if (descEl) descEl.textContent = r.desc || '';
    }

    function buildRow() {
      row.textContent = '';
      races.forEach((r, idx) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'specimen-btn' + (idx === activeIdx ? ' is-active' : '');
        btn.setAttribute('role', 'tab');
        btn.setAttribute('aria-selected', idx === activeIdx ? 'true' : 'false');

        const cv = document.createElement('canvas');
        cv.className = 'sprite-48';
        cv.width = 48;
        cv.height = 48;
        cv.setAttribute('aria-hidden', 'true');
        renderSpriteCanvas(cv, r.sprite, { ch: '@', color: '#e6b355' });

        const label = document.createElement('span');
        label.className = 'specimen-name';
        label.textContent = r.name;

        btn.appendChild(cv);
        btn.appendChild(label);
        btn.addEventListener('click', () => selectSpecimen(idx));
        row.appendChild(btn);
      });
      selectSpecimen(activeIdx);
    }

    window.addEventListener('crawlband:displaymode', buildRow);
    buildRow();
  }

  /* ------------------------------------------------------------------------
     4. 15-Minute Expeditions Grid (from data/sprints.json)
     ------------------------------------------------------------------------ */
  function initExpeditions(sprintsData) {
    const grid = document.getElementById('expeditions-grid');
    if (!grid || !Array.isArray(sprintsData)) return;

    function renderGrid() {
      grid.textContent = '';
      sprintsData.forEach((sp) => {
        const card = document.createElement('article');
        card.className = 'expedition-card';

        const head = document.createElement('div');
        head.className = 'expedition-head';

        const cv = document.createElement('canvas');
        cv.className = 'sprite-48';
        cv.width = 48;
        cv.height = 48;
        cv.setAttribute('aria-hidden', 'true');
        renderSpriteCanvas(cv, sp.sprite, { ch: '!', color: '#e6b355' });

        const meta = document.createElement('div');
        meta.className = 'expedition-meta';
        const dur = document.createElement('span');
        dur.className = 'expedition-badge';
        dur.textContent = sp.duration || '20 min';
        const diff = document.createElement('span');
        diff.className = 'expedition-badge expedition-badge-muted';
        diff.textContent = sp.difficulty || 'Standard';
        meta.appendChild(dur);
        meta.appendChild(diff);

        head.appendChild(cv);
        head.appendChild(meta);

        const title = document.createElement('h3');
        title.className = 'expedition-title';
        title.textContent = sp.name;

        const tagline = document.createElement('p');
        tagline.className = 'expedition-tagline';
        tagline.textContent = sp.tagline;

        const foot = document.createElement('div');
        foot.className = 'expedition-foot';

        const win = document.createElement('span');
        win.className = 'expedition-win';
        win.textContent = sp.win_summary || '';

        const link = document.createElement('a');
        link.className = 'expedition-link';
        link.href = sp.play_url || ('play.html?sprint=' + encodeURIComponent(sp.slug));
        link.textContent = 'Play \u2192';

        foot.appendChild(win);
        foot.appendChild(link);

        card.appendChild(head);
        card.appendChild(title);
        card.appendChild(tagline);
        card.appendChild(foot);
        grid.appendChild(card);
      });
    }

    window.addEventListener('crawlband:displaymode', renderGrid);
    renderGrid();
  }

  /* ------------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------------ */
  async function bootHomeWidgets() {
    const hasHome = Boolean(
      document.getElementById('panorama-canvas') ||
      document.getElementById('strata-canvas') ||
      document.getElementById('specimen-row') ||
      document.getElementById('expeditions-grid')
    );
    if (!hasHome) {
      hydrateSummaryStats(null);
      return;
    }

    try {
      const [atlasList, summary, dungeons, monsters, builds, sprints] = await Promise.all([
        Promise.all([0, 1, 2, 3, 5].map(loadAtlas)),
        fetch('data/summary.json?v=' + ASSET_VER).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        fetch('data/dungeons.json?v=' + ASSET_VER).then((r) => (r.ok ? r.json() : [])).catch(() => []),
        fetch('data/monsters.json?v=' + ASSET_VER).then((r) => (r.ok ? r.json() : [])).catch(() => []),
        fetch('data/builds.json?v=' + ASSET_VER).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        fetch('data/sprints.json?v=' + ASSET_VER).then((r) => (r.ok ? r.json() : [])).catch(() => [])
      ]);

      const atlases = {
        0: atlasList[0],
        1: atlasList[1],
        2: atlasList[2],
        3: atlasList[3],
        5: atlasList[4]
      };

      hydrateSummaryStats(summary);
      initPanorama(atlases);
      initDepthExplorer(atlases, dungeons, monsters);
      initSpecimens(builds);
      initExpeditions(sprints);
    } catch (err) {
      console.error('CrawlBand home boot error:', err);
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    initNav();
    initLightbox();
    bootHomeWidgets();
  });
})();
