/* ==========================================================================
   Unified Hall of Fame (/ladder) & Morgue Inspector (/morgues) Controller
   - Strict CSP compliant (zero inline styles, zero element.style.* mutations)
   - Safe DOM construction (zero innerHTML on untrusted dump/API text)
   - Supports live Cloudflare D1/R2 API AND graceful live-proxy / offline mode
   ========================================================================== */

(function () {
  'use strict';

  const LOCAL_DUMP_STORAGE_KEY = 'crawlband_pending_morgue_v1';

  const SAMPLE_FROGCRAWL_MORGUE = [
    ' FrogCrawl version 1.4.0 (0.35.0-frogcrawl) character file.',
    '',
    '14829400 Pendragon the Chaos Sovereign (level 27, 294/294 HPs)',
    '             Began as a Draconian Mirror-Master on Dec 11, 2026.',
    '             Personality: Shrewd   World Preset: Curated Rotation',
    '             Was the Champion of Vehumet.',
    '             Escaped with the Orb and 15 runes of Zot!',
    '             Chaos Ascended (Serpent Slayer) — defeated The Serpent of Chaos in Throne of Chaos:2!',
    '',
    '             The game lasted 03:41:18 (68412 turns).',
    '',
    'Runes: 15/15 (bramble, crystal, frost, hoard, wyrm, sunken, eldritch, olympian, aesir, silver, golden, abyssal, demonic, decaying, gossamer)',
    'Branches Visited: Dungeon:12, Temple, Lair:4, Witch Wood:4, Snow Castle:4, Camelot:3, Vaults:4, Depths:4, Crystal Castle:3, Dragon\'s Lair:4, Olympus:3, R\'lyeh:4, Zot:5, Throne of Chaos:2',
    '',
    'A - the +9 Diamond Edge (weapon) {crystal, rC+, rElec, Will+}',
    'B - the Arkenstone of Thrain (amulet) {rF++, rC++, Will+, SInv, Light}',
    'C - +11 multi-hued dragon scales',
    '',
    '   Notes',
    'Turn   | Place              | Note',
    '--------------------------------------------------------------',
    ' 19840 | Camelot:3          | Defeated Arthur Pendragon; reforged staff at Reforge Anvil',
    ' 28110 | Witch Wood:4       | Got a bramble rune of Zot',
    ' 42910 | Crystal Castle:3   | Slain The Diamond Dragon; got a crystal rune of Zot',
    ' 64200 | Zot:5              | Unlocked the Chaos Gate into Throne of Chaos',
    ' 68190 | Throne of Chaos:2  | Vanquished The Serpent of Chaos! Chaos Ascended (Serpent Slayer)',
  ].join('\n');

  const SAMPLE_CRAWLBAND_DUMP = [
    '  [CrawlBand v1.3.3 (v7.3.pipari.5) Character Dump]',
    '',
    ' Name        : Apina               Age             114       STR!:  40',
    ' Race        : Beholder            Height           62       INT!:  40',
    ' Class       : Mirror-Master       Weight          120       DEX :  34',
    ' Personality : Shrewd              Status          Winner    CON :  36',
    '',
    ' Level      50    HP  980/980    SP 1240/1240    AU 4,820,100',
    ' Game Turns 182440   Player Turns 24890   Score: 8420500',
    '',
    ' You have won the game! The Serpent of Chaos lies defeated in Angband.',
    '',
    '  [Character Equipment]',
    ' a) The Mirror-Crystal Staff of Reflection (+15,+18) [+10] (+4 to INT)',
    ' b) The Ring of the Archmage (+5) {Set: Archmage (3/3)}',
    ' c) The Robe of the Void [2,+24] {rChaos, rNether, Telepathy}',
  ].join('\n');

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function formatNum(n) {
    const num = Number(n || 0);
    return Number.isFinite(num) ? num.toLocaleString('en-US') : '0';
  }

  function parseDumpClient(text) {
    const sample = String(text || '');
    const isFrog = /FrogCrawl|Dungeon Crawl Stone Soup|Runes:\s*\d+\/|Turns:\s*\d+/i.test(sample);
    const out = {
      game: isFrog ? 'frogcrawl' : 'crawlband',
      version: '',
      player: 'Wanderer',
      species: '',
      background: '',
      personality: '',
      world_preset: '',
      god: '',
      xl: 1,
      runes: 0,
      score: 0,
      turns: 0,
      outcome: 'death',
      victory_tier: '',
      killer: '',
      branch: '',
      rune_list: [],
      mode: 'standard',
      tainted: false,
      challenge: false,
    };

    const isSandboxTainted = /\*WIZ\*|\*EXPLORE\*|Entered\s+(?:wizard|explore)\s+mode|\[\s*SANDBOX\b|Wizard\s+Mode\s*[:=]\s*ON|You\s+cheated\s+death/i.test(sample);
    const isModifiedTainted = /\*MOD\*|\[\s*MODIFIED\b|frog_mod_tier\s*[:=]\s*(?:modified_op|overpowered|sandbox|[23])\b/i.test(sample);
    const isChallengeTagged = /\[\s*CHALLENGE\b|frog_mod_tier\s*[:=]\s*(?:challenge|1)\b/i.test(sample);
    out.tainted = isSandboxTainted || isModifiedTainted;
    out.challenge = !out.tainted && isChallengeTagged;

    if (isFrog) {
      const verM = sample.match(/(?:FrogCrawl|Dungeon Crawl Stone Soup)[^\n]*version\s+([^\s(]+)/i);
      if (verM) out.version = verM[1].trim();
      const scoreM = sample.match(/^(\d+)\s+([^\s(]+)\s+the\s+([^\n(]+?)\s*\(level\s+(\d+),/im);
      if (scoreM) {
        out.score = Number(scoreM[1]) || 0;
        out.player = scoreM[2].trim();
        out.xl = Number(scoreM[4]) || 1;
      }
      const begM = sample.match(/Began as an?\s+([^\n]+?)\s+on\s+/i);
      if (begM) {
        const parts = begM[1].trim().split(/\s+/);
        if (parts.length >= 2) {
          out.background = parts.slice(-1)[0];
          out.species = parts.slice(0, -1).join(' ');
        } else {
          out.species = begM[1].trim();
        }
      }
      const persM = sample.match(/Personality\s*[:=]\s*([A-Za-z-]+)/i);
      if (persM) out.personality = persM[1].trim();
      const presetM = sample.match(/World(?:\s+Preset)?\s*[:=]\s*([A-Za-z_ -]+?)(?=\s*\||\s{2,}|[,;\n]|$)/i);
      if (presetM) out.world_preset = presetM[1].trim();
      const godM = sample.match(/Was (?:the Champion|a High Priest|a Believer|a Follower|an Initiate|a Worshipper|a Servant)\s+of\s+([^.\n]+)/i)
        || sample.match(/Worshipped\s+([^.\n]+)/i);
      if (godM) out.god = godM[1].trim();
      const turnsM = sample.match(/(\d+)\s+turns\)/i) || sample.match(/Turns:\s*(\d+)/i);
      if (turnsM) out.turns = Number(turnsM[1]) || 0;
      const runesM = sample.match(/Runes:\s*(\d+)\/\d+\s*\(([^)]+)\)/i);
      if (runesM) {
        out.runes = Number(runesM[1]) || 0;
        out.rune_list = runesM[2].split(',').map((s) => s.trim()).filter(Boolean);
      } else {
        const r2 = sample.match(/(\d+)\s+runes?\s+of\s+Zot/i);
        if (r2) out.runes = Number(r2[1]) || 0;
      }
      if (/Chaos Ascended|Serpent Slayer/i.test(sample)) {
        out.outcome = 'win';
        out.victory_tier = 'Chaos Ascended (Serpent Slayer)';
      } else if (/Escaped with the Orb/i.test(sample)) {
        out.outcome = 'win';
        out.victory_tier = out.runes >= 15 ? 'Extended 15+ Victory' : '3-Rune Ascension';
      } else {
        const killM = sample.match(/(?:Slain|Killed|Blasted|Burned|Frozen|Poisoned|Smitten|Drained|Drowned|Succumbed)\s+by\s+([^\n(!]+)/i);
        if (killM) out.killer = killM[1].trim();
      }
    } else {
      const verM = sample.match(/\[CrawlBand\s+([^\]]+)\]/i);
      if (verM) out.version = verM[1].trim();
      const nameM = sample.match(/^\s*Name\s*:\s*([^\n]+)$/im);
      if (nameM) out.player = nameM[1].split(/\s{2,}/)[0].trim();
      const raceM = sample.match(/^\s*Race\s*:\s*([^\n]+)$/im);
      if (raceM) out.species = raceM[1].split(/\s{2,}/)[0].trim();
      const clsM = sample.match(/^\s*Class\s*:\s*([^\n]+)$/im);
      if (clsM) out.background = clsM[1].split(/\s{2,}/)[0].trim();
      const persM = sample.match(/^\s*Personality\s*[:=]\s*([^\n]+)$/im);
      if (persM) out.personality = persM[1].split(/\s{2,}/)[0].trim();
      const lvlM = sample.match(/\bLevel\s+(\d+)\b/i);
      if (lvlM) out.xl = Number(lvlM[1]) || 1;
      const turnM = sample.match(/Game\s+Turns\s+(\d+)/i) || sample.match(/Player\s+Turns\s+(\d+)/i);
      if (turnM) out.turns = Number(turnM[1]) || 0;
      const scoreM = sample.match(/\bScore\s*[:=]?\s*(\d+)/i);
      if (scoreM) out.score = Number(scoreM[1]) || 0;
      if (/You have won the game|Retired after winning|Status\s+Winner|Serpent of Chaos.*defeated/i.test(sample)) {
        out.outcome = 'win';
        out.victory_tier = 'CrawlBand Winner';
      } else {
        const killM = sample.match(/(?:Killed|Slain)\s+by\s+([^\n.]+)/i);
        if (killM) out.killer = killM[1].trim();
      }
    }
    if (out.tainted) {
      out.mode = 'sandbox';
    }
    return out;
  }

  /* ------------------------------------------------------------------------
     Page 1: Unified Hall of Fame (/ladder.html)
     ------------------------------------------------------------------------ */
  function initLadderPage() {
    const state = {
      game: 'frogcrawl',
      mode: 'all',
      preset: 'all',
      runs: [],
      liveGames: [],
      liveStatus: 'offline',
      storage: 'live-proxy',
    };

    try {
      const params = new URLSearchParams(window.location.search || '');
      if (params.get('game') === 'crawlband') state.game = 'crawlband';
      if (params.get('mode')) state.mode = params.get('mode');
    } catch (_) {
      // ignore
    }

    const els = {
      btnFrog: document.getElementById('btn-ladder-frogcrawl'),
      btnCB: document.getElementById('btn-ladder-crawlband'),
      topSwitchCB: document.getElementById('topbar-switch-crawlband'),
      topSwitchFrog: document.getElementById('topbar-switch-frogcrawl'),
      gameNote: document.getElementById('ladder-game-note'),
      liveTicker: document.getElementById('ladder-live-ticker'),
      liveDot: document.getElementById('ladder-live-dot'),
      liveText: document.getElementById('ladder-live-text'),
      liveGames: document.getElementById('ladder-live-games'),
      modePills: document.getElementById('ladder-mode-pills'),
      presetSlot: document.getElementById('ladder-preset-slot'),
      statusText: document.getElementById('ladder-status-text'),
      thRunes: document.getElementById('th-runes-col'),
      tbody: document.getElementById('ladder-tbody'),
      submitCard: document.getElementById('ladder-submit-card'),
      btnToggleSubmit: document.getElementById('btn-toggle-submit'),
      btnCloseSubmit: document.getElementById('btn-close-submit'),
      dropZone: document.getElementById('ladder-drop-zone'),
      fileInput: document.getElementById('ladder-file-input'),
      dumpText: document.getElementById('ladder-dump-text'),
      btnSubmitDump: document.getElementById('btn-submit-dump'),
      btnPreviewDump: document.getElementById('btn-preview-dump'),
      submitStatus: document.getElementById('ladder-submit-status'),
    };

    const MODES = {
      frogcrawl: [
        { id: 'all', label: 'All Standard Runs' },
        { id: 'standard', label: '3-Rune Standard' },
        { id: 'extended', label: 'Extended 15+' },
        { id: 'chaos', label: 'Chaos Ascended (Serpent Slayer)' },
        { id: 'sprint', label: '16 Sprints' },
        { id: 'sandbox', label: 'Custom / Sandbox' },
      ],
      crawlband: [
        { id: 'all', label: 'All Standard Runs' },
        { id: 'standard', label: 'Standard Campaign' },
        { id: 'sprint', label: '8 Sprints' },
        { id: 'sandbox', label: 'Custom / Sandbox' },
      ],
    };

    function renderFilters() {
      const isFrog = state.game === 'frogcrawl';
      document.body.classList.toggle('theme-frogcrawl', isFrog);
      if (els.btnFrog) {
        els.btnFrog.classList.toggle('is-active', isFrog);
        els.btnFrog.setAttribute('aria-selected', isFrog ? 'true' : 'false');
      }
      if (els.btnCB) {
        els.btnCB.classList.toggle('is-active', !isFrog);
        els.btnCB.setAttribute('aria-selected', !isFrog ? 'true' : 'false');
      }
      if (els.topSwitchFrog) els.topSwitchFrog.classList.toggle('is-active', isFrog);
      if (els.topSwitchCB) els.topSwitchCB.classList.toggle('is-active', !isFrog);
      if (els.liveTicker) els.liveTicker.classList.toggle('hidden', !isFrog);
      if (els.thRunes) els.thRunes.textContent = isFrog ? 'Runes' : 'Mode';
      if (els.gameNote) {
        els.gameNote.textContent = isFrog
          ? 'Showing FrogCrawl v1.4.0 WebTiles live runners & verified ascensions (Custom/Sandbox runs isolated cleanly).'
          : 'Showing CrawlBand Standard & Sprint runs (opt-in dump submissions).';
      }

      if (els.modePills) {
        els.modePills.innerHTML = '';
        (MODES[state.game] || MODES.frogcrawl).forEach((m) => {
          const btn = el('button', 'pill-btn' + (state.mode === m.id ? ' active' : ''), m.label);
          btn.type = 'button';
          btn.addEventListener('click', () => {
            state.mode = m.id;
            renderFilters();
            loadLadder();
          });
          els.modePills.appendChild(btn);
        });
      }

      if (els.presetSlot) {
        els.presetSlot.innerHTML = '';
        if (isFrog) {
          const sel = document.createElement('select');
          sel.className = 'filter-select';
          sel.setAttribute('aria-label', 'Filter by World Preset');
          [
            { value: 'all', label: 'World Preset: All' },
            { value: 'curated', label: 'Curated Rotation' },
            { value: 'frog_forward', label: 'Frog-Forward' },
            { value: 'grand_atlas', label: 'Grand Atlas' },
          ].forEach((opt) => {
            const o = document.createElement('option');
            o.value = opt.value;
            o.textContent = opt.label;
            if (opt.value === state.preset) o.selected = true;
            sel.appendChild(o);
          });
          sel.addEventListener('change', () => {
            state.preset = sel.value;
            loadLadder();
          });
          els.presetSlot.appendChild(sel);
        }
      }
    }

    function renderLiveStrip() {
      if (!els.liveGames || state.game !== 'frogcrawl') return;
      els.liveGames.innerHTML = '';
      if (state.liveStatus === 'online') {
        if (els.liveDot) els.liveDot.className = 'live-dot is-online';
        if (els.liveText) {
          els.liveText.textContent = state.liveGames.length > 0
            ? ('WebTiles Live — ' + state.liveGames.length + ' Active Runner' + (state.liveGames.length === 1 ? '' : 's') + ' (Spectate)')
            : 'WebTiles Live — frogcrawl.crawlband.org Ready for New Runs';
        }
        if (state.liveGames.length === 0) {
          els.liveGames.appendChild(el('div', 'live-empty-note', 'No public games descending right now — jump in as a 1-click Guest to claim the first Hall of Fame victory!'));
          return;
        }
        const grid = el('div', 'live-games-grid');
        state.liveGames.slice(0, 6).forEach((g) => {
          const a = el('a', 'live-game-card');
          a.href = g.watch_url || ('https://frogcrawl.crawlband.org/#watch-' + encodeURIComponent(g.user || ''));
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          const top = el('div', 'live-game-top');
          top.appendChild(el('strong', '', g.user || 'Wanderer'));
          top.appendChild(el('span', 'badge badge-frog', (g.char || 'DrFi') + ' · XL ' + (g.xl || 1)));
          a.appendChild(top);
          a.appendChild(el('div', 'live-game-meta', (g.place || 'D:1') + (g.god ? (' · ' + g.god) : '')));
          grid.appendChild(a);
        });
        els.liveGames.appendChild(grid);
      } else {
        if (els.liveDot) els.liveDot.className = 'live-dot is-staging';
        if (els.liveText) els.liveText.textContent = 'WebTiles Live Feed — frogcrawl.crawlband.org';
        els.liveGames.appendChild(el('div', 'live-empty-note', 'Live games stream here automatically when players descend on frogcrawl.crawlband.org.'));
      }
    }

    function renderTable() {
      if (!els.tbody) return;
      els.tbody.innerHTML = '';

      if (els.statusText) {
        if (state.storage === 'd1') {
          els.statusText.textContent = state.runs.length + ' recorded ' + (state.game === 'frogcrawl' ? 'FrogCrawl' : 'CrawlBand') + ' run(s) in Hall of Fame.';
        } else {
          els.statusText.textContent = state.game === 'frogcrawl'
            ? 'Live WebTiles Proxy Mode — active runs stream above; finished runs archive here once Cloudflare D1 + R2 are bound (see deploy/site/ladder_schema.sql).'
            : 'Opt-In Local Mode — submit any CrawlBand character dump below to parse & inspect immediately, or bind Cloudflare D1 + R2 to persist the community leaderboard.';
        }
      }

      if (!state.runs.length) {
        const tr = document.createElement('tr');
        const td = document.createElement('td');
        td.colSpan = 10;
        td.textContent = state.game === 'frogcrawl'
          ? 'No completed FrogCrawl runs archived in this category yet. Play live on frogcrawl.crawlband.org or inspect any local morgue in the Morgue Inspector!'
          : 'No CrawlBand runs archived yet. Play in /play, press C then f to export a character dump, and click "Submit Character Dump" above!';
        tr.appendChild(td);
        els.tbody.appendChild(tr);
        return;
      }

      state.runs.forEach((run, idx) => {
        const tr = document.createElement('tr');
        tr.appendChild(el('td', 'ladder-rank', '#' + (idx + 1)));

        const playerTd = document.createElement('td');
        playerTd.appendChild(el('strong', '', run.player || 'Wanderer'));
        if (run.verified) {
          playerTd.appendChild(document.createTextNode(' '));
          playerTd.appendChild(el('span', 'badge badge-emerald', 'Verified'));
        } else {
          playerTd.appendChild(document.createTextNode(' '));
          playerTd.appendChild(el('span', 'badge badge-slate', 'Self-Sub'));
        }
        tr.appendChild(playerTd);

        const buildStr = [run.species, run.background].filter(Boolean).join(' ')
          + (run.personality ? (' (' + run.personality + ')') : '');
        tr.appendChild(el('td', '', buildStr || 'Adventurer'));
        tr.appendChild(el('td', '', run.god || '—'));
        tr.appendChild(el('td', '', String(run.xl || 1)));
        tr.appendChild(el('td', '', state.game === 'frogcrawl' ? String(run.runes || 0) : (run.sprint_name || run.mode || 'Standard')));
        tr.appendChild(el('td', '', formatNum(run.turns)));
        tr.appendChild(el('td', '', formatNum(run.score)));

        const outTd = document.createElement('td');
        if (run.outcome === 'win') {
          const label = run.victory_tier === 'chaos_serpent_slayer'
            ? 'Chaos Ascended'
            : (run.victory_tier === 'extended' ? 'Extended Win' : 'Ascended');
          outTd.appendChild(el('span', 'badge ' + (run.victory_tier === 'chaos_serpent_slayer' ? 'badge-zot' : 'badge-emerald'), label));
        } else {
          outTd.appendChild(el('span', 'badge badge-crimson', run.killer ? ('Slain: ' + run.killer.slice(0, 28)) : 'Slain'));
        }
        tr.appendChild(outTd);

        const morgueTd = document.createElement('td');
        if (run.morgue_key) {
          const a = el('a', 'btn btn-quiet btn-sm', 'Inspect');
          a.href = '/morgues.html?id=' + encodeURIComponent(run.morgue_key);
          morgueTd.appendChild(a);
        } else {
          morgueTd.textContent = '—';
        }
        tr.appendChild(morgueTd);
        els.tbody.appendChild(tr);
      });
    }

    async function loadLadder() {
      const qs = new URLSearchParams({
        game: state.game,
        mode: state.mode,
        preset: state.preset,
        limit: '50',
      });
      try {
        const res = await fetch('/api/ladder?' + qs.toString(), { headers: { Accept: 'application/json' } });
        if (res.ok) {
          const data = await res.json();
          state.storage = data.storage || 'live-proxy';
          state.runs = Array.isArray(data.runs) ? data.runs : [];
          state.liveGames = Array.isArray(data.live_games) ? data.live_games : [];
          state.liveStatus = data.live_status || 'offline';
        }
      } catch (_) {
        state.storage = 'live-proxy';
        state.runs = [];
      }
      renderLiveStrip();
      renderTable();
    }

    function wireSubmitPanel() {
      if (els.btnToggleSubmit && els.submitCard) {
        els.btnToggleSubmit.addEventListener('click', () => {
          els.submitCard.classList.toggle('hidden');
        });
      }
      if (els.btnCloseSubmit && els.submitCard) {
        els.btnCloseSubmit.addEventListener('click', () => {
          els.submitCard.classList.add('hidden');
        });
      }

      function readDumpFile(file) {
        if (!file || !els.dumpText) return;
        const reader = new FileReader();
        reader.onload = () => {
          els.dumpText.value = String(reader.result || '').slice(0, 131072);
          if (els.submitStatus) els.submitStatus.textContent = 'Loaded "' + file.name + '" (' + els.dumpText.value.length.toLocaleString('en-US') + ' chars).';
        };
        reader.readAsText(file);
      }

      if (els.fileInput) {
        els.fileInput.addEventListener('change', () => {
          if (els.fileInput.files && els.fileInput.files[0]) readDumpFile(els.fileInput.files[0]);
        });
      }
      if (els.dropZone) {
        els.dropZone.addEventListener('dragover', (e) => {
          e.preventDefault();
          els.dropZone.classList.add('is-dragover');
        });
        els.dropZone.addEventListener('dragleave', () => els.dropZone.classList.remove('is-dragover'));
        els.dropZone.addEventListener('drop', (e) => {
          e.preventDefault();
          els.dropZone.classList.remove('is-dragover');
          if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
            readDumpFile(e.dataTransfer.files[0]);
          }
        });
      }

      if (els.btnPreviewDump && els.dumpText) {
        els.btnPreviewDump.addEventListener('click', () => {
          const text = els.dumpText.value.trim();
          if (!text) {
            if (els.submitStatus) els.submitStatus.textContent = 'Paste or drop a character dump first.';
            return;
          }
          try {
            window.sessionStorage.setItem(LOCAL_DUMP_STORAGE_KEY, text);
          } catch (_) {
            // ignore storage errors
          }
          window.location.href = '/morgues.html#local';
        });
      }

      if (els.btnSubmitDump && els.dumpText) {
        els.btnSubmitDump.addEventListener('click', async () => {
          const text = els.dumpText.value.trim();
          if (!text) {
            if (els.submitStatus) els.submitStatus.textContent = 'Paste or drop a character dump first.';
            return;
          }
          if (els.submitStatus) els.submitStatus.textContent = 'Parsing & submitting dump...';
          try {
            const res = await fetch('/api/morgues/submit', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
              body: JSON.stringify({ game: state.game, text }),
            });
            const data = await res.json();
            if (res.ok && data.ok) {
              const p = data.parsed || {};
              if (els.submitStatus) {
                els.submitStatus.textContent = (data.message || 'Parsed!') + ' [' + (p.player || 'Wanderer') + ' · XL ' + (p.xl || 1) + ' · Score ' + formatNum(p.score) + ']';
              }
              if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('morgue_submit', p.game || state.game);
              if (data.persisted) loadLadder();
            } else if (els.submitStatus) {
              els.submitStatus.textContent = 'Submission failed: ' + (data.error || ('HTTP ' + res.status));
            }
          } catch (_) {
            const localParsed = parseDumpClient(text);
            if (els.submitStatus) {
              els.submitStatus.textContent = 'Parsed offline: ' + localParsed.player + ' (' + localParsed.species + ' ' + localParsed.background + ', XL ' + localParsed.xl + '). Open in Morgue Inspector to view!';
            }
          }
        });
      }
    }

    if (els.btnFrog) {
      els.btnFrog.addEventListener('click', () => {
        state.game = 'frogcrawl';
        state.mode = 'all';
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('ladder_tab', 'frogcrawl');
        renderFilters();
        loadLadder();
      });
    }
    if (els.btnCB) {
      els.btnCB.addEventListener('click', () => {
        state.game = 'crawlband';
        state.mode = 'all';
        if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('ladder_tab', 'crawlband');
        renderFilters();
        loadLadder();
      });
    }

    wireSubmitPanel();
    renderFilters();
    loadLadder();
  }

  /* ------------------------------------------------------------------------
     Page 2: Morgue Inspector & Archive (/morgues.html)
     ------------------------------------------------------------------------ */
  function initMorguesPage() {
    let activeDumpText = '';
    let activeDumpId = '';

    const els = {
      remoteForm: document.getElementById('morgue-remote-form'),
      idInput: document.getElementById('morgue-id-input'),
      btnCopy: document.getElementById('btn-copy-permalink'),
      btnSampleFrog: document.getElementById('btn-sample-frog'),
      btnSampleCB: document.getElementById('btn-sample-cb'),
      dropZone: document.getElementById('morgue-drop-zone'),
      fileInput: document.getElementById('morgue-file-input'),
      pasteInput: document.getElementById('morgue-paste-input'),
      btnInspectPaste: document.getElementById('btn-inspect-paste'),
      btnDownload: document.getElementById('btn-download-dump'),
      statusText: document.getElementById('morgue-status-text'),
      summaryCard: document.getElementById('morgue-summary-card'),
      badges: document.getElementById('morgue-badges'),
      charHeading: document.getElementById('morgue-char-heading'),
      sourceChip: document.getElementById('morgue-source-chip'),
      summaryGrid: document.getElementById('morgue-summary-grid'),
      viewer: document.getElementById('morgue-viewer'),
      recentList: document.getElementById('morgue-recent-list'),
    };

    function classifyLine(line) {
      if (/Chaos Ascended|Serpent Slayer|Escaped with the Orb|You have won the game/i.test(line)) {
        return 'morgue-line morgue-line-win';
      }
      if (/Slain by|Killed by|Succumbed to|Blasted by|Burned by/i.test(line)) {
        return 'morgue-line morgue-line-death';
      }
      if (/^\s*Runes:|rune of Zot|Branches Visited:/i.test(line)) {
        return 'morgue-line morgue-line-rune';
      }
      if (/^\s*\[[^\]]+\]\s*$|^\s*(?:FrogCrawl|Dungeon Crawl Stone Soup).*version|^\s*Notes\s*$|^\s*Turn\s*\|\s*Place/i.test(line)) {
        return 'morgue-line morgue-line-head';
      }
      if (/^\s*[a-zA-Z]\s*[-)]\s*the\s+|artifact|Set:/i.test(line)) {
        return 'morgue-line morgue-line-art';
      }
      return 'morgue-line';
    }

    function renderDump(text, sourceLabel, remoteId) {
      activeDumpText = String(text || '');
      activeDumpId = remoteId || '';
      if (!activeDumpText.trim()) return;

      const parsed = parseDumpClient(activeDumpText);
      if (els.summaryCard) els.summaryCard.classList.remove('hidden');
      if (els.viewer) els.viewer.classList.remove('hidden');

      if (els.badges) {
        els.badges.innerHTML = '';
        els.badges.appendChild(el('span', 'badge ' + (parsed.game === 'frogcrawl' ? 'badge-frog' : 'badge-gold'), parsed.game === 'frogcrawl' ? 'FrogCrawl' : 'CrawlBand'));
        if (parsed.version) els.badges.appendChild(el('span', 'stat-chip', parsed.version));
        if (parsed.tainted) {
          els.badges.appendChild(el('span', 'badge badge-crimson', 'Modified / Sandbox — Unscored'));
        } else if (parsed.challenge) {
          els.badges.appendChild(el('span', 'badge badge-gold', 'Challenge Run (Ladder-Legal)'));
        }
        if (parsed.outcome === 'win') {
          els.badges.appendChild(el('span', 'badge badge-emerald', parsed.victory_tier || 'Victory'));
        } else if (parsed.killer) {
          els.badges.appendChild(el('span', 'badge badge-crimson', 'Slain by ' + parsed.killer));
        }
      }

      if (els.charHeading) {
        const build = [parsed.species, parsed.background].filter(Boolean).join(' ');
        els.charHeading.textContent = parsed.player + (build ? (' — ' + build) : '') + (parsed.personality ? (' (' + parsed.personality + ')') : '');
      }
      if (els.sourceChip) els.sourceChip.textContent = sourceLabel || 'Local Dump';

      if (els.summaryGrid) {
        els.summaryGrid.innerHTML = '';
        const stats = [
          ['Experience Level', 'XL ' + parsed.xl],
          ['Score', formatNum(parsed.score)],
          ['Turns', formatNum(parsed.turns)],
          ['God / Patron', parsed.god || 'Godless'],
        ];
        if (parsed.game === 'frogcrawl') {
          stats.push(['Runes Claimed', String(parsed.runes)]);
          if (parsed.world_preset) stats.push(['World Preset', parsed.world_preset]);
        }
        stats.forEach(([label, val]) => {
          const tile = el('div', 'morgue-stat-tile');
          tile.appendChild(el('span', 'morgue-stat-label', label));
          tile.appendChild(el('span', 'morgue-stat-val', val));
          els.summaryGrid.appendChild(tile);
        });
      }

      if (els.viewer) {
        els.viewer.innerHTML = '';
        const frag = document.createDocumentFragment();
        activeDumpText.replace(/\r\n/g, '\n').split('\n').forEach((line) => {
          frag.appendChild(el('span', classifyLine(line), line || ' '));
        });
        els.viewer.appendChild(frag);
      }

      if (els.statusText) {
        els.statusText.textContent = 'Inspecting ' + (sourceLabel || 'character dump') + ' (' + activeDumpText.split('\n').length + ' lines).';
      }
      if (window.CrawlBandAnalytics) window.CrawlBandAnalytics.track('morgue_view', parsed.game);
    }

    async function loadRemoteMorgue(id) {
      const clean = String(id || '').trim();
      if (!clean) return;
      if (els.statusText) els.statusText.textContent = 'Fetching morgue "' + clean + '" via same-origin proxy...';
      try {
        const res = await fetch('/api/morgues?id=' + encodeURIComponent(clean), { headers: { Accept: 'application/json' } });
        const data = await res.json();
        if (res.ok && data.ok && data.text) {
          if (els.idInput) els.idInput.value = clean;
          renderDump(data.text, data.source === 'r2' ? ('R2 Archive: ' + clean) : ('WebTiles: ' + clean), clean);
          const url = new URL(window.location.href);
          url.searchParams.set('id', clean);
          window.history.replaceState({}, '', url.toString());
        } else if (els.statusText) {
          els.statusText.textContent = 'Could not find remote morgue "' + clean + '" (' + (data.error || ('HTTP ' + res.status)) + ').';
        }
      } catch (_) {
        if (els.statusText) els.statusText.textContent = 'Network unavailable — drop a local .txt dump to inspect offline.';
      }
    }

    async function loadRecentArchive() {
      if (!els.recentList) return;
      try {
        const res = await fetch('/api/morgues?limit=12', { headers: { Accept: 'application/json' } });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const data = await res.json();
        const list = Array.isArray(data.morgues) ? data.morgues : [];
        els.recentList.innerHTML = '';
        if (!list.length) {
          els.recentList.textContent = 'No archived runs in D1 yet — enter any WebTiles morgue path above, browse frogcrawl.crawlband.org/morgues/, or click a sample dump to test the inspector!';
          return;
        }
        const grid = el('div', 'live-games-grid');
        list.forEach((m) => {
          const btn = el('button', 'live-game-card');
          btn.type = 'button';
          const top = el('div', 'live-game-top');
          top.appendChild(el('strong', '', m.player || 'Wanderer'));
          top.appendChild(el('span', 'badge ' + (m.game === 'frogcrawl' ? 'badge-frog' : 'badge-gold'), m.game === 'frogcrawl' ? 'FrogCrawl' : 'CrawlBand'));
          btn.appendChild(top);
          btn.appendChild(el('div', 'live-game-meta', [m.species, m.background].filter(Boolean).join(' ') + ' · XL ' + (m.xl || 1)));
          btn.addEventListener('click', () => {
            if (m.morgue_key) loadRemoteMorgue(m.morgue_key);
          });
          grid.appendChild(btn);
        });
        els.recentList.appendChild(grid);
      } catch (_) {
        els.recentList.textContent = 'Offline / local preview mode — drag & drop any .txt dump above or click a sample dump to inspect!';
      }
    }

    function readLocalFile(file) {
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        const text = String(reader.result || '').slice(0, 131072);
        if (els.pasteInput) els.pasteInput.value = text;
        renderDump(text, 'Local File: ' + file.name, '');
      };
      reader.readAsText(file);
    }

    if (els.remoteForm && els.idInput) {
      els.remoteForm.addEventListener('submit', (e) => {
        e.preventDefault();
        loadRemoteMorgue(els.idInput.value);
      });
    }

    if (els.btnCopy) {
      els.btnCopy.addEventListener('click', async () => {
        const url = activeDumpId
          ? (window.location.origin + '/morgues.html?id=' + encodeURIComponent(activeDumpId))
          : window.location.href;
        try {
          await navigator.clipboard.writeText(url);
          if (els.statusText) els.statusText.textContent = 'Copied permalink: ' + url;
        } catch (_) {
          if (els.statusText) els.statusText.textContent = 'Permalink: ' + url;
        }
      });
    }

    if (els.btnSampleFrog) {
      els.btnSampleFrog.addEventListener('click', () => {
        if (els.pasteInput) els.pasteInput.value = SAMPLE_FROGCRAWL_MORGUE;
        renderDump(SAMPLE_FROGCRAWL_MORGUE, 'Sample FrogCrawl v1.4.0 Serpent Slayer Morgue', '');
      });
    }
    if (els.btnSampleCB) {
      els.btnSampleCB.addEventListener('click', () => {
        if (els.pasteInput) els.pasteInput.value = SAMPLE_CRAWLBAND_DUMP;
        renderDump(SAMPLE_CRAWLBAND_DUMP, 'Sample CrawlBand Character Dump', '');
      });
    }
    if (els.btnInspectPaste && els.pasteInput) {
      els.btnInspectPaste.addEventListener('click', () => {
        if (els.pasteInput.value.trim()) {
          renderDump(els.pasteInput.value, 'Pasted Character Dump', '');
        }
      });
    }
    if (els.btnDownload) {
      els.btnDownload.addEventListener('click', () => {
        if (!activeDumpText.trim()) return;
        const blob = new Blob([activeDumpText], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = (activeDumpId ? activeDumpId.split('/').pop() : 'character-dump.txt');
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      });
    }

    if (els.fileInput) {
      els.fileInput.addEventListener('change', () => {
        if (els.fileInput.files && els.fileInput.files[0]) readLocalFile(els.fileInput.files[0]);
      });
    }
    if (els.dropZone) {
      els.dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        els.dropZone.classList.add('is-dragover');
      });
      els.dropZone.addEventListener('dragleave', () => els.dropZone.classList.remove('is-dragover'));
      els.dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        els.dropZone.classList.remove('is-dragover');
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
          readLocalFile(e.dataTransfer.files[0]);
        }
      });
    }

    // Auto-load from ?id= query param or #local sessionStorage handoff from /play
    try {
      const params = new URLSearchParams(window.location.search || '');
      const qId = params.get('id');
      const qSample = params.get('sample');
      if (qId) {
        loadRemoteMorgue(qId);
      } else if (qSample === 'frogcrawl') {
        if (els.pasteInput) els.pasteInput.value = SAMPLE_FROGCRAWL_MORGUE;
        renderDump(SAMPLE_FROGCRAWL_MORGUE, 'Sample FrogCrawl v1.4.0 Serpent Slayer Morgue', '');
      } else if (qSample === 'crawlband') {
        if (els.pasteInput) els.pasteInput.value = SAMPLE_CRAWLBAND_DUMP;
        renderDump(SAMPLE_CRAWLBAND_DUMP, 'Sample CrawlBand Character Dump', '');
      } else if (window.location.hash === '#local') {
        const pending = window.sessionStorage.getItem(LOCAL_DUMP_STORAGE_KEY);
        if (pending) {
          if (els.pasteInput) els.pasteInput.value = pending;
          renderDump(pending, 'Exported from CrawlBand Browser Session (/persist/user/)', '');
        }
      }
    } catch (_) {
      // ignore
    }

    loadRecentArchive();
  }

  document.addEventListener('DOMContentLoaded', () => {
    const page = document.body ? document.body.getAttribute('data-page') : '';
    if (page === 'ladder') initLadderPage();
    else if (page === 'morgues') initMorguesPage();
  });
})();
