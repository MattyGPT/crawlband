/* ==========================================================================
   FrogCrawl Portal Interactive Controller (site/js/frogcrawl.js)
   - Same-origin /api/frogcrawl/live hydration ("Now Descending" ticker)
   - Interactive 6-Tier Multi-Branch Tree Explorer with F10 Tiles <-> ASCII
   - FrogCrawl v0.1 Sprints Grid
   - Strict CSP compliant (zero inline styles, zero element.style.* mutations)
   ========================================================================== */

(function () {
  'use strict';

  const ASSET_VER = '1.3.8';

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function makeDualTileBox(floorSprite, wallSprite) {
    const box = el('div', 'sprite-box sprite-box-dual');
    [
      { sp: floorSprite, ascii: { ch: '.', color: '#79bf95' } },
      { sp: wallSprite, ascii: { ch: '#', color: '#9b7be8' } }
    ].forEach((item) => {
      const cv = document.createElement('canvas');
      cv.className = 'sprite-canvas';
      cv.width = 32;
      cv.height = 32;
      cv._fcSprite = item.sp;
      cv._fcAscii = item.ascii;
      box.appendChild(cv);
      if (window.CrawlBandSprites) {
        window.CrawlBandSprites.renderSpriteCanvas(cv, item.sp, item.ascii);
      }
    });
    return box;
  }

  function makeSingleTileCanvas(sprite, ascii) {
    const cv = document.createElement('canvas');
    cv.className = 'sprite-canvas';
    cv.width = 32;
    cv.height = 32;
    cv._fcSprite = sprite;
    cv._fcAscii = ascii;
    if (window.CrawlBandSprites) {
      window.CrawlBandSprites.renderSpriteCanvas(cv, sprite, ascii);
    }
    return cv;
  }

  function rerenderFrogSprites() {
    if (!window.CrawlBandSprites) return;
    document.querySelectorAll('canvas.sprite-canvas').forEach((cv) => {
      if (cv._fcSprite !== undefined || cv._fcAscii !== undefined) {
        window.CrawlBandSprites.renderSpriteCanvas(cv, cv._fcSprite, cv._fcAscii);
      }
    });
  }

  /* ------------------------------------------------------------------------
     1. Live "Now Descending" WebTiles Ticker (/api/frogcrawl/live)
     ------------------------------------------------------------------------ */
  async function initLiveTicker() {
    const dot = document.getElementById('live-status-dot');
    const text = document.getElementById('live-status-text');
    const container = document.getElementById('live-games-container');
    const playCtas = document.querySelectorAll('[data-webtiles-cta]');
    if (!container) return;

    playCtas.forEach((btn) => {
      btn.addEventListener('click', () => {
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('webtiles_launch', 'frogcrawl');
      });
    });

    let payload = null;
    try {
      const res = await fetch('/api/frogcrawl/live', { headers: { Accept: 'application/json' } });
      if (res.ok) payload = await res.json();
    } catch (_) {
      payload = null;
    }

    container.innerHTML = '';

    if (payload && payload.status === 'online') {
      const games = Array.isArray(payload.games) ? payload.games : [];
      if (dot) dot.className = 'live-dot is-online';
      if (text) {
        text.textContent = games.length > 0
          ? ('WebTiles Online — ' + games.length + ' Active Run' + (games.length === 1 ? '' : 's') + ' (Watch Live)')
          : 'WebTiles Online — Server Ready for New Runs';
      }

      if (games.length === 0) {
        const note = el('div', 'live-empty-note');
        note.appendChild(el('span', '', 'No public games descending this moment — jump in as a 1-click Guest or Sign In to start the first run!'));
        const cta = el('a', 'btn btn-emerald btn-sm', 'Launch WebTiles →');
        cta.href = 'https://frogcrawl.crawlband.org/';
        cta.target = '_blank';
        cta.rel = 'noopener noreferrer';
        note.appendChild(cta);
        container.appendChild(note);
        return;
      }

      const grid = el('div', 'live-games-grid');
      games.slice(0, 8).forEach((g) => {
        const card = el('a', 'live-game-card');
        card.href = g.watch_url || ('https://frogcrawl.crawlband.org/#watch-' + encodeURIComponent(g.user || ''));
        card.target = '_blank';
        card.rel = 'noopener noreferrer';
        card.addEventListener('click', () => {
          if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('spectate_click', g.game || 'v0.1');
        });

        const top = el('div', 'live-game-top');
        top.appendChild(el('strong', '', g.user || 'Wanderer'));
        top.appendChild(el('span', 'badge badge-frog', (g.char || 'DrFi') + ' · XL ' + (g.xl || 1)));
        card.appendChild(top);

        const meta = (g.place || 'D:1') + (g.god ? (' · ' + g.god) : '') + (g.personality ? (' · ' + g.personality) : '');
        card.appendChild(el('div', 'live-game-meta', meta));
        card.appendChild(el('div', 'live-game-meta', 'Watch Live →' + (g.spectators ? (' (' + g.spectators + ' watching)') : '')));
        grid.appendChild(card);
      });
      container.appendChild(grid);
      return;
    }

    // Graceful Staging / Offline State
    if (dot) dot.className = 'live-dot is-staging';
    if (text) text.textContent = 'WebTiles Staging — frogcrawl.crawlband.org (v0.1 Launch Prep)';
    const note = el('div', 'live-empty-note');
    note.appendChild(
      el(
        'span',
        '',
        'The Vultr WebTiles server is being staged for FrogCrawl v0.1 (1-click Guest Play, Live Spectating, and verified Morgues). Meanwhile, explore the full 6-Tier Branch Tree and v0.1 Preview Compendium below — or play CrawlBand offline right now!'
      )
    );
    const link = el('a', 'btn btn-zot btn-sm', 'Browse v0.1 Compendium →');
    link.href = '/catalog.html?game=frogcrawl';
    note.appendChild(link);
    container.appendChild(note);
  }

  /* ------------------------------------------------------------------------
     2. Interactive 6-Tier Multi-Branch Tree Explorer
     ------------------------------------------------------------------------ */
  const TIER_FILTERS = [
    { id: 'v01', label: 'v0.1 Flagship & Spine' },
    { id: 'all', label: 'All 6 Tiers (17 Branches)' },
    { id: 'spine', label: 'Tier 1 · Early & Spine' },
    { id: 'mid', label: 'Tier 2 · Mid Dungeon' },
    { id: 'lair', label: 'Tier 3 · Lair & S-Branches' },
    { id: 'depths', label: 'Tier 4 · Vaults & Depths' },
    { id: 'extended', label: 'Tier 5 · Extended' },
    { id: 'postzot', label: 'Tier 6 · Post-Zot Chaos' }
  ];

  async function initBranchExplorer() {
    const tabsEl = document.getElementById('branch-tier-tabs');
    const gridEl = document.getElementById('branch-dag-grid');
    if (!tabsEl || !gridEl) return;

    let branches = [];
    try {
      const res = await fetch('/data/frogcrawl/branches.json?v=' + ASSET_VER);
      if (res.ok) branches = await res.json();
    } catch (_) {
      branches = [];
    }

    let activeFilter = 'v01';

    function renderBranches() {
      tabsEl.innerHTML = '';
      TIER_FILTERS.forEach((tf) => {
        const btn = el('button', 'branch-tier-tab' + (activeFilter === tf.id ? ' is-active' : ''), tf.label);
        btn.type = 'button';
        btn.setAttribute('role', 'tab');
        btn.setAttribute('aria-selected', activeFilter === tf.id ? 'true' : 'false');
        btn.addEventListener('click', () => {
          activeFilter = tf.id;
          renderBranches();
        });
        tabsEl.appendChild(btn);
      });

      const list = branches.filter((b) => {
        if (activeFilter === 'all') return true;
        if (activeFilter === 'v01') return b.release === 'v0.1';
        return b.tier_key === activeFilter;
      });

      gridEl.innerHTML = '';
      if (list.length === 0) {
        gridEl.appendChild(el('div', 'empty-state', 'No branches in this tier yet.'));
        return;
      }

      const frag = document.createDocumentFragment();
      list.forEach((b) => {
        const card = el('article', 'branch-node' + (b.release === 'v0.1' && b.origin === 'FROG' ? ' is-v01' : ''));

        const head = el('div', 'branch-node-head');
        head.appendChild(makeDualTileBox(b.floor_sprite, b.wall_sprite));

        const titles = el('div', 'branch-node-titles');
        titles.appendChild(el('h3', '', b.name));
        titles.appendChild(el('div', 'branch-node-path', b.parent + '  →  ' + b.floors + ' Floor' + (b.floors === 1 ? '' : 's') + '  ·  ' + b.rec_xl));
        head.appendChild(titles);
        card.appendChild(head);

        const badges = el('div', 'branch-node-badges');
        badges.appendChild(el('span', 'badge ' + (b.origin === 'FROG' ? 'badge-frog' : 'badge-slate'), b.origin));
        badges.appendChild(el('span', 'badge ' + (b.release === 'v0.1' ? 'badge-emerald' : 'badge-zot'), b.release === 'v0.1' ? 'v0.1 Live' : (b.release + ' Roadmap')));
        badges.appendChild(el('span', 'stat-chip', b.tier));
        if (b.rune) badges.appendChild(el('span', 'badge badge-zot', '⬦ ' + b.rune));
        card.appendChild(badges);

        card.appendChild(el('p', 'branch-node-desc', b.hint || ''));

        const foot = el('div', 'branch-node-foot');
        foot.appendChild(el('span', '', b.guardian_name ? ('Boss: ' + b.guardian_name) : 'Hub / Spine'));
        foot.appendChild(el('span', 'branch-reward-tag', (b.rewards || []).slice(0, 2).join(' · ')));
        card.appendChild(foot);

        frag.appendChild(card);
      });

      gridEl.appendChild(frag);
    }

    renderBranches();
  }

  /* ------------------------------------------------------------------------
     3. FrogCrawl v0.1 Sprints Grid
     ------------------------------------------------------------------------ */
  async function initFrogSprints() {
    const grid = document.getElementById('frogcrawl-sprints-grid');
    if (!grid) return;

    let sprints = [];
    try {
      const res = await fetch('/data/frogcrawl/sprints.json?v=' + ASSET_VER);
      if (res.ok) sprints = await res.json();
    } catch (_) {
      sprints = [];
    }

    grid.innerHTML = '';
    sprints.forEach((sp) => {
      const card = el('article', 'expedition-card');
      const head = el('div', 'expedition-head');
      const box = el('div', 'sprite-box');
      box.appendChild(makeSingleTileCanvas(sp.sprite, { ch: '!', color: '#79bf95' }));
      head.appendChild(box);

      const meta = el('div', 'expedition-meta');
      meta.appendChild(el('span', 'badge badge-frog', sp.category));
      meta.appendChild(el('span', 'stat-chip', sp.duration));
      meta.appendChild(el('span', 'stat-chip', sp.difficulty));
      head.appendChild(meta);

      card.appendChild(head);
      card.appendChild(el('h3', 'expedition-title', sp.name));
      card.appendChild(el('p', 'expedition-tagline', sp.tagline));

      const foot = el('div', 'expedition-foot');
      foot.appendChild(el('span', 'expedition-win', sp.win_summary || ''));
      const link = el('a', 'expedition-link', 'WebTiles →');
      link.href = sp.play_url || 'https://frogcrawl.crawlband.org/';
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      foot.appendChild(link);

      card.appendChild(foot);
      grid.appendChild(card);
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    window.addEventListener('crawlband:displaymode', rerenderFrogSprites);
    initLiveTicker();
    initBranchExplorer();
    initFrogSprints();
  });
})();
