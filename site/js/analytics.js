/* CrawlBand First-Party Analytics (cookie-less, GPC/DNT-honoring, strict CSP) */
(function () {
  'use strict';

  const ENDPOINT = '/api/event';
  const ALLOWED = new Set([
    'pageview', 'game_boot', 'sprint_select', 'download_click', 'install_copy',
    'catalog_tab', 'pwa_install', 'save_export', 'toggle_tiles', 'toggle_audio',
    'toggle_juice', 'combat_preview', 'webtiles_launch', 'spectate_click',
    'morgue_view', 'ladder_tab', 'game_switch'
  ]);

  const clean = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9_/:.-]/g, '').slice(0, 64);

  function optOut() {
    try {
      return navigator.globalPrivacyControl === true ||
        navigator.doNotTrack === '1' || window.doNotTrack === '1' || navigator.msDoNotTrack === '1' ||
        (location.protocol !== 'https:' && location.protocol !== 'http:');
    } catch (_) {
      return true;
    }
  }

  function normPath() {
    let p = (location.pathname || '/').toLowerCase().replace(/\.html$/, '').replace(/\/+$/, '');
    return clean(!p || p === '/index' ? '/' : p) || '/';
  }

  function refHost() {
    if (!document.referrer) return 'direct';
    try {
      const h = (new URL(document.referrer).hostname || '').toLowerCase();
      return !h || h === location.hostname.toLowerCase() ? 'direct' : (clean(h) || 'direct');
    } catch (_) {
      return 'direct';
    }
  }

  function detectDevice() {
    const coarse = Boolean(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    const minDim = Math.min(window.innerWidth || 1024, window.innerHeight || 768);
    if (coarse && minDim >= 600) return 'tablet';
    return (coarse || (window.innerWidth || 1024) <= 768) ? 'mobile' : 'desktop';
  }

  function detectSurface() {
    return ((window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) ||
      window.navigator.standalone === true) ? 'pwa' : 'browser';
  }

  function track(eventName, detail, val) {
    if (optOut()) return;
    const e = clean(eventName);
    if (!ALLOWED.has(e)) return;
    const payload = { e, p: normPath(), d: clean(detail), r: refHost(), dev: detectDevice(), surf: detectSurface() };
    if (typeof val === 'number' && Number.isFinite(val)) payload.v = Math.max(0, Math.min(60000, Math.round(val)));
    const body = JSON.stringify(payload);
    try {
      if (typeof navigator.sendBeacon === 'function' &&
        navigator.sendBeacon(ENDPOINT, new Blob([body], { type: 'application/json' }))) return;
    } catch (_) {}
    try {
      if (typeof fetch === 'function') {
        fetch(ENDPOINT, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body, keepalive: true, credentials: 'omit'
        }).catch(() => {});
      }
    } catch (_) {}
  }

  window.CrawlBandAnalytics = { track };

  const fire = () => {
    let sp = '';
    try { sp = clean(new URLSearchParams(location.search).get('sprint')); } catch (_) {}
    track('pageview', sp);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fire, { once: true });
  else fire();
})();
