/* ==========================================================================
   CrawlBand Compendium / Catalog UI (site/js/catalog.js)
   - 8 Tabs: Weapons, Armor, Items, Artifacts & Sets, Egos, Bestiary, Dungeons, Builds
   - Curated Veteran Commentary (data/commentary.json)
   - First-Class Spoiler Shield (localStorage + per-card click-to-reveal)
   - Fast Search, Multi-Facet Filters, Pagination (60 FPS on 1,404 monsters)
   - Crisp 32x32 CC0 Canvas Sprites + F10 ASCII Toggle + Rich Detail Modal
   ========================================================================== */

(function () {
  'use strict';

  const ASSET_VER = '1.4.0';
  const SPOILER_KEY = 'crawlband_spoilers_revealed';
  const PAGE_SIZE = 48;

  const GAME_TABS = {
    crawlband: [
      { id: 'weapons', label: 'Weapons', file: 'data/weapons.json', countKey: 'weapons' },
      { id: 'armor', label: 'Armor', file: 'data/armor.json', countKey: 'armor' },
      { id: 'items', label: 'Items & Devices', file: 'data/items.json', countKey: 'items' },
      { id: 'artifacts', label: 'Artifacts & Sets', file: 'data/artifacts.json', countKey: 'artifacts' },
      { id: 'egos', label: 'Egos', file: 'data/egos.json', countKey: 'egos' },
      { id: 'monsters', label: 'Bestiary', file: 'data/monsters.json', countKey: 'monsters' },
      { id: 'dungeons', label: '43 Dungeons', file: 'data/dungeons.json', countKey: 'dungeons' },
      { id: 'builds', label: 'Races & Classes', file: 'data/builds.json', countKey: 'races' }
    ],
    frogcrawl: [
      { id: 'dungeons', label: 'Branches', file: 'data/frogcrawl/branches.json', countKey: 'branches', commKey: 'branches' },
      { id: 'builds', label: 'Species & Personalities', file: 'data/frogcrawl/builds.json', countKey: 'builds', commKey: 'builds' },
      { id: 'artifacts', label: 'Artifacts & Sets', file: 'data/frogcrawl/artifacts.json', countKey: 'artifacts', commKey: 'artifacts' },
      { id: 'spells', label: 'Spells', file: 'data/frogcrawl/spells.json', countKey: 'spells', commKey: 'spells' },
      { id: 'monsters', label: 'Bestiary', file: 'data/frogcrawl/monsters.json', countKey: 'monsters', commKey: 'monsters' },
      { id: 'items', label: 'Gods & Altars', file: 'data/frogcrawl/gods.json', countKey: 'gods', commKey: 'gods' }
    ]
  };

  function activeTabs() {
    return GAME_TABS[state.game] || GAME_TABS.crawlband;
  }

  function cacheKey(id) {
    return state.game + ':' + id;
  }

  function getTabCommentary(tabId) {
    if (!state.commentary) return null;
    const meta = activeTabs().find((t) => t.id === tabId);
    const key = (meta && meta.commKey) || tabId;
    return state.commentary[key] || state.commentary[tabId] || null;
  }

  const state = {
    game: 'crawlband',
    tab: 'weapons',
    spoilersRevealed: false,
    revealedKeys: new Set(),
    cache: new Map(),
    commentary: null,
    summary: null,
    query: '',
    page: 1,
    // Per-tab filter state
    weaponCat: 'All',
    weaponSort: 'depth',
    armorSlot: 'All',
    armorSort: 'depth',
    itemCat: 'All',
    itemNotesOnly: false,
    artifactTier: 'All',
    egoMode: 'All',
    egoSlot: 'All',
    monFamily: 'All',
    monBand: 'All',
    monTrait: 'All',
    monUniquesOnly: false,
    monNewOnly: false,
    monSort: 'level',
    buildView: 'All',
    buildBadge: 'All',
    branchCat: 'All',
    spellSchool: 'All',
    spellSort: 'level',
    // Modal state
    activeModalEntry: null
  };

  try {
    state.spoilersRevealed = window.localStorage.getItem(SPOILER_KEY) === 'true';
  } catch (_) {
    state.spoilersRevealed = false;
  }

  // DOM References
  const els = {};

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function makeSpriteBox(sprite, asciiFallback, extraClass) {
    const box = el('div', 'sprite-box' + (extraClass ? ' ' + extraClass : ''));
    const canvas = document.createElement('canvas');
    canvas.className = 'sprite-canvas';
    const size = extraClass && extraClass.indexOf('lg') !== -1 ? 64 : 32;
    canvas.width = size;
    canvas.height = size;
    box.appendChild(canvas);
    canvas._cbSprite = sprite;
    canvas._cbAscii = asciiFallback;
    if (window.CrawlBandSprites) {
      window.CrawlBandSprites.renderSpriteCanvas(canvas, sprite, asciiFallback);
    }
    return box;
  }

  function makeDualSpriteBox(floorSprite, wallSprite) {
    const box = el('div', 'sprite-box sprite-box-dual');
    [
      { sp: floorSprite, ascii: { ch: '.', color: '#94a3b8' } },
      { sp: wallSprite, ascii: { ch: '#', color: '#64748b' } }
    ].forEach((item) => {
      const canvas = document.createElement('canvas');
      canvas.className = 'sprite-canvas';
      canvas.width = 32;
      canvas.height = 32;
      canvas._cbSprite = item.sp;
      canvas._cbAscii = item.ascii;
      box.appendChild(canvas);
      if (window.CrawlBandSprites) {
        window.CrawlBandSprites.renderSpriteCanvas(canvas, item.sp, item.ascii);
      }
    });
    return box;
  }

  function rerenderVisibleSprites() {
    if (!window.CrawlBandSprites) return;
    document.querySelectorAll('canvas.sprite-canvas').forEach((canvas) => {
      if (canvas._cbSprite !== undefined || canvas._cbAscii !== undefined) {
        window.CrawlBandSprites.renderSpriteCanvas(canvas, canvas._cbSprite, canvas._cbAscii);
      }
    });
  }

  async function fetchJsonCached(key, url) {
    if (state.cache.has(key)) return state.cache.get(key);
    const sep = url.indexOf('?') === -1 ? '?v=' : '&v=';
    const res = await fetch(url + sep + ASSET_VER);
    if (!res.ok) throw new Error('HTTP ' + res.status + ' loading ' + url);
    const data = await res.json();
    state.cache.set(key, data);
    return data;
  }

  function saveSpoilerPref() {
    try {
      window.localStorage.setItem(SPOILER_KEY, state.spoilersRevealed ? 'true' : 'false');
    } catch (_) {
      // ignore
    }
  }

  function isEntrySpoilerHidden(tab, itemKey, isSpoilerFlag) {
    if (!isSpoilerFlag) return false;
    if (state.spoilersRevealed) return false;
    return !state.revealedKeys.has(state.game + ':' + tab + ':' + itemKey);
  }

  function badgeClassFor(badge) {
    if (badge === 'Starter') return 'badge-emerald';
    if (badge === 'Exotic') return 'badge-amber';
    if (badge === 'Challenge') return 'badge-crimson';
    if (badge === 'Monster') return 'badge-violet';
    return 'badge-slate';
  }

  function asciiForItem(tab, item) {
    if (tab === 'monsters') {
      return { ch: item.char || 'M', color: item.unique ? '#f5c542' : (item.crawlband_new ? '#f87171' : '#38bdf8') };
    }
    if (tab === 'weapons') return { ch: item.category === 'Launchers' ? '}' : (item.category === 'Ammunition' ? '{' : '/'), color: '#38bdf8' };
    if (tab === 'armor') return { ch: '[', color: '#94a3b8' };
    if (tab === 'artifacts') return { ch: '*', color: item.set_id !== null && item.set_id !== undefined ? '#c084fc' : '#f5c542' };
    if (tab === 'items') {
      const cat = item.category || '';
      if (cat === 'Potions') return { ch: '!', color: '#f87171' };
      if (cat === 'Scrolls') return { ch: '?', color: '#e8eef7' };
      if (cat === 'Rings') return { ch: '=', color: '#f5c542' };
      if (cat === 'Amulets') return { ch: '"', color: '#c084fc' };
      if (cat === 'Wands') return { ch: '-', color: '#38bdf8' };
      if (cat === 'Staves') return { ch: '_', color: '#fbbf24' };
      if (cat === 'Rods') return { ch: '-', color: '#34d399' };
      if (cat === 'Spellbooks') return { ch: '?', color: '#c084fc' };
      return { ch: ',', color: '#34d399' };
    }
    if (tab === 'egos') {
      return { ch: '+', color: item.crawlband_new ? '#38bdf8' : '#f5c542' };
    }
    if (tab === 'builds') {
      if (item._kind === 'Class' || item._kind === 'Background') return { ch: '@', color: '#38bdf8' };
      return { ch: '@', color: item.group === 'Monster' ? '#c084fc' : '#f5c542' };
    }
    if (tab === 'spells') {
      return { ch: '*', color: '#bda4f5' };
    }
    return { ch: '*', color: '#f5c542' };
  }

  /* ------------------------------------------------------------------------
     Spoiler Banner & Tabs & Commentary
     ------------------------------------------------------------------------ */

  function renderTabs() {
    els.tabs.innerHTML = '';
    activeTabs().forEach((t) => {
      const btn = el('button', 'tab-btn' + (state.tab === t.id ? ' active' : ''));
      btn.type = 'button';
      btn.setAttribute('role', 'tab');
      btn.setAttribute('aria-selected', state.tab === t.id ? 'true' : 'false');
      btn.appendChild(el('span', '', t.label));

      if (state.summary && state.summary.counts) {
        let countText = '';
        if (t.id === 'builds' && state.game === 'crawlband') {
          countText = state.summary.counts.races + '+' + state.summary.counts.classes;
        } else if (state.summary.counts[t.countKey] !== undefined) {
          countText = Number(state.summary.counts[t.countKey]).toLocaleString('en-US');
        }
        if (countText) btn.appendChild(el('span', 'tab-count', countText));
      }

      btn.addEventListener('click', () => {
        switchTab(t.id, true);
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('catalog_tab', state.game + ':' + t.id);
      });
      els.tabs.appendChild(btn);
    });
  }

  function renderSpoilerBar() {
    const unlocked = state.spoilersRevealed;
    els.spoilerBar.classList.toggle('spoilers-unlocked', unlocked);
    els.spoilerStatus.textContent = unlocked
      ? 'Spoilers: REVEALED (Full Veteran Mode)'
      : 'Spoiler Shield: ON (New-Player Safe)';
    els.spoilerBadge.className = 'badge ' + (unlocked ? 'badge-amber' : 'badge-emerald');
    els.spoilerBadge.textContent = unlocked ? 'SPOILERS ON' : 'SAFE MODE';

    const comm = getTabCommentary(state.tab);
    els.spoilerNote.textContent = (comm && comm.spoiler_note)
      ? comm.spoiler_note
      : (state.game === 'frogcrawl'
        ? 'Depths+, Extended, Post-Zot Throne of Chaos bosses, and late Artifact Sets are safely masked until clicked or unlocked.'
        : 'Fixed artifacts, uniques, DL 51+ monsters, and endgame dungeon guardians are safely masked until clicked or unlocked.');

    els.spoilerToggle.textContent = unlocked ? 'Re-Enable Spoiler Shield' : 'Reveal All Spoilers';
  }

  function activeSubgroupKey() {
    if (state.tab === 'weapons' && state.weaponCat !== 'All') return state.weaponCat;
    if (state.tab === 'armor' && state.armorSlot !== 'All') return state.armorSlot;
    if (state.tab === 'items' && state.itemCat !== 'All') return state.itemCat;
    if (state.tab === 'artifacts' && state.artifactTier !== 'All') return state.artifactTier;
    if (state.tab === 'monsters' && state.monFamily !== 'All') return state.monFamily;
    if (state.tab === 'builds') {
      if (state.buildBadge !== 'All') return state.buildBadge;
      if (state.buildView === 'Standard Races') return 'Standard';
      if (state.buildView === 'Monster Races') return 'Monster';
    }
    return null;
  }

  function renderCommentary() {
    const comm = getTabCommentary(state.tab);
    if (!comm) {
      els.commentary.classList.add('hidden');
      return;
    }
    els.commentary.classList.remove('hidden');
    els.commentary.innerHTML = '';

    const head = el('div', 'commentary-head');
    const left = el('div');
    left.appendChild(el('h2', '', comm.title || ''));
    if (comm.subtitle) left.appendChild(el('p', 'commentary-subtitle', comm.subtitle));
    head.appendChild(left);
    els.commentary.appendChild(head);

    const introText = comm.intro || comm.summary;
    if (introText) {
      const introWrap = el('div', 'commentary-intro');
      const paras = Array.isArray(introText) ? introText : [introText];
      paras.forEach((p) => introWrap.appendChild(el('p', '', p)));
      els.commentary.appendChild(introWrap);
    }

    const subKey = activeSubgroupKey();
    if (subKey && comm.subgroups && comm.subgroups[subKey]) {
      const subBox = el('div', 'commentary-subgroup');
      const strong = el('strong', '', subKey + ': ');
      subBox.appendChild(strong);
      subBox.appendChild(document.createTextNode(comm.subgroups[subKey]));
      els.commentary.appendChild(subBox);
    }

    if (Array.isArray(comm.pro_tips) && comm.pro_tips.length > 0) {
      const details = el('details', 'commentary-tips');
      const summary = el('summary', '', 'CrawlBand Veteran Pro Tips (' + comm.pro_tips.length + ')');
      details.appendChild(summary);
      const ul = el('ul');
      comm.pro_tips.forEach((tip) => ul.appendChild(el('li', '', tip)));
      details.appendChild(ul);
      els.commentary.appendChild(details);
    }
  }

  /* ------------------------------------------------------------------------
     Filter Toolbar Builder (Per-Tab Smart Controls)
     ------------------------------------------------------------------------ */

  function makePillGroup(options, currentVal, onSelect) {
    const row = el('div', 'filter-pills');
    options.forEach((opt) => {
      const val = typeof opt === 'string' ? opt : opt.value;
      const lbl = typeof opt === 'string' ? opt : opt.label;
      const btn = el('button', 'pill-btn' + (currentVal === val ? ' active' : ''), lbl);
      btn.type = 'button';
      btn.addEventListener('click', () => {
        onSelect(val);
        state.page = 1;
        renderFilters();
        renderCommentary();
        renderActiveContent();
      });
      row.appendChild(btn);
    });
    return row;
  }

  function makeSelect(options, currentVal, ariaLabel, onChange) {
    const sel = el('select', 'filter-select');
    sel.setAttribute('aria-label', ariaLabel);
    options.forEach((opt) => {
      const o = document.createElement('option');
      o.value = typeof opt === 'string' ? opt : opt.value;
      o.textContent = typeof opt === 'string' ? opt : opt.label;
      if (o.value === currentVal) o.selected = true;
      sel.appendChild(o);
    });
    sel.addEventListener('change', () => {
      onChange(sel.value);
      state.page = 1;
      renderCommentary();
      renderActiveContent();
    });
    return sel;
  }

  function makeCheckbox(label, checked, onChange) {
    const wrap = el('label', 'filter-check');
    const cb = document.createElement('input');
    cb.type = 'checkbox';
    cb.checked = checked;
    cb.addEventListener('change', () => {
      onChange(cb.checked);
      state.page = 1;
      renderActiveContent();
    });
    wrap.appendChild(cb);
    wrap.appendChild(el('span', '', label));
    return wrap;
  }

  function renderFilters() {
    els.filtersDynamic.innerHTML = '';
    const data = state.cache.get(cacheKey(state.tab));

    if (state.tab === 'weapons') {
      els.filtersDynamic.appendChild(
        makePillGroup(
          ['All', 'Blades', 'Blunt & Hafted', 'Polearms', 'Launchers', 'Ammunition'],
          state.weaponCat,
          (v) => { state.weaponCat = v; }
        )
      );
      els.sortSlot.innerHTML = '';
      els.sortSlot.appendChild(
        makeSelect(
          [
            { value: 'depth', label: 'Sort: Depth' },
            { value: 'name', label: 'Sort: Name' },
            { value: 'weight', label: 'Sort: Weight (Heavy)' }
          ],
          state.weaponSort,
          'Sort weapons',
          (v) => { state.weaponSort = v; }
        )
      );
      return;
    }

    if (state.tab === 'armor') {
      els.filtersDynamic.appendChild(
        makePillGroup(
          ['All', 'Body Armor', 'Dragon Scale Mail', 'Shields', 'Cloaks', 'Helms & Crowns', 'Gloves', 'Boots'],
          state.armorSlot,
          (v) => { state.armorSlot = v; }
        )
      );
      els.sortSlot.innerHTML = '';
      els.sortSlot.appendChild(
        makeSelect(
          [
            { value: 'depth', label: 'Sort: Depth' },
            { value: 'ac', label: 'Sort: Base AC' },
            { value: 'name', label: 'Sort: Name' }
          ],
          state.armorSort,
          'Sort armor',
          (v) => { state.armorSort = v; }
        )
      );
      return;
    }

    if (state.tab === 'items') {
      if (state.game === 'frogcrawl') {
        els.sortSlot.innerHTML = '';
        return;
      }
      els.filtersDynamic.appendChild(
        makePillGroup(
          ['All', 'Potions', 'Scrolls', 'Mushrooms & Provisions', 'Rings', 'Amulets', 'Wands', 'Staves', 'Rods', 'Spellbooks', 'Lights & Utility'],
          state.itemCat,
          (v) => { state.itemCat = v; }
        )
      );
      els.sortSlot.innerHTML = '';
      els.sortSlot.appendChild(
        makeCheckbox('CrawlBand Notes Only', state.itemNotesOnly, (v) => { state.itemNotesOnly = v; })
      );
      return;
    }

    if (state.tab === 'artifacts') {
      const isFrog = state.game === 'frogcrawl';
      els.filtersDynamic.appendChild(
        makePillGroup(
          isFrog
            ? [
                { value: 'All', label: 'All Artifacts (149)' },
                { value: 'set', label: 'FrogCrawl Sets (12 pcs)' }
              ]
            : [
                { value: 'All', label: 'All Tiers' },
                { value: 'set', label: 'CrawlBand Sets (13 pcs)' },
                { value: 'early', label: 'Early (DL 1-25)' },
                { value: 'mid', label: 'Mid (DL 26-50)' },
                { value: 'deep', label: 'Deep (DL 51-80)' },
                { value: 'endgame', label: 'Endgame (DL 81+)' }
              ],
          state.artifactTier,
          (v) => { state.artifactTier = v; }
        )
      );
      els.sortSlot.innerHTML = '';
      return;
    }

    if (state.tab === 'egos') {
      els.filtersDynamic.appendChild(
        makePillGroup(
          [
            { value: 'All', label: 'All Egos' },
            { value: 'new', label: 'New in CrawlBand (9)' },
            { value: 'standard', label: 'Standard' },
            { value: 'rare', label: 'Rare / Endgame' }
          ],
          state.egoMode,
          (v) => { state.egoMode = v; }
        )
      );
      const slotSet = new Set();
      if (Array.isArray(data)) {
        data.forEach((e) => (e.slots || []).forEach((s) => slotSet.add(s)));
      }
      const slotOpts = ['All'].concat(Array.from(slotSet).sort());
      els.sortSlot.innerHTML = '';
      els.sortSlot.appendChild(
        makeSelect(
          slotOpts.map((s) => ({ value: s, label: s === 'All' ? 'All Slots' : 'Slot: ' + s })),
          state.egoSlot,
          'Filter ego slot',
          (v) => { state.egoSlot = v; }
        )
      );
      return;
    }

    if (state.tab === 'monsters') {
      const isFrog = state.game === 'frogcrawl';
      const families = isFrog
        ? ['All', 'Natural', 'Undead', 'Demonic', 'Nonliving', 'Holy', 'Plant']
        : [
            'All', 'CrawlBand Tactical', 'Dragons', 'Demons', 'Undead', 'Giants & Trolls',
            'Humanoids', 'Animals & Beasts', 'Constructs & Golems', 'Elementals & Vortices',
            'Spiders & Insects', 'Jellies & Molds', 'Pantheon Deities', 'Other'
          ];
      els.filtersDynamic.appendChild(
        makePillGroup(
          isFrog
            ? [
                { value: 'All', label: 'All HD Tiers' },
                { value: 'Early (HD 1-8)', label: 'Early (HD 1-8)' },
                { value: 'Mid (HD 9-16)', label: 'Mid (HD 9-16)' },
                { value: 'Deep (HD 17+)', label: 'Deep (HD 17+)' }
              ]
            : [
                { value: 'All', label: 'All Depths' },
                { value: 'early', label: 'Early (DL 1-20)' },
                { value: 'mid', label: 'Mid (DL 21-50)' },
                { value: 'deep', label: 'Deep (DL 51-80)' },
                { value: 'endgame', label: 'Endgame (DL 81+)' }
              ],
          state.monBand,
          (v) => { state.monBand = v; }
        )
      );
      els.filtersDynamic.appendChild(
        makePillGroup(
          isFrog
            ? ['All', 'flies', 'fighter', 'archer', 'speaks', 'see_invis', 'invis']
            : ['All', 'Wind-Up Beam', 'Slot-Suppress', 'Summoner', 'Breather', 'Spellcaster', 'Aura', 'Unique'],
          state.monTrait,
          (v) => { state.monTrait = v; }
        )
      );
      els.sortSlot.innerHTML = '';
      els.sortSlot.appendChild(
        makeSelect(
          families.map((f) => ({ value: f, label: f === 'All' ? ('All Families (' + (families.length - 1) + ')') : f })),
          state.monFamily,
          'Filter monster family',
          (v) => { state.monFamily = v; }
        )
      );
      els.sortSlot.appendChild(
        makeSelect(
          [
            { value: 'level', label: isFrog ? 'Sort: Hit Dice' : 'Sort: Depth' },
            { value: 'xp', label: 'Sort: XP' },
            { value: 'name', label: 'Sort: Name' }
          ],
          state.monSort,
          'Sort monsters',
          (v) => { state.monSort = v; }
        )
      );
      els.sortSlot.appendChild(
        makeCheckbox('Uniques Only', state.monUniquesOnly, (v) => { state.monUniquesOnly = v; })
      );
      if (!isFrog) {
        els.sortSlot.appendChild(
          makeCheckbox('New in CrawlBand', state.monNewOnly, (v) => { state.monNewOnly = v; })
        );
      }
      return;
    }

    if (state.tab === 'dungeons') {
      if (state.game === 'frogcrawl') {
        els.filtersDynamic.appendChild(
          makePillGroup(
            ['All', 'Core Spine', 'Frog Branch', 'DCSS Branch', 'Timed Portal', 'God Pocket'],
            state.branchCat,
            (v) => { state.branchCat = v; }
          )
        );
      }
      els.sortSlot.innerHTML = '';
      return;
    }

    if (state.tab === 'spells') {
      const schoolSet = new Set();
      (data || []).forEach((sp) => {
        (sp.schools || []).forEach((sc) => {
          const clean = String(sc || '').trim();
          if (clean) schoolSet.add(clean);
        });
      });
      const schools = ['All'].concat(Array.from(schoolSet).sort());
      els.filtersDynamic.appendChild(
        makePillGroup(schools, state.spellSchool, (v) => { state.spellSchool = v; })
      );
      els.sortSlot.innerHTML = '';
      els.sortSlot.appendChild(
        makeSelect(
          [
            { value: 'level', label: 'Sort: Spell Level' },
            { value: 'name', label: 'Sort: Name' },
            { value: 'power', label: 'Sort: Power Cap' }
          ],
          state.spellSort,
          'Sort spells',
          (v) => { state.spellSort = v; }
        )
      );
      return;
    }

    if (state.tab === 'builds') {
      const viewOpts = state.game === 'frogcrawl'
        ? ['All', 'Species', 'Personalities', 'Backgrounds']
        : ['All', 'Standard Races', 'Monster Races', 'Classes'];
      els.filtersDynamic.appendChild(
        makePillGroup(
          viewOpts,
          state.buildView,
          (v) => { state.buildView = v; }
        )
      );
      els.filtersDynamic.appendChild(
        makePillGroup(
          ['All', 'Starter', 'Exotic', 'Challenge', 'Monster'],
          state.buildBadge,
          (v) => { state.buildBadge = v; }
        )
      );
      els.sortSlot.innerHTML = '';
    }
  }

  /* ------------------------------------------------------------------------
     Featured Multi-Piece Artifact Sets Banner (Artifacts Tab)
     ------------------------------------------------------------------------ */

  function normalizeSetBonuses(setObj) {
    if (Array.isArray(setObj.bonuses) && setObj.bonuses.length) return setObj.bonuses;
    const list = [];
    if (setObj.bonus_2pc) list.push({ count: 2, text: setObj.bonus_2pc });
    if (setObj.bonus_3pc) list.push({ count: 3, text: setObj.bonus_3pc });
    if (setObj.bonus_4pc) list.push({ count: 4, text: setObj.bonus_4pc });
    return list;
  }

  function renderSetsShowcase(sets, allArtifacts) {
    els.setsShowcase.innerHTML = '';
    if (state.tab !== 'artifacts' || !Array.isArray(sets) || sets.length === 0) {
      els.setsShowcase.classList.add('hidden');
      return;
    }
    els.setsShowcase.classList.remove('hidden');

    sets.forEach((setObj, idx) => {
      const sid = setObj.set_id !== undefined ? setObj.set_id : (setObj.id !== undefined ? setObj.id : idx);
      const setKey = 'set:' + sid;
      const hidden = isEntrySpoilerHidden('artifacts', setKey, true);
      const card = el('div', 'set-card' + (hidden ? ' spoiler-redacted' : ''));

      const head = el('div', 'set-card-head');
      head.appendChild(el('h3', '', hidden ? 'Multi-Piece Artifact Set #' + (idx + 1) : setObj.name));
      head.appendChild(el('span', 'badge badge-violet', (setObj.pieces ? setObj.pieces.length : 0) + '-Piece Set'));
      card.appendChild(head);

      if (hidden) {
        const p = el('p', 'spoiler-blur-hint', 'Set name, piece list, and tiered set bonuses are shielded.');
        card.appendChild(p);
        const btn = el('button', 'btn btn-secondary btn-sm', '[Spoiler -- Click to Reveal Set]');
        btn.type = 'button';
        btn.addEventListener('click', () => {
          state.revealedKeys.add(state.game + ':artifacts:' + setKey);
          renderSetsShowcase(sets, allArtifacts);
        });
        card.appendChild(btn);
      } else {
        const comm = state.commentary && state.commentary.artifacts && state.commentary.artifacts.subgroups;
        if (comm && comm[setObj.name]) {
          card.appendChild(el('p', 'entry-sub', comm[setObj.name]));
        }
        const piecesRow = el('div', 'set-pieces-row');
        (setObj.pieces || []).forEach((rawPc) => {
          const isStr = typeof rawPc === 'string';
          const matched = isStr
            ? (allArtifacts || []).find((a) => a.enum === rawPc)
            : (allArtifacts || []).find((a) => a.id === rawPc.id);
          const pcName = isStr
            ? (matched ? matched.name : rawPc.replace(/^UNRAND_/, '').replace(/_/g, ' '))
            : rawPc.name;
          const pcSprite = matched ? matched.sprite : (!isStr ? rawPc.sprite : null);

          const chip = el('button', 'set-piece-chip');
          chip.type = 'button';
          chip.appendChild(makeSpriteBox(pcSprite, { ch: '*', color: '#c084fc' }, 'sprite-box-sm'));
          chip.appendChild(el('span', '', pcName));
          chip.addEventListener('click', () => {
            if (matched) {
              state.revealedKeys.add(state.game + ':artifacts:' + matched.id);
              openDetailModal('artifacts', matched);
            }
          });
          piecesRow.appendChild(chip);
        });
        card.appendChild(piecesRow);

        const ul = el('ul', 'set-bonuses-list');
        normalizeSetBonuses(setObj).forEach((b) => {
          const li = el('li');
          li.appendChild(el('strong', '', b.count + '-Piece: '));
          li.appendChild(document.createTextNode(b.text));
          ul.appendChild(li);
        });
        card.appendChild(ul);
      }

      els.setsShowcase.appendChild(card);
    });
  }

  /* ------------------------------------------------------------------------
     Filtering & Card Rendering
     ------------------------------------------------------------------------ */

  function matchesQuery(q, fields) {
    if (!q) return true;
    for (let i = 0; i < fields.length; i += 1) {
      const val = fields[i];
      if (!val) continue;
      if (Array.isArray(val)) {
        for (let j = 0; j < val.length; j += 1) {
          if (String(val[j]).toLowerCase().indexOf(q) !== -1) return true;
        }
      } else if (String(val).toLowerCase().indexOf(q) !== -1) {
        return true;
      }
    }
    return false;
  }

  function getFilteredItems(data) {
    const q = state.query.trim().toLowerCase();

    if (state.tab === 'weapons') {
      let arr = data.filter((w) => {
        if (state.weaponCat !== 'All' && w.category !== state.weaponCat) return false;
        return matchesQuery(q, [w.name, w.category, w.damage, w.flags, w.desc]);
      });
      arr = arr.slice();
      if (state.weaponSort === 'name') arr.sort((a, b) => a.name.localeCompare(b.name));
      else if (state.weaponSort === 'weight') arr.sort((a, b) => (b.weight || 0) - (a.weight || 0));
      else arr.sort((a, b) => (a.depth || 0) - (b.depth || 0) || a.name.localeCompare(b.name));
      return arr;
    }

    if (state.tab === 'armor') {
      let arr = data.filter((a) => {
        if (state.armorSlot !== 'All' && a.slot !== state.armorSlot) return false;
        return matchesQuery(q, [a.name, a.slot, a.flags, a.desc]);
      });
      arr = arr.slice();
      if (state.armorSort === 'name') arr.sort((a, b) => a.name.localeCompare(b.name));
      else if (state.armorSort === 'ac') arr.sort((a, b) => (b.ac || 0) - (a.ac || 0));
      else arr.sort((a, b) => (a.depth || 0) - (b.depth || 0) || a.name.localeCompare(b.name));
      return arr;
    }

    if (state.tab === 'items') {
      return data.filter((it) => {
        if (state.itemCat !== 'All' && it.category !== state.itemCat) return false;
        if (state.itemNotesOnly && !it.crawlband_note && !it.notes) return false;
        return matchesQuery(q, [it.name, it.category, it.flags, it.desc, it.notes, it.crawlband_note]);
      });
    }

    if (state.tab === 'artifacts') {
      const list = data.items || [];
      return list.filter((art) => {
        if (state.artifactTier !== 'All' && art.tier !== state.artifactTier) return false;
        return matchesQuery(q, [art.name, art.slot, art.tier, art.set_name, art.flags, art.desc]);
      });
    }

    if (state.tab === 'egos') {
      return data.filter((eg) => {
        if (state.egoMode === 'new' && !eg.crawlband_new) return false;
        if (state.egoMode === 'standard' && (eg.spoiler || eg.crawlband_new)) return false;
        if (state.egoMode === 'rare' && !eg.spoiler) return false;
        if (state.egoSlot !== 'All' && !(eg.slots || []).includes(state.egoSlot)) return false;
        return matchesQuery(q, [eg.name, eg.slots, eg.flags, eg.desc]);
      });
    }

    if (state.tab === 'monsters') {
      let arr = data.filter((m) => {
        if (state.monFamily !== 'All' && m.family !== state.monFamily) return false;
        if (state.monBand !== 'All' && m.depth_band !== state.monBand) return false;
        if (state.monTrait !== 'All' && !(m.traits || []).includes(state.monTrait)) return false;
        if (state.monUniquesOnly && !m.unique) return false;
        if (state.monNewOnly && !m.crawlband_new) return false;
        return matchesQuery(q, [m.name, m.family, m.traits, m.flags, m.spells, m.desc]);
      });
      arr = arr.slice();
      if (state.monSort === 'name') arr.sort((a, b) => a.name.localeCompare(b.name));
      else if (state.monSort === 'xp') arr.sort((a, b) => (b.xp || 0) - (a.xp || 0));
      else arr.sort((a, b) => (a.level || 0) - (b.level || 0) || a.name.localeCompare(b.name));
      return arr;
    }

    if (state.tab === 'dungeons') {
      const filtered = data.filter((d) => {
        if (state.game === 'frogcrawl' && state.branchCat !== 'All' && d.category !== state.branchCat) return false;
        return matchesQuery(q, [d.name, d.category, d.tier, d.origin, d.release, d.parent, d.rune, d.hint, d.reward, d.guardian_name, d.artifact_name]);
      }).slice();
      if (state.game === 'frogcrawl') {
        filtered.sort((a, b) =>
          (a.category_order ?? 9) - (b.category_order ?? 9) ||
          (a.min_depth || 0) - (b.min_depth || 0) ||
          a.name.localeCompare(b.name)
        );
      } else {
        filtered.sort((a, b) => (a.min_depth || 0) - (b.min_depth || 0) || (a.max_depth || 0) - (b.max_depth || 0));
      }
      return filtered;
    }

    if (state.tab === 'spells') {
      let arr = data.filter((sp) => {
        if (state.spellSchool !== 'All' && !(sp.schools || []).some((sc) => String(sc || '').trim() === state.spellSchool)) return false;
        return matchesQuery(q, [sp.name, sp.enum, sp.schools, sp.desc]);
      });
      arr = arr.slice();
      if (state.spellSort === 'name') arr.sort((a, b) => a.name.localeCompare(b.name));
      else if (state.spellSort === 'power') arr.sort((a, b) => (b.power_cap || 0) - (a.power_cap || 0));
      else arr.sort((a, b) => (a.level || 0) - (b.level || 0) || a.name.localeCompare(b.name));
      return arr;
    }

    if (state.tab === 'builds') {
      const combined = [];
      if (state.game === 'frogcrawl') {
        (data.races || []).forEach((r) => {
          const isPers = String(r.group || '').indexOf('Personality') !== -1;
          if (state.buildView === 'Species' && isPers) return;
          if (state.buildView === 'Personalities' && !isPers) return;
          if (state.buildView === 'Backgrounds') return;
          combined.push(Object.assign({ _kind: isPers ? 'Personality' : 'Species' }, r));
        });
        if (state.buildView === 'All' || state.buildView === 'Backgrounds') {
          (data.classes || []).forEach((c) => {
            combined.push(Object.assign({ _kind: 'Background', group: 'Background' }, c));
          });
        }
      } else {
        if (state.buildView === 'All' || state.buildView === 'Standard Races' || state.buildView === 'Monster Races') {
          (data.races || []).forEach((r) => {
            if (state.buildView === 'Standard Races' && r.group !== 'Standard') return;
            if (state.buildView === 'Monster Races' && r.group !== 'Monster') return;
            combined.push(Object.assign({ _kind: 'Race' }, r));
          });
        }
        if (state.buildView === 'All' || state.buildView === 'Classes') {
          (data.classes || []).forEach((c) => {
            combined.push(Object.assign({ _kind: 'Class', group: 'Class' }, c));
          });
        }
      }
      return combined.filter((b) => {
        if (state.buildBadge !== 'All' && b.badge !== state.buildBadge) return false;
        return matchesQuery(q, [b.name, b._kind, b.group, b.badge, b.desc]);
      });
    }

    return [];
  }

  function makeRedactedCard(tab, itemKey, safeTitle, safeSub, safeBadges) {
    const card = el('button', 'entry-card spoiler-redacted');
    card.type = 'button';

    const head = el('div', 'entry-head');
    const titleWrap = el('div', 'entry-title-wrap');
    titleWrap.appendChild(el('h3', 'entry-title', safeTitle));
    titleWrap.appendChild(el('div', 'entry-sub', safeSub));
    head.appendChild(titleWrap);
    card.appendChild(head);

    if (safeBadges && safeBadges.length) {
      const stats = el('div', 'entry-stats');
      safeBadges.forEach((b) => stats.appendChild(el('span', 'badge ' + b.cls, b.text)));
      card.appendChild(stats);
    }

    card.appendChild(el('span', 'spoiler-shield-stamp', '[Spoiler -- Click to Reveal]'));
    card.appendChild(el('div', 'spoiler-blur-hint', 'Protected by CrawlBand Spoiler Shield. Click once to uncover this entry.'));

    card.addEventListener('click', () => {
      state.revealedKeys.add(state.game + ':' + tab + ':' + itemKey);
      renderActiveContent();
    });
    return card;
  }

  function buildCard(tab, item) {
    // Dungeon cards stay browseable even under Spoiler Shield (only guardian/artifact redacted!)
    if (tab === 'dungeons') {
      const spoilerHidden = isEntrySpoilerHidden('dungeons', item.id, item.spoiler);
      const card = el('button', 'entry-card');
      card.type = 'button';

      const head = el('div', 'entry-head');
      head.appendChild(makeDualSpriteBox(item.floor_sprite, item.wall_sprite));
      const tw = el('div', 'entry-title-wrap');
      tw.appendChild(el('h3', 'entry-title', item.name));
      const subStr = item.rec_xl
        ? (item.parent + ' · ' + item.floors + 'F · ' + item.rec_xl)
        : ('DL ' + item.min_depth + ' - ' + item.max_depth);
      tw.appendChild(el('div', 'entry-sub', subStr));
      head.appendChild(tw);
      card.appendChild(head);

      if (item.category || item.origin || item.release || item.rune) {
        const metaBadges = el('div', 'entry-stats');
        if (item.category) {
          const catCls = item.category === 'Frog Branch' ? 'badge-frog'
            : item.category === 'Core Spine' ? 'badge-emerald'
            : item.category === 'Timed Portal' ? 'badge-amber'
            : item.category === 'God Pocket' ? 'badge-zot'
            : 'badge-slate';
          metaBadges.appendChild(el('span', 'badge ' + catCls, item.category));
        } else if (item.origin) {
          metaBadges.appendChild(el('span', 'badge ' + (item.origin === 'FROG' ? 'badge-frog' : 'badge-slate'), item.origin));
        }
        if (item.rune) metaBadges.appendChild(el('span', 'badge badge-zot', 'Rune: ' + item.rune));
        card.appendChild(metaBadges);
      }

      if (item.hint) {
        const p = el('p', 'entry-desc');
        p.appendChild(el('strong', '', 'Hint: '));
        p.appendChild(document.createTextNode(item.hint));
        card.appendChild(p);
      }
      if (item.reward) {
        card.appendChild(el('div', 'entry-note', 'Reward: ' + item.reward));
      }
      if (item.guardian_name || item.artifact_name) {
        if (spoilerHidden) {
          card.appendChild(el('span', 'spoiler-shield-stamp', '[Endgame Guardian/Artifact Shielded -- Click]'));
        } else {
          const stats = el('div', 'entry-stats');
          if (item.guardian_name) stats.appendChild(el('span', 'badge badge-crimson', 'Boss: ' + item.guardian_name));
          if (item.artifact_name) stats.appendChild(el('span', 'badge badge-gold', 'Loot: ' + item.artifact_name));
          card.appendChild(stats);
        }
      }

      card.addEventListener('click', () => {
        if (spoilerHidden) {
          state.revealedKeys.add(state.game + ':dungeons:' + item.id);
          renderActiveContent();
        } else {
          openDetailModal('dungeons', item);
        }
      });
      return card;
    }

    // Standard full-card Spoiler Shield for artifacts, deep/unique monsters, rare egos
    if (isEntrySpoilerHidden(tab, item.id, item.spoiler)) {
      if (tab === 'artifacts') {
        return makeRedactedCard(
          tab,
          item.id,
          item.set_name ? 'Set Artifact (' + item.slot + ')' : 'Fixed Artifact (' + item.slot + ')',
          'DL ' + item.depth + ' | Tier: ' + (item.tier || 'artifact'),
          [
            { cls: item.tier === 'set' ? 'badge-violet' : 'badge-gold', text: item.tier === 'set' ? 'Artifact Set' : 'Fixed Artifact' },
            { cls: 'badge-slate', text: item.slot }
          ]
        );
      }
      if (tab === 'monsters') {
        const lvlLbl = state.game === 'frogcrawl' ? 'HD ' : 'DL ';
        const badges = [
          { cls: 'badge-slate', text: item.family },
          { cls: 'badge-amber', text: lvlLbl + item.level }
        ];
        if (item.unique) badges.push({ cls: 'badge-gold', text: 'Unique' });
        if (item.crawlband_new) badges.push({ cls: 'badge-crimson', text: 'CrawlBand Tactical' });
        return makeRedactedCard(
          tab,
          item.id,
          (item.unique ? 'Unique ' : '') + item.family + ' Foe',
          (state.game === 'frogcrawl' ? 'Tier: ' : 'Depth Band: ') + item.depth_band + ' | ' + lvlLbl + item.level,
          badges
        );
      }
      if (tab === 'egos') {
        return makeRedactedCard(
          tab,
          item.id,
          'Rare Endgame Ego',
          'Slots: ' + (item.slots || []).join(', '),
          [{ cls: 'badge-amber', text: 'Rating +' + item.rating }]
        );
      }
    }

    // Revealed / Non-Spoiler Card
    let tierCls = '';
    if (tab === 'artifacts') tierCls = item.tier === 'set' ? ' tier-set' : ' tier-artifact';
    if (tab === 'egos' && item.crawlband_new) tierCls = ' tier-ego-new';
    if (tab === 'monsters' && item.crawlband_new) tierCls = ' tier-tactical';

    const card = el('button', 'entry-card' + tierCls);
    card.type = 'button';

    const head = el('div', 'entry-head');
    if (item.sprite) {
      head.appendChild(makeSpriteBox(item.sprite, asciiForItem(tab, item)));
    }
    const tw = el('div', 'entry-title-wrap');
    tw.appendChild(el('h3', 'entry-title', item.name));

    let subText = '';
    if (tab === 'weapons') subText = item.category + ' | DL ' + item.depth;
    else if (tab === 'armor') subText = item.slot + ' | DL ' + item.depth;
    else if (tab === 'items') subText = state.game === 'frogcrawl' ? (item.category || 'FrogCrawl Pantheon') : (item.category + ' | DL ' + item.depth);
    else if (tab === 'artifacts') subText = item.slot + ' | DL ' + item.depth + (item.set_name ? ' | ' + item.set_name : '');
    else if (tab === 'egos') subText = (item.slots || []).join(', ');
    else if (tab === 'monsters') subText = (state.game === 'frogcrawl' ? 'HD ' : 'DL ') + item.level + ' | ' + item.family + ' | Glyph "' + (item.char || '?') + '"';
    else if (tab === 'spells') subText = 'Level ' + item.level + ' Spell | Power Cap ' + (item.power_cap || 0);
    else if (tab === 'builds') subText = item._kind === 'Race' ? (item.group + ' Race') : (item._kind === 'Class' ? 'Playable Class' : (item.group || item._kind));
    tw.appendChild(el('div', 'entry-sub', subText));
    head.appendChild(tw);
    card.appendChild(head);

    // Compact Stat Chips & Badges
    const stats = el('div', 'entry-stats');
    if (tab === 'weapons') {
      if (item.damage) stats.appendChild(el('span', 'badge badge-cyan', item.damage));
      stats.appendChild(el('span', 'stat-chip', item.weight + ' lb'));
      if (item.cost) stats.appendChild(el('span', 'stat-chip', item.cost + ' Au'));
    } else if (tab === 'armor') {
      stats.appendChild(el('span', 'badge badge-cyan', 'AC ' + item.ac));
      stats.appendChild(el('span', 'stat-chip', item.weight + ' lb'));
      if (item.cost) stats.appendChild(el('span', 'stat-chip', item.cost + ' Au'));
    } else if (tab === 'items') {
      if (state.game === 'frogcrawl') {
        stats.appendChild(el('span', 'badge badge-emerald', 'Zero Piety Decay'));
        if (item.name === 'Pakellas') stats.appendChild(el('span', 'badge badge-frog', 'FrogCrawl Restoration'));
      } else {
        if (item.cost) stats.appendChild(el('span', 'stat-chip', item.cost + ' Au'));
        if (item.flags && item.flags.length) stats.appendChild(el('span', 'stat-chip', item.flags.length + ' flags'));
      }
    } else if (tab === 'artifacts') {
      if (item.tier === 'set') stats.appendChild(el('span', 'badge badge-violet', 'Artifact Set'));
      else stats.appendChild(el('span', 'badge badge-gold', item.tier));
      if (item.damage) stats.appendChild(el('span', 'stat-chip', item.damage));
      if (item.ac) stats.appendChild(el('span', 'stat-chip', '[' + item.ac + (item.to_a >= 0 ? ',+' + item.to_a : ',' + item.to_a) + ']'));
      if (item.to_h || item.to_d) stats.appendChild(el('span', 'stat-chip', '(' + (item.to_h >= 0 ? '+' : '') + item.to_h + ',' + (item.to_d >= 0 ? '+' : '') + item.to_d + ')'));
    } else if (tab === 'egos') {
      if (item.crawlband_new) stats.appendChild(el('span', 'badge badge-cyan', 'New in CrawlBand'));
      stats.appendChild(el('span', 'stat-chip', 'Rating +' + item.rating));
      if (item.flags && item.flags.length) stats.appendChild(el('span', 'stat-chip', item.flags.slice(0, 3).join(', ')));
    } else if (tab === 'monsters') {
      if (item.crawlband_new) stats.appendChild(el('span', 'badge badge-crimson', 'CrawlBand New'));
      if (item.unique) stats.appendChild(el('span', 'badge badge-gold', 'Unique'));
      stats.appendChild(el('span', 'stat-chip', 'HP ' + item.hp));
      stats.appendChild(el('span', 'stat-chip', 'AC ' + item.ac));
      stats.appendChild(el('span', 'stat-chip', 'Spd ' + item.speed));
      (item.traits || []).slice(0, 2).forEach((tr) => {
        if (tr === 'Unique') return;
        const cls = (tr === 'Wind-Up Beam' || tr === 'Slot-Suppress') ? 'badge-crimson' : 'badge-slate';
        stats.appendChild(el('span', 'badge ' + cls, tr));
      });
    } else if (tab === 'spells') {
      stats.appendChild(el('span', 'badge badge-zot', 'Lvl ' + item.level));
      (item.schools || []).forEach((sc) => {
        const clean = String(sc || '').trim();
        if (clean) stats.appendChild(el('span', 'badge badge-frog', clean));
      });
      if (item.power_cap) stats.appendChild(el('span', 'stat-chip', 'Cap ' + item.power_cap));
    } else if (tab === 'builds') {
      if (item.badge) stats.appendChild(el('span', 'badge ' + badgeClassFor(item.badge), item.badge));
      stats.appendChild(el('span', 'stat-chip', item._kind));
    }
    if (stats.children.length) card.appendChild(stats);

    if (item.crawlband_note) {
      card.appendChild(el('div', 'entry-note', item.crawlband_note));
    }
    if (item.desc) {
      card.appendChild(el('p', 'entry-desc', item.desc));
    }

    card.addEventListener('click', () => openDetailModal(tab, item));
    return card;
  }

  function renderPagination(totalItems, totalPages) {
    els.pagination.innerHTML = '';
    if (totalPages <= 1) return;

    const prev = el('button', 'btn btn-secondary btn-sm', 'Prev');
    prev.type = 'button';
    prev.disabled = state.page <= 1;
    prev.addEventListener('click', () => {
      state.page -= 1;
      renderActiveContent(true);
    });
    els.pagination.appendChild(prev);

    const info = el('span', 'badge badge-slate', 'Page ' + state.page + ' / ' + totalPages + ' (' + totalItems.toLocaleString('en-US') + ' matches)');
    els.pagination.appendChild(info);

    const next = el('button', 'btn btn-secondary btn-sm', 'Next');
    next.type = 'button';
    next.disabled = state.page >= totalPages;
    next.addEventListener('click', () => {
      state.page += 1;
      renderActiveContent(true);
    });
    els.pagination.appendChild(next);
  }

  function renderActiveContent(scrollTop) {
    const data = state.cache.get(cacheKey(state.tab));
    if (!data) return;

    if (state.tab === 'artifacts') {
      renderSetsShowcase(data.sets, data.items);
    } else {
      els.setsShowcase.classList.add('hidden');
      els.setsShowcase.innerHTML = '';
    }

    const filtered = getFilteredItems(data);
    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (state.page > totalPages) state.page = totalPages;

    const start = (state.page - 1) * PAGE_SIZE;
    const slice = filtered.slice(start, start + PAGE_SIZE);

    let shieldedCount = 0;
    filtered.forEach((it) => {
      if (isEntrySpoilerHidden(state.tab, it.id, it.spoiler)) shieldedCount += 1;
    });

    els.resultMeta.textContent =
      'Showing ' + (total === 0 ? 0 : start + 1) + '-' + Math.min(start + slice.length, total) +
      ' of ' + total.toLocaleString('en-US') + ' entries' +
      (shieldedCount > 0 ? ' (' + shieldedCount.toLocaleString('en-US') + ' shielded by Spoiler Shield)' : '');

    els.grid.innerHTML = '';
    if (slice.length === 0) {
      els.grid.appendChild(el('div', 'empty-state', 'No matching entries found. Try clearing your search query or switching filter pills.'));
    } else {
      const frag = document.createDocumentFragment();
      slice.forEach((item) => frag.appendChild(buildCard(state.tab, item)));
      els.grid.appendChild(frag);
    }

    renderPagination(total, totalPages);

    if (scrollTop && els.toolbar) {
      els.toolbar.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  /* ------------------------------------------------------------------------
     Rich Detail Modal
     ------------------------------------------------------------------------ */

  function addKv(grid, label, val) {
    if (val === undefined || val === null || val === '') return;
    const box = el('div', 'modal-kv');
    box.appendChild(el('span', 'modal-kv-label', label));
    box.appendChild(el('span', 'modal-kv-val', String(val)));
    grid.appendChild(box);
  }

  function openDetailModal(tab, item) {
    state.activeModalEntry = { tab, item };
    els.modalTitle.textContent = item.name;
    els.modalBody.innerHTML = '';

    const top = el('div', 'modal-detail-top');
    if (tab === 'dungeons') {
      top.appendChild(makeDualSpriteBox(item.floor_sprite, item.wall_sprite));
    } else if (item.sprite) {
      top.appendChild(makeSpriteBox(item.sprite, asciiForItem(tab, item), 'sprite-box-lg'));
    }

    const introRight = el('div');
    if (item.desc || item.notes) {
      introRight.appendChild(el('p', '', item.desc || item.notes));
    } else if (tab === 'dungeons' && item.hint) {
      introRight.appendChild(el('p', '', item.hint));
    }
    if (item.crawlband_note) {
      introRight.appendChild(el('div', 'entry-note', item.crawlband_note));
    }
    if (tab === 'dungeons' && item.reward) {
      introRight.appendChild(el('div', 'entry-note', 'Reward: ' + item.reward));
    }
    top.appendChild(introRight);
    els.modalBody.appendChild(top);

    const kv = el('div', 'modal-kv-grid');
    if (tab === 'weapons') {
      addKv(kv, 'Category', item.category);
      addKv(kv, 'Damage', item.damage);
      addKv(kv, 'Weight', item.weight + ' lb');
      addKv(kv, 'Depth', 'DL ' + item.depth);
      addKv(kv, 'Base Cost', item.cost + ' Au');
    } else if (tab === 'armor') {
      addKv(kv, 'Slot', item.slot);
      addKv(kv, 'Base AC', item.ac);
      addKv(kv, 'Weight', item.weight + ' lb');
      addKv(kv, 'Depth', 'DL ' + item.depth);
      addKv(kv, 'Base Cost', item.cost + ' Au');
    } else if (tab === 'items') {
      addKv(kv, 'Category', item.category);
      addKv(kv, 'Depth', 'DL ' + item.depth);
      addKv(kv, 'Base Cost', item.cost + ' Au');
    } else if (tab === 'artifacts') {
      addKv(kv, 'Slot', item.slot);
      addKv(kv, 'Tier', item.tier);
      addKv(kv, 'Depth', 'DL ' + item.depth);
      addKv(kv, 'Rarity', item.rarity);
      if (item.damage) addKv(kv, 'Damage', item.damage);
      if (item.ac) addKv(kv, 'AC', item.ac + ' (' + (item.to_a >= 0 ? '+' : '') + item.to_a + ')');
      if (item.to_h || item.to_d) addKv(kv, 'Combat', (item.to_h >= 0 ? '+' : '') + item.to_h + ' / ' + (item.to_d >= 0 ? '+' : '') + item.to_d);
      addKv(kv, 'Weight', item.weight + ' lb');
      if (item.set_name) addKv(kv, 'Artifact Set', item.set_name);
    } else if (tab === 'egos') {
      addKv(kv, 'Rating', '+' + item.rating);
      addKv(kv, 'CrawlBand New', item.crawlband_new ? 'Yes' : 'Classic');
      addKv(kv, 'Slots', (item.slots || []).join(', '));
    } else if (tab === 'monsters') {
      addKv(kv, state.game === 'frogcrawl' ? 'Hit Dice' : 'Depth', (state.game === 'frogcrawl' ? 'HD ' : 'DL ') + item.level + ' (' + item.depth_band + ')');
      addKv(kv, 'Family', item.family);
      addKv(kv, 'HP', item.hp);
      addKv(kv, 'AC', item.ac);
      addKv(kv, 'Speed', item.speed);
      addKv(kv, 'XP', Number(item.xp || 0).toLocaleString('en-US'));
      addKv(kv, 'Glyph', item.char);
      addKv(kv, 'Unique', item.unique ? 'Yes' : 'No');
    } else if (tab === 'dungeons') {
      if (state.game === 'frogcrawl') {
        addKv(kv, 'Category', item.category || item.origin);
        addKv(kv, 'Entrance', item.parent);
        addKv(kv, 'Floors', item.floors + (item.floors === 1 ? ' Floor' : ' Floors'));
        addKv(kv, 'Recommended XL', item.rec_xl);
        if (item.rune) addKv(kv, 'Rune', item.rune);
        if (item.guardian_name) addKv(kv, 'Guardian', item.guardian_name);
      } else {
        addKv(kv, 'Depth Range', 'DL ' + item.min_depth + ' - ' + item.max_depth);
        addKv(kv, 'Final Guardian', item.guardian_name || 'None');
        addKv(kv, 'Final Artifact', item.artifact_name || 'Random / None');
      }
    } else if (tab === 'spells') {
      addKv(kv, 'Spell Level', item.level);
      addKv(kv, 'Schools', (item.schools || []).map((sc) => String(sc || '').trim()).filter(Boolean).join(' / ') || 'None');
      addKv(kv, 'Power Cap', item.power_cap);
      addKv(kv, 'Enum', item.enum);
    } else if (tab === 'builds') {
      addKv(kv, 'Kind', item._kind);
      addKv(kv, 'Group', item.group);
      addKv(kv, 'Badge', item.badge || 'Standard');
    }
    if (kv.children.length) els.modalBody.appendChild(kv);

    // Artifact Set Bonuses inside modal
    if (tab === 'artifacts' && item.set_id !== null && item.set_id !== undefined) {
      const artData = state.cache.get(cacheKey('artifacts'));
      const setObj = artData && (artData.sets || []).find((s) => s.set_id === item.set_id || s.id === item.set_id);
      if (setObj) {
        els.modalBody.appendChild(el('div', 'modal-section-title', 'Artifact Set: ' + setObj.name));
        const ul = el('ul', 'set-bonuses-list');
        normalizeSetBonuses(setObj).forEach((b) => {
          const li = el('li');
          li.appendChild(el('strong', '', b.count + '-Piece: '));
          li.appendChild(document.createTextNode(b.text));
          ul.appendChild(li);
        });
        els.modalBody.appendChild(ul);
      }
    }

    // Monster Traits, Blows, Spells
    if (tab === 'monsters') {
      if (item.traits && item.traits.length) {
        els.modalBody.appendChild(el('div', 'modal-section-title', 'Tactical Traits'));
        const row = el('div', 'flag-list');
        item.traits.forEach((tr) => {
          const cls = (tr === 'Wind-Up Beam' || tr === 'Slot-Suppress') ? 'badge-crimson' : 'badge-cyan';
          row.appendChild(el('span', 'badge ' + cls, tr));
        });
        els.modalBody.appendChild(row);
      }
      if (item.blows && item.blows.length) {
        els.modalBody.appendChild(el('div', 'modal-section-title', 'Melee Blows'));
        const row = el('div', 'flag-list');
        item.blows.forEach((b) => row.appendChild(el('span', 'stat-chip', b)));
        els.modalBody.appendChild(row);
      }
      if (item.spells && item.spells.length) {
        els.modalBody.appendChild(el('div', 'modal-section-title', 'Spells & Abilities'));
        const row = el('div', 'flag-list');
        item.spells.forEach((s) => row.appendChild(el('span', 'stat-chip', s)));
        els.modalBody.appendChild(row);
      }
    }

    // Flags
    if (item.flags && item.flags.length) {
      els.modalBody.appendChild(el('div', 'modal-section-title', 'Flags & Properties (' + item.flags.length + ')'));
      const row = el('div', 'flag-list');
      item.flags.forEach((fl) => row.appendChild(el('span', 'stat-chip', fl)));
      els.modalBody.appendChild(row);
    }

    els.modal.classList.remove('hidden');
  }

  function closeDetailModal() {
    state.activeModalEntry = null;
    els.modal.classList.add('hidden');
  }

  /* ------------------------------------------------------------------------
     Tab Switching & Initialization
     ------------------------------------------------------------------------ */

  async function switchTab(tabId, updateHash) {
    const tabs = activeTabs();
    const tabMeta = tabs.find((t) => t.id === tabId) || tabs[0];
    state.tab = tabMeta.id;
    state.page = 1;

    if (updateHash) {
      try {
        const qs = state.game === 'frogcrawl' ? '?game=frogcrawl' : '';
        window.history.replaceState(null, '', window.location.pathname + qs + '#' + tabMeta.id);
      } catch (_) {
        // ignore
      }
    }

    renderTabs();
    renderSpoilerBar();
    renderCommentary();
    els.grid.innerHTML = '<div class="empty-state">Loading ' + tabMeta.label + '...</div>';

    try {
      await fetchJsonCached(cacheKey(tabMeta.id), tabMeta.file);
      renderFilters();
      renderActiveContent(false);
    } catch (err) {
      els.grid.innerHTML = '';
      els.grid.appendChild(el('div', 'empty-state', 'Failed to load ' + tabMeta.file + ': ' + err.message));
    }
  }

  function applyGameChrome() {
    const isFrog = state.game === 'frogcrawl';
    document.body.classList.toggle('theme-frogcrawl', isFrog);
    if (els.btnGameCrawlBand) {
      els.btnGameCrawlBand.classList.toggle('is-active', !isFrog);
      els.btnGameCrawlBand.setAttribute('aria-selected', !isFrog ? 'true' : 'false');
    }
    if (els.btnGameFrogCrawl) {
      els.btnGameFrogCrawl.classList.toggle('is-active', isFrog);
      els.btnGameFrogCrawl.setAttribute('aria-selected', isFrog ? 'true' : 'false');
    }
    if (els.topbarSwitchCrawlBand) els.topbarSwitchCrawlBand.classList.toggle('is-active', !isFrog);
    if (els.topbarSwitchFrogCrawl) els.topbarSwitchFrogCrawl.classList.toggle('is-active', isFrog);
    if (els.heroTitle) {
      els.heroTitle.textContent = isFrog
        ? 'FrogCrawl v1.4.0 Compendium'
        : 'CrawlBand Compendium & Catalog';
    }
    if (els.heroDesc) {
      els.heroDesc.textContent = isFrog
        ? 'Auto-generated directly from FrogCrawl v1.4.0 (DCSS 0.35.0 base: 57 branches / 19 Frog, 35 species incl. Possessor, 10 personalities, 32 backgrounds, 149 artifacts & 4 sets, 175 spells incl. 4 Mirror-Master spells, 705 monsters incl. Lucifer & Metatron, 28 gods incl. Bahamut & Tiamat) with Spoiler Shield and live F10 Tiles/ASCII.'
        : 'Generated directly from CrawlBand\'s live game tables (v7.3.pipari.5) with 100% mapped 32x32 CC0 sprites, curated veteran commentary, and a persistent Spoiler Shield.';
    }
    if (els.gameNote) {
      els.gameNote.textContent = isFrog
        ? 'Browsing FrogCrawl v1.4.0 Engine Data (Possessor, Bahamut & Tiamat, 4 Mirror Spells, Frog Hell/Heaven, all 6 tiers + Throne of Chaos).'
        : 'Browsing CrawlBand (FrogComposband + DCSS Ergonomics). Switch anytime with zero reload.';
    }
    const footerTitle = document.getElementById('catalog-footer-title');
    const footerDesc = document.getElementById('catalog-footer-desc');
    const footerSub = document.getElementById('catalog-footer-sub');
    if (footerTitle) footerTitle.textContent = isFrog ? 'FrogCrawl Compendium' : 'CrawlBand Compendium';
    if (footerDesc) {
      footerDesc.textContent = isFrog
        ? 'Auto-generated from FrogCrawl v1.4.0 engine data (DCSS 0.35.0 base)'
        : 'Auto-generated from live CrawlBand repo data (v7.3.pipari.5)';
    }
    if (footerSub) {
      footerSub.textContent = isFrog
        ? 'Sprites: DCSS 0.35.0 CC0-1.0 • Engine: GPL-2.0-or-later'
        : 'Sprites: DCSS 0.35.0 CC0-1.0 • Engine: GPL-2.0';
    }
  }

  async function switchGame(nextGame, updateUrl) {
    const target = nextGame === 'frogcrawl' ? 'frogcrawl' : 'crawlband';
    state.game = target;
    state.query = '';
    state.page = 1;
    state.buildView = 'All';
    state.buildBadge = 'All';
    state.branchCat = 'All';
    state.spellSchool = 'All';
    state.itemCat = 'All';
    state.monFamily = 'All';
    state.monBand = 'All';
    state.monTrait = 'All';
    if (els.search) els.search.value = '';

    applyGameChrome();

    const base = target === 'frogcrawl' ? 'data/frogcrawl/' : 'data/';
    try {
      const [summary, commentary] = await Promise.all([
        fetchJsonCached(cacheKey('summary'), base + 'summary.json').catch(() => null),
        fetchJsonCached(cacheKey('commentary'), base + 'commentary.json').catch(() => null)
      ]);
      state.summary = summary;
      state.commentary = commentary;
    } catch (_) {
      state.summary = null;
      state.commentary = null;
    }

    const tabs = activeTabs();
    const hashTab = (window.location.hash || '').replace(/^#/, '');
    const initialTab = tabs.some((t) => t.id === hashTab) ? hashTab : tabs[0].id;
    await switchTab(initialTab, updateUrl);
  }

  async function init() {
    els.tabs = document.getElementById('catalog-tabs');
    els.spoilerBar = document.getElementById('spoiler-bar');
    els.spoilerBadge = document.getElementById('spoiler-badge');
    els.spoilerStatus = document.getElementById('spoiler-status');
    els.spoilerNote = document.getElementById('spoiler-note');
    els.spoilerToggle = document.getElementById('spoiler-toggle');
    els.commentary = document.getElementById('commentary-box');
    els.setsShowcase = document.getElementById('sets-showcase');
    els.toolbar = document.getElementById('filter-toolbar');
    els.search = document.getElementById('catalog-search');
    els.sortSlot = document.getElementById('filter-sort-slot');
    els.filtersDynamic = document.getElementById('filters-dynamic');
    els.resultMeta = document.getElementById('catalog-meta');
    els.grid = document.getElementById('catalog-grid');
    els.pagination = document.getElementById('catalog-pagination');
    els.modal = document.getElementById('detail-modal');
    els.modalTitle = document.getElementById('detail-modal-title');
    els.modalBody = document.getElementById('detail-modal-body');
    els.modalClose = document.getElementById('detail-modal-close');
    els.btnGameCrawlBand = document.getElementById('btn-game-crawlband');
    els.btnGameFrogCrawl = document.getElementById('btn-game-frogcrawl');
    els.topbarSwitchCrawlBand = document.getElementById('topbar-switch-crawlband');
    els.topbarSwitchFrogCrawl = document.getElementById('topbar-switch-frogcrawl');
    els.heroTitle = document.getElementById('catalog-hero-title');
    els.heroDesc = document.getElementById('catalog-hero-desc');
    els.gameNote = document.getElementById('catalog-game-note');

    if (!els.tabs || !els.grid) return;

    if (els.btnGameCrawlBand) {
      els.btnGameCrawlBand.addEventListener('click', () => {
        if (state.game !== 'crawlband') {
          if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('game_switch', 'crawlband');
          switchGame('crawlband', true);
        }
      });
    }
    if (els.btnGameFrogCrawl) {
      els.btnGameFrogCrawl.addEventListener('click', () => {
        if (state.game !== 'frogcrawl') {
          if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('game_switch', 'frogcrawl');
          switchGame('frogcrawl', true);
        }
      });
    }

    // Spoiler toggle button
    els.spoilerToggle.addEventListener('click', () => {
      state.spoilersRevealed = !state.spoilersRevealed;
      saveSpoilerPref();
      renderSpoilerBar();
      renderActiveContent(false);
    });

    // Debounced live search
    let searchTimer = 0;
    els.search.addEventListener('input', () => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        state.query = els.search.value;
        state.page = 1;
        renderActiveContent(false);
      }, 120);
    });

    // Modal dismiss
    els.modalClose.addEventListener('click', closeDetailModal);
    els.modal.addEventListener('click', (e) => {
      if (e.target === els.modal) closeDetailModal();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !els.modal.classList.contains('hidden')) closeDetailModal();
    });

    // React to F10 Tiles <-> ASCII toggle across all visible cards & modal!
    window.addEventListener('crawlband:displaymode', () => rerenderVisibleSprites());

    let initialGame = 'crawlband';
    try {
      const params = new URLSearchParams(window.location.search || '');
      if ((params.get('game') || '').toLowerCase() === 'frogcrawl') {
        initialGame = 'frogcrawl';
      }
    } catch (_) {
      // default crawlband
    }

    await switchGame(initialGame, false);
  }

  document.addEventListener('DOMContentLoaded', init);
})();
