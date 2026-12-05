/* ==========================================================================
   CrawlBand Website Core (site/js/app.js)
   - Shared 32x32 CC0 Atlas Loader & Crisp Canvas Sprite Renderer
   - Global F10 Tiles <-> ASCII Display Mode Controller
   - Live summary.json Hydration
   - Interactive Live Hero Mini-Dungeon (index.html)
   - Screenshot Lightbox & Mobile Navigation
   ========================================================================== */

(function () {
  'use strict';

  const ASSET_VER = '1.3.0';
  const ATLAS_PATHS = [
    'assets/tiles/atlas_dngn.png?v=' + ASSET_VER,
    'assets/tiles/atlas_mon.png?v=' + ASSET_VER,
    'assets/tiles/atlas_item.png?v=' + ASSET_VER,
    'assets/tiles/atlas_player.png?v=' + ASSET_VER,
    'assets/tiles/atlas_misc.png?v=' + ASSET_VER,
    'assets/tiles/atlas_custom.png?v=' + ASSET_VER
  ];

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

  function drawAsciiGlyph(ctx, w, h, glyph, color) {
    ctx.fillStyle = '#070a10';
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = color || '#f5c542';
    ctx.font = '700 ' + Math.round(h * 0.66) + 'px "JetBrains Mono", "Liberation Mono", ui-monospace, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(glyph || '?', w / 2, h / 2 + 1);
  }

  // Global Display Mode: 'tiles' | 'ascii'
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
      btn.textContent = next === 'ascii' ? 'Mode: ASCII (F10)' : 'Mode: 32x32 Tiles (F10)';
    });
    window.dispatchEvent(new CustomEvent('crawlband:displaymode', { detail: { mode: next, silent: Boolean(silent) } }));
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
        (asciiFallback && asciiFallback.color) || '#e8eef7'
      );
      return;
    }

    const list = Array.isArray(sprites) ? sprites.filter(Boolean) : [sprites];
    if (list.length === 0) {
      drawAsciiGlyph(ctx, w, h, (asciiFallback && asciiFallback.ch) || '?', (asciiFallback && asciiFallback.color) || '#e8eef7');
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
        (asciiFallback && asciiFallback.color) || '#e8eef7'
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
     Mobile Nav & Live Summary Hydration
     ------------------------------------------------------------------------ */

  function initNav() {
    const toggle = document.getElementById('nav-toggle');
    const links = document.getElementById('nav-links');
    if (toggle && links) {
      toggle.addEventListener('click', () => {
        const open = links.classList.toggle('open');
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }

    document.querySelectorAll('[data-display-toggle]').forEach((btn) => {
      btn.addEventListener('click', () => toggleDisplayMode(false));
    });
    setDisplayMode(displayMode, true);
  }

  async function hydrateSummaryStats() {
    const targets = document.querySelectorAll('[data-stat], [data-version]');
    if (targets.length === 0) return;
    try {
      const res = await fetch('data/summary.json?v=' + ASSET_VER);
      if (!res.ok) return;
      const summary = await res.json();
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
     Screenshot Lightbox (index.html)
     ------------------------------------------------------------------------ */

  function initLightbox() {
    const modal = document.getElementById('lightbox-modal');
    const imgEl = document.getElementById('lightbox-img');
    const titleEl = document.getElementById('lightbox-title');
    const capEl = document.getElementById('lightbox-caption');
    const closeBtn = document.getElementById('lightbox-close');
    if (!modal || !imgEl) return;

    function close() {
      modal.classList.add('hidden');
      document.body.classList.remove('modal-open');
    }

    document.querySelectorAll('[data-lightbox-src]').forEach((card) => {
      card.addEventListener('click', () => {
        imgEl.src = card.getAttribute('data-lightbox-src');
        imgEl.alt = card.getAttribute('data-lightbox-title') || 'CrawlBand screenshot';
        if (titleEl) titleEl.textContent = card.getAttribute('data-lightbox-title') || '';
        if (capEl) capEl.textContent = card.getAttribute('data-lightbox-caption') || '';
        modal.classList.remove('hidden');
      });
    });

    if (closeBtn) closeBtn.addEventListener('click', close);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) close();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !modal.classList.contains('hidden')) close();
    });
  }

  /* ------------------------------------------------------------------------
     Interactive Live Mini-Dungeon Hero (index.html)
     13x9 authentic tactical encounter using real CC0 atlas sprites
     ------------------------------------------------------------------------ */

  function initHeroDungeon() {
    const canvas = document.getElementById('hero-dungeon-canvas');
    if (!canvas) return;

    const tooltip = document.getElementById('hero-tooltip');
    const tipTitle = document.getElementById('hero-tooltip-title');
    const tipTag = document.getElementById('hero-tooltip-tag');
    const tipBody = document.getElementById('hero-tooltip-body');
    const logEl = document.getElementById('hero-dungeon-log');

    const COLS = 13;
    const ROWS = 9;
    const CELL = 40;
    canvas.width = COLS * CELL;
    canvas.height = ROWS * CELL;
    const ctx = canvas.getContext('2d');

    // Exact verified coordinates from lib/xtra/dcss32/tiles_index.txt
    const SP = {
      floor: { a: 0, c: 2, r: 0, tint: 'FFFFFF' },         // floor_depthstone
      floorVault: { a: 0, c: 20, r: 0, tint: 'FFFFFF' },   // floor_rune
      wall: { a: 0, c: 24, r: 0, tint: 'FFFFFF' },         // wall_granite
      wallVault: { a: 0, c: 28, r: 0, tint: 'FFFFFF' },    // wall_vault
      lava: { a: 0, c: 9, r: 2, tint: 'FFFFFF' },          // lava_deep
      iceBridge: { a: 0, c: 9, r: 0, tint: 'FFFFFF' },     // floor_ice
      door: { a: 0, c: 20, r: 1, tint: 'FFFFFF' },         // door_closed
      stairs: { a: 0, c: 30, r: 1, tint: 'FFFFFF' },       // stair_down
      heroLayers: [
        { a: 3, c: 24, r: 0, tint: 'FFFFFF' }, // race_dwarf
        { a: 3, c: 3, r: 0, tint: 'FFFFFF' },  // armor_plate
        { a: 3, c: 8, r: 0, tint: 'FFFFFF' },  // helm_iron
        { a: 3, c: 11, r: 0, tint: 'FFFFFF' }, // weapon_axe
        { a: 3, c: 17, r: 0, tint: 'FFFFFF' }  // shield_kite
      ],
      sentinel: { a: 1, c: 2, r: 23, tint: 'FFD266' },     // statues_obsidian_statue
      basilisk: { a: 1, c: 17, r: 1, tint: '88EE88' },     // animals_basilisk
      lich: { a: 1, c: 26, r: 23, tint: 'C084FC' },        // undead_ancient_lich
      golemPlate: { a: 2, c: 27, r: 6, tint: 'C084FC' },   // armour_plate1 (Artifact Set)
      potion: { a: 2, c: 9, r: 16, tint: 'FFFFFF' },       // potion_ruby
      gold: { a: 2, c: 28, r: 10, tint: 'FFFFFF' }         // gold_01
    };

    const MAP = [
      '#############',
      '#....###VVVV#',
      '#..>..+..g.V#',
      '#.....###VVV#',
      '#..~~~I~~...#',
      '#.....@.....#',
      '#..p.....B..#',
      '#....$......#',
      '#############'
    ];

    const state = {
      heroX: 4,
      heroY: 5,
      hoverX: -1,
      hoverY: -1,
      pulse: 0
    };

    // Wind-up danger beam tiles from Solar Sentinel (9, 5) targeting (4, 5)
    const WINDUP_TILES = new Set(['8,5', '7,5', '6,5', '5,5', '4,5']);

    const ENTITIES = {
      '9,5': {
        kind: 'monster',
        name: 'Solar Wind-Up Sentinel',
        ch: 'g',
        color: '#f5c542',
        sprite: SP.sentinel,
        hpPct: 0.92,
        badge: 'CHARGE',
        badgeColor: '#f87171',
        threat: 'danger',
        tag: 'WIND-UP BEAM!',
        body: 'DL 42 Construct | HP 92% | Spd +10 (even)\nCHARGING Solar Beam along row 5! Max burst ~210 (48% HP).\nSidestep North or South onto a safe tile to dodge cleanly.'
      },
      '9,6': {
        kind: 'monster',
        name: 'Venom-Shred Basilisk',
        ch: 'R',
        color: '#34d399',
        sprite: SP.basilisk,
        hpPct: 0.56,
        badge: 'SHRED:2',
        badgeColor: '#34d399',
        threat: 'normal',
        tag: 'Shredded x2',
        body: 'DL 38 Tactical Reptile | HP 56% | Spd +5 (-5 slower)\nVenom Shred x2 active: Poison & Acid immunities pierced!\nMax burst ~96 vs your rPois (67% red.).'
      },
      '10,2': {
        kind: 'monster',
        name: 'Ancient Lich',
        ch: 'L',
        color: '#c084fc',
        sprite: SP.lich,
        hpPct: 1.0,
        badge: 'VAULT',
        badgeColor: '#c084fc',
        threat: 'danger',
        tag: 'High Threat',
        body: 'DL 56 Undead Caster | HP 100% | Spd +20 (+10 faster)\nNether Bolt & Summon Undead. Check Resistance % (C) before\nopening the vault door.'
      },
      '9,2': {
        kind: 'item',
        name: 'Golem Core-Plate (Artifact Set)',
        ch: '[',
        color: '#c084fc',
        sprite: SP.golemPlate,
        threat: 'set',
        tag: 'Artifact Set (1/4)',
        body: 'Golem Mech-Panoply [1/4 pieces]\n2pc: +25 AC, rShards | 3pc: +3 STR/CON, Free Action\n4pc: +60 AC, +100 Max HP, Stun/Cut Immunity, +5 Speed.'
      },
      '3,6': {
        kind: 'item',
        name: 'Potion of Healing',
        ch: '!',
        color: '#f87171',
        sprite: SP.potion,
        threat: 'normal',
        tag: 'Consumable',
        body: 'Restores 300 HP and clears Blindness, Confusion, Poison, and Cuts.\nAuto-IDs on pickup in CrawlBand.'
      },
      '5,7': {
        kind: 'item',
        name: '540 Gold Pieces',
        ch: '$',
        color: '#f5c542',
        sprite: SP.gold,
        threat: 'normal',
        tag: 'Treasure',
        body: 'Spend at any of the 7 towns via the | World Fast-Travel Atlas\n(or deposit at Cornucopia Bank for a 500 Au fee).'
      }
    };

    function isWalkable(x, y) {
      if (x < 0 || y < 0 || x >= COLS || y >= ROWS) return false;
      const ch = MAP[y][x];
      if (ch === '#' || ch === 'V' || ch === '~') return false;
      const ent = ENTITIES[x + ',' + y];
      if (ent && ent.kind === 'monster') return false;
      return true;
    }

    function describeCell(x, y) {
      if (x === state.heroX && y === state.heroY) {
        const inDanger = WINDUP_TILES.has(x + ',' + y);
        return {
          title: 'Dwarf Warrior (You) — Lv 32',
          tag: inDanger ? 'IN BEAM PATH!' : 'SAFE TILE',
          threat: inDanger ? 'danger' : 'normal',
          body: inDanger
            ? 'HP 440/440 | AC 118 (58% red.) | Spd +10\nWARNING: Standing inside a 1-turn Wind-Up Beam telegraph!\nClick row 4 or row 6 to sidestep cleanly.'
            : 'HP 440/440 | AC 118 (58% red.) | Spd +10\nDodged the Wind-Up Beam cleanly! Layered CC0 paperdoll\nupdates live as you swap weapons, armor, and shields.'
        };
      }

      const ent = ENTITIES[x + ',' + y];
      if (ent) {
        return { title: ent.name, tag: ent.tag, threat: ent.threat, body: ent.body };
      }

      const ch = MAP[y][x];
      if (WINDUP_TILES.has(x + ',' + y)) {
        return {
          title: 'Telegraphed Wind-Up Danger Zone',
          tag: '1-TURN WARNING',
          threat: 'danger',
          body: 'Solar Wind-Up Sentinel fires a beam across these red tiles next turn.\nCrawlBand telegraphs wind-up beams in both Tile Mode and ASCII.'
        };
      }
      if (ch === 'I') {
        return {
          title: 'Frozen Obsidian / Ice Bridge',
          tag: 'Dynamic Terrain',
          threat: 'normal',
          body: 'Player Cold/Ice magic freezes water into walkable ice and cools\nlava into stone bridges (CrawlBand M4 terrain interaction).'
        };
      }
      if (ch === '~') {
        return {
          title: 'Deep Lava Chasm',
          tag: 'Hazard',
          threat: 'danger',
          body: 'Impassable without levitation or fire immunity — or cool it into\na walkable bridge with a strong Cold/Water spell!'
        };
      }
      if (ch === '>') {
        return {
          title: 'Down Staircase (DL 42 -> DL 43)',
          tag: 'Descent',
          threat: 'normal',
          body: 'Descend deeper, or press | in safe areas to open the\nWorld Fast-Travel Atlas across 7 towns and 43 dungeons.'
        };
      }
      if (ch === '+') {
        return {
          title: 'Closed Vault Door',
          tag: 'Easy-Open',
          threat: 'normal',
          body: 'Bump to open automatically. Peek inside with hover tooltips\nor check the Monster List pane before breaking the seal.'
        };
      }
      if (ch === 'V' || ch === '#') {
        return {
          title: ch === 'V' ? 'Indestructible Vault Wall' : 'Granite Dungeon Wall',
          tag: 'Terrain',
          threat: 'normal',
          body: 'Blocks line-of-sight and Wind-Up Beams. Bunker Shield ego\ncan raise a temporary granite barricade beside you in emergencies.'
        };
      }
      return {
        title: 'Depthstone Floor',
        tag: 'Walkable',
        threat: 'normal',
        body: 'Click this tile to move your hero here, or press F10 to flip\ninstantly between 32x32 DCSS CC0 Tiles and Crisp ASCII.'
      };
    }

    function updateTooltip(x, y) {
      if (!tooltip) return;
      if (x < 0 || y < 0 || x >= COLS || y >= ROWS) {
        tooltip.classList.add('hidden');
        return;
      }
      const info = describeCell(x, y);
      tipTitle.textContent = info.title;
      tipTag.textContent = info.tag;
      tipBody.textContent = info.body;
      tooltip.classList.remove('hidden', 'threat-danger', 'threat-set');
      if (info.threat === 'danger') tooltip.classList.add('threat-danger');
      if (info.threat === 'set') tooltip.classList.add('threat-set');
    }

    let loadedAtlases = null;
    Promise.all([0, 1, 2, 3].map((id) => window.CrawlBandSprites.loadAtlas(id)))
      .then((imgs) => {
        loadedAtlases = imgs;
        draw();
      })
      .catch(() => {
        loadedAtlases = null;
        draw();
      });

    function drawTile(sp, px, py) {
      if (!loadedAtlases || !sp) return;
      const img = loadedAtlases[sp.a];
      if (!img) return;
      window.CrawlBandSprites.drawSingleSprite(ctx, img, sp, px, py, CELL, CELL);
    }

    function drawAsciiCell(ch, color, px, py) {
      ctx.fillStyle = color;
      ctx.font = '700 24px "JetBrains Mono", "Liberation Mono", ui-monospace, monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(ch, px + CELL / 2, py + CELL / 2 + 1);
    }

    const juiceBtn = document.getElementById('btn-hero-juice');
    const juice = {
      activeUntil: 0,
      startAt: 0,
      sparks: []
    };

    function triggerCombatJuice() {
      const now = performance.now();
      juice.startAt = now;
      juice.activeUntil = now + 750;
      juice.sparks = [];
      for (let i = 0; i < 12; i += 1) {
        const angle = (Math.PI * 2 * i) / 12 + (i % 3) * 0.15;
        const speed = 14 + (i % 4) * 7;
        juice.sparks.push({
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed,
          color: i % 2 === 0 ? '#f5c542' : '#f87171'
        });
      }
      if (logEl) {
        logEl.textContent = 'CRIT! Your Dwarf Warrior lunges for 68 dmg — Solar Sentinel discharges Wind-Up Beam (<120ms non-blocking VFX)!';
      }
      draw();
    }

    if (juiceBtn) {
      juiceBtn.addEventListener('click', triggerCombatJuice);
    }

    function isWallAt(x, y) {
      if (x < 0 || y < 0 || x >= COLS || y >= ROWS) return false;
      const c = MAP[y][x];
      return c === '#' || c === 'V';
    }

    function draw() {
      const ascii = window.CrawlBandSprites.getDisplayMode() === 'ascii' || !loadedAtlases;
      const now = performance.now();
      const juiceElapsed = now < juice.activeUntil ? (now - juice.startAt) : -1;
      ctx.imageSmoothingEnabled = false;
      ctx.fillStyle = '#06090f';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      const pulseAlpha = 0.22 + 0.14 * Math.sin(state.pulse);
      const hoverBob = Math.round(Math.sin(state.pulse * 0.7)); // strict integer -1..+1px

      for (let y = 0; y < ROWS; y += 1) {
        for (let x = 0; x < COLS; x += 1) {
          const px = x * CELL;
          const py = y * CELL;
          const ch = MAP[y][x];
          const inVault = x >= 8 && y >= 1 && y <= 3;

          if (!ascii) {
            if (ch === '#') {
              drawTile(SP.wall, px, py);
            } else if (ch === 'V') {
              drawTile(SP.wallVault, px, py);
            } else if (ch === '~') {
              drawTile(SP.lava, px, py);
            } else if (ch === 'I') {
              drawTile(SP.iceBridge, px, py);
            } else {
              drawTile(inVault ? SP.floorVault : SP.floor, px, py);
              if (ch === '+') drawTile(SP.door, px, py);
              if (ch === '>') drawTile(SP.stairs, px, py);
            }

            // HD-2D Tabletop wall lip & cast floor shadows (100% integer crispness)
            if (ch === '#' || ch === 'V') {
              if (!isWallAt(x, y + 1)) {
                ctx.fillStyle = 'rgba(255, 255, 255, 0.10)';
                ctx.fillRect(px, py, CELL, 1);
                ctx.fillStyle = 'rgba(4, 6, 12, 0.42)';
                ctx.fillRect(px, py + CELL - 5, CELL, 5);
              }
            } else {
              if (isWallAt(x, y - 1)) {
                const grad = ctx.createLinearGradient(px, py, px, py + 7);
                grad.addColorStop(0, 'rgba(0, 0, 0, 0.46)');
                grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
                ctx.fillStyle = grad;
                ctx.fillRect(px, py, CELL, 7);
              }
              if (isWallAt(x - 1, y)) {
                ctx.fillStyle = 'rgba(0, 0, 0, 0.24)';
                ctx.fillRect(px, py, 3, CELL);
              }
            }
          } else {
            if (ch === '#') drawAsciiCell('#', '#64748b', px, py);
            else if (ch === 'V') drawAsciiCell('#', '#a78bfa', px, py);
            else if (ch === '~') drawAsciiCell('~', '#f97316', px, py);
            else if (ch === 'I') drawAsciiCell('=', '#38bdf8', px, py);
            else if (ch === '+') drawAsciiCell('+', '#d97706', px, py);
            else if (ch === '>') drawAsciiCell('>', '#e2e8f0', px, py);
            else drawAsciiCell('.', inVault ? '#4c1d95' : '#334155', px, py);
          }

          // Wind-Up Beam red danger telegraph overlay (both Tile & ASCII modes!)
          if (WINDUP_TILES.has(x + ',' + y)) {
            ctx.fillStyle = 'rgba(248, 113, 113, ' + pulseAlpha.toFixed(3) + ')';
            ctx.fillRect(px + 1, py + 1, CELL - 2, CELL - 2);
            ctx.strokeStyle = 'rgba(248, 113, 113, 0.85)';
            ctx.lineWidth = 1.5;
            ctx.strokeRect(px + 2, py + 2, CELL - 4, CELL - 4);
          }

          // Entities
          const ent = ENTITIES[x + ',' + y];
          if (ent) {
            const isFloating = (x === 9 && y === 5) || (x === 10 && y === 2);
            const entDy = (!ascii && isFloating) ? (-1 + hoverBob) : 0;
            const recoilDx = (x === 9 && y === 6 && juiceElapsed >= 35 && juiceElapsed < 115) ? 3 : 0;

            if (!ascii) {
              // Subtle contact / hover shadow
              ctx.fillStyle = isFloating ? 'rgba(0, 0, 0, 0.28)' : 'rgba(0, 0, 0, 0.36)';
              ctx.beginPath();
              ctx.ellipse(px + CELL / 2, py + CELL - 5, isFloating ? 9 : 12, 3, 0, 0, Math.PI * 2);
              ctx.fill();
              drawTile(ent.sprite, px + recoilDx, py + entDy);
              if (x === 9 && y === 6 && juiceElapsed >= 35 && juiceElapsed < 105) {
                ctx.fillStyle = 'rgba(255, 255, 255, 0.38)';
                ctx.fillRect(px + 4 + recoilDx, py + 4, CELL - 8, CELL - 8);
              }
            } else {
              ctx.fillStyle = '#06090f';
              ctx.fillRect(px + 4, py + 4, CELL - 8, CELL - 8);
              drawAsciiCell(ent.ch, ent.color, px, py);
            }
            if (ent.kind === 'monster' && typeof ent.hpPct === 'number') {
              // Authentic 2px CrawlBand monster HP bar + trailing drain ghost on hit
              const barW = CELL - 8;
              ctx.fillStyle = 'rgba(0, 0, 0, 0.78)';
              ctx.fillRect(px + 4, py + CELL - 6, barW, 4);
              const effPct = (x === 9 && y === 6 && juiceElapsed >= 35 && juiceElapsed < 500) ? 0.34 : ent.hpPct;
              if (x === 9 && y === 6 && juiceElapsed >= 35 && juiceElapsed < 220) {
                ctx.fillStyle = '#f87171';
                ctx.fillRect(px + 4, py + CELL - 6, Math.round(barW * ent.hpPct), 4);
              }
              ctx.fillStyle = effPct > 0.65 ? '#34d399' : '#fbbf24';
              ctx.fillRect(px + 4, py + CELL - 6, Math.round(barW * effPct), 4);
            }
            if (ent.badge) {
              ctx.fillStyle = 'rgba(8, 11, 16, 0.88)';
              ctx.fillRect(px + 2, py + 2, CELL - 4, 10);
              ctx.fillStyle = ent.badgeColor || '#f5c542';
              ctx.font = '700 8px "JetBrains Mono", ui-monospace, monospace';
              ctx.textAlign = 'center';
              ctx.textBaseline = 'middle';
              ctx.fillText(ent.badge, px + CELL / 2, py + 7);
            }
          }

          // Hero paperdoll (+ snappy <90ms melee lunge on juice preview)
          if (x === state.heroX && y === state.heroY) {
            const lungeDx = (juiceElapsed >= 0 && juiceElapsed < 90)
              ? Math.round(6 * Math.sin((juiceElapsed / 90) * Math.PI))
              : 0;
            if (!ascii) {
              ctx.fillStyle = 'rgba(0, 0, 0, 0.36)';
              ctx.beginPath();
              ctx.ellipse(px + CELL / 2 + lungeDx, py + CELL - 5, 12, 3, 0, 0, Math.PI * 2);
              ctx.fill();
              SP.heroLayers.forEach((layer) => drawTile(layer, px + lungeDx, py));
            } else {
              ctx.fillStyle = '#06090f';
              ctx.fillRect(px + 4, py + 4, CELL - 8, CELL - 8);
              drawAsciiCell('@', '#f8fafc', px, py);
            }
          }

          // Hover cursor frame
          if (x === state.hoverX && y === state.hoverY) {
            ctx.strokeStyle = '#f5c542';
            ctx.lineWidth = 2;
            ctx.strokeRect(px + 1, py + 1, CELL - 2, CELL - 2);
          }
        }
      }

      // Live Combat Juice overlay: Wind-Up Beam discharge + elemental sparks + floating CRIT popup
      if (juiceElapsed >= 0) {
        if (juiceElapsed >= 120 && juiceElapsed < 280) {
          const beamAlpha = 1 - ((juiceElapsed - 120) / 160);
          ctx.strokeStyle = 'rgba(250, 204, 21, ' + (beamAlpha * 0.95).toFixed(2) + ')';
          ctx.lineWidth = 6;
          ctx.beginPath();
          ctx.moveTo(9 * CELL + 6, 5 * CELL + CELL / 2);
          ctx.lineTo(4 * CELL + 10, 5 * CELL + CELL / 2);
          ctx.stroke();
          ctx.strokeStyle = 'rgba(255, 255, 255, ' + (beamAlpha * 0.9).toFixed(2) + ')';
          ctx.lineWidth = 2;
          ctx.stroke();
        }
        if (juiceElapsed >= 35 && juiceElapsed < 320) {
          const t = (juiceElapsed - 35) / 285;
          const cx = 9 * CELL + CELL / 2;
          const cy = 6 * CELL + CELL / 2;
          juice.sparks.forEach((sp) => {
            ctx.fillStyle = sp.color;
            ctx.globalAlpha = Math.max(0, 1 - t);
            ctx.fillRect(Math.round(cx + sp.vx * t), Math.round(cy + sp.vy * t), 3, 3);
          });
          ctx.globalAlpha = 1;
        }
        if (juiceElapsed >= 30 && juiceElapsed < 650) {
          const t = (juiceElapsed - 30) / 620;
          const tx = 9 * CELL + CELL / 2;
          const ty = Math.round(6 * CELL + 8 - t * 18);
          ctx.globalAlpha = Math.max(0, 1 - t * 0.85);
          ctx.font = '800 12px "JetBrains Mono", ui-monospace, monospace';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.strokeStyle = '#05070b';
          ctx.lineWidth = 3;
          ctx.strokeText('CRIT -68!', tx, ty);
          ctx.fillStyle = '#f5c542';
          ctx.fillText('CRIT -68!', tx, ty);
          ctx.globalAlpha = 1;
        }
      }
    }

    function cellFromPointer(evt) {
      const rect = canvas.getBoundingClientRect();
      const x = Math.floor(((evt.clientX - rect.left) / rect.width) * COLS);
      const y = Math.floor(((evt.clientY - rect.top) / rect.height) * ROWS);
      return { x, y };
    }

    canvas.addEventListener('mousemove', (evt) => {
      const pos = cellFromPointer(evt);
      if (pos.x !== state.hoverX || pos.y !== state.hoverY) {
        state.hoverX = pos.x;
        state.hoverY = pos.y;
        updateTooltip(pos.x, pos.y);
        draw();
      }
    });

    canvas.addEventListener('mouseleave', () => {
      state.hoverX = -1;
      state.hoverY = -1;
      updateTooltip(-1, -1);
      draw();
    });

    canvas.addEventListener('click', (evt) => {
      const pos = cellFromPointer(evt);
      updateTooltip(pos.x, pos.y);
      if (isWalkable(pos.x, pos.y)) {
        state.heroX = pos.x;
        state.heroY = pos.y;
        const inDanger = WINDUP_TILES.has(pos.x + ',' + pos.y);
        if (logEl) {
          if (pos.x === 9 && pos.y === 2) {
            logEl.textContent = 'You inspect Golem Core-Plate [Artifact Set 1/4] — press Tab in-game to compare gear deltas!';
          } else if (MAP[pos.y][pos.x] === 'I') {
            logEl.textContent = 'You cross the frozen lava bridge cleanly!';
          } else if (inDanger) {
            logEl.textContent = 'WARNING: Solar Wind-Up Sentinel locks onto your tile — click row 4 or 6 to sidestep!';
          } else {
            logEl.textContent = 'You sidestep cleanly out of the red Wind-Up Beam telegraph!';
          }
        }
        draw();
      } else if (ENTITIES[pos.x + ',' + pos.y] && logEl) {
        logEl.textContent = 'Inspecting ' + ENTITIES[pos.x + ',' + pos.y].name + ' — hover any cell for tactical math.';
      }
    });

    window.addEventListener('crawlband:displaymode', () => draw());

    // Gentle pulse animation on the red Wind-Up Beam danger tiles
    let rafId = 0;
    function tick() {
      state.pulse += 0.055;
      draw();
      rafId = window.requestAnimationFrame(tick);
    }
    const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion) {
      draw();
    } else {
      rafId = window.requestAnimationFrame(tick);
    }
    window.addEventListener('beforeunload', () => {
      if (rafId) window.cancelAnimationFrame(rafId);
    });
  }

  async function hydrateSprintsSection() {
    const cards = document.querySelectorAll('[data-sprint-slug]');
    if (cards.length === 0) return;
    try {
      const res = await fetch('data/sprints.json?v=' + ASSET_VER);
      if (!res.ok) return;
      const list = await res.json();
      if (!Array.isArray(list)) return;
      const bySlug = new Map();
      list.forEach((s) => {
        if (s && s.slug) bySlug.set(s.slug, s);
      });
      cards.forEach((card) => {
        const slug = card.getAttribute('data-sprint-slug');
        const info = bySlug.get(slug);
        if (!info) return;
        const canvas = card.querySelector('canvas[data-sprint-sprite]');
        if (canvas && info.sprite) {
          canvas._cbSprite = info.sprite;
          canvas._cbAscii = { ch: '>', color: info.category === 'Sprint' ? '#f5c542' : '#c084fc' };
          window.CrawlBandSprites.renderSpriteCanvas(canvas, canvas._cbSprite, canvas._cbAscii);
        }
      });
      window.addEventListener('crawlband:displaymode', () => {
        cards.forEach((card) => {
          const canvas = card.querySelector('canvas[data-sprint-sprite]');
          if (canvas && canvas._cbSprite) {
            window.CrawlBandSprites.renderSpriteCanvas(canvas, canvas._cbSprite, canvas._cbAscii);
          }
        });
      });
    } catch (_) {
      // Graceful static cards remain intact
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    initNav();
    hydrateSummaryStats();
    hydrateSprintsSection();
    initLightbox();
    initHeroDungeon();
  });
})();
