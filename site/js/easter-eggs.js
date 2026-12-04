/* ==========================================================================
   CrawlBand Tasteful Roguelike References & Easter Eggs (site/js/easter-eggs.js)
   - Global F10 Tiles <-> ASCII shortcut
   - Cornucopia Bank & Insurance Services of Anambar modal (corny.txt homage)
   - Hidden keyboard phrases (salmiak, apina, morgoth, serpent, xom) & frog emblem
   ========================================================================== */

(function () {
  'use strict';

  const FLAVOR_TOASTS = [
    'You hear a distant ribbit from Apina Island...',
    'The Serpent of Chaos eyes your browser with mild amusement.',
    'A fleeing Mori Troll insists he is a head of state!',
    'Salmiakki detected. +10 Mood, +100% FrogComposband Nostalgia.',
    'You feel an urge to press ^O and auto-explore this webpage.',
    'Xom thinks your choice of web browser is hilarious! (Wait, wrong dungeon.)',
    'Cornucopia Bank reminds you: loans compound at 10% per diem. Have a nice crawl!',
    'Implorington III ("That Two-Faced Bastard") sends his regards from Anambar.'
  ];

  const SECRET_PHRASES = {
    salmiak: 'Salmiakki stash uncovered! FrogComposband 7.x heritage honored.',
    apina: 'You hear a distant ribbit from Apina Island... The Frog watches.',
    serpent: 'The Serpent of Chaos coils beneath the Angband Vaults. Bring rChaos!',
    morgoth: 'Morgoth, Lord of Darkness, still prefers 80x24 ASCII. Press F10 to pay respects.',
    xom: 'Xom momentarily considers turning your scrollbar into a wand of polymorph.',
    corny: 'Cornucopia of Anambar: Unlike some insurers, we DO cover acts of God!'
  };

  let toastRegion = null;
  let emblemIndex = 0;

  function ensureToastRegion() {
    if (!toastRegion) {
      toastRegion = document.createElement('div');
      toastRegion.className = 'toast-region';
      toastRegion.setAttribute('aria-live', 'polite');
      document.body.appendChild(toastRegion);
    }
    return toastRegion;
  }

  function showToast(text) {
    const region = ensureToastRegion();
    const toast = document.createElement('div');
    toast.className = 'flavor-toast';
    toast.textContent = text;
    region.appendChild(toast);
    while (region.children.length > 3) {
      region.removeChild(region.firstChild);
    }
    window.setTimeout(() => {
      if (toast.parentNode === region) {
        region.removeChild(toast);
      }
    }, 4400);
  }

  window.CrawlBandToast = showToast;

  function ensureCornucopiaModal() {
    let modal = document.getElementById('cornucopia-modal');
    if (modal) return modal;

    modal = document.createElement('div');
    modal.id = 'cornucopia-modal';
    modal.className = 'modal-backdrop hidden';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-labelledby', 'corny-modal-title');

    modal.innerHTML =
      '<div class="modal-panel">' +
        '<div class="modal-header">' +
          '<div>' +
            '<span class="badge badge-gold">Anambar Financial Notice</span>' +
            '<h3 id="corny-modal-title">Cornucopia Banking &amp; Insurance Services</h3>' +
          '</div>' +
          '<button type="button" class="modal-close" id="corny-close" aria-label="Close modal">&times;</button>' +
        '</div>' +
        '<p>Cornucopia of Anambar (&ldquo;Cornucopia&rdquo;) is your only option for personal banking, ' +
        '<em>highly interesting</em> loans, and item insurance. By reading this popup, you signify ' +
        'agreement to all terms herein, which may be revised without explicit notice.</p>' +
        '<div class="modal-section-title">Deposit Accounts &amp; Loans</div>' +
        '<ul>' +
          '<li><strong>Deposit Fee:</strong> 500 gold pieces (or 0.02%, whichever is higher), paid immediately. Deposits earn a generous <strong>0.01% per diem</strong>.</li>' +
          '<li><strong>Highly Interesting Loans:</strong> Compound at <strong>10% per diem</strong>, starting immediately and every midnight thereafter. No hard deadline &mdash; we are happy to repossess your estate.</li>' +
          '<li><strong>Item Insurance:</strong> Disenchantment &amp; Destruction policies available (max 4 active). <em>Unlike some insurance companies, however, we do cover acts of God.</em></li>' +
          '<li><strong>Exposure Limits:</strong> Instituted following substantial losses involving adventurer <strong>Implorington III (&ldquo;That Two-Faced Bastard&rdquo;)</strong>.</li>' +
        '</ul>' +
        '<div class="modal-section-title">Legal Disclaimer &amp; Dispute Resolution</div>' +
        '<p class="entry-sub">IN NO EVENT SHALL CORNUCOPIA OF ANAMBAR BE LIABLE UNDER WARRANTY, CONTRACT, TORT, EXTORT, OR ANY OTHER LEGAL THEORY. ALL DISPUTES SHALL BE GOVERNED BY THE WHIMS OF THE MAINTAINER WITHOUT ANY REGARD TO ANY ACTUAL LAWS.</p>' +
        '<div class="hero-ctas">' +
          '<button type="button" class="btn btn-primary btn-sm" id="corny-open-acct">Open Deposit Account (500 Au Fee)</button>' +
          '<button type="button" class="btn btn-secondary btn-sm" id="corny-dismiss">Flee to Outpost</button>' +
        '</div>' +
      '</div>';

    document.body.appendChild(modal);

    function close() {
      modal.classList.add('hidden');
    }

    modal.querySelector('#corny-close').addEventListener('click', close);
    modal.querySelector('#corny-dismiss').addEventListener('click', close);
    modal.querySelector('#corny-open-acct').addEventListener('click', () => {
      showToast('Transaction declined: insufficient gold in browser wallet (500 Au fee required).');
      close();
    });
    modal.addEventListener('click', (e) => {
      if (e.target === modal) close();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !modal.classList.contains('hidden')) close();
    });

    return modal;
  }

  function isEditableTarget(el) {
    if (!el) return false;
    const tag = el.tagName;
    return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable;
  }

  document.addEventListener('DOMContentLoaded', () => {
    // Cornucopia Bank footer trigger
    document.querySelectorAll('[data-open-cornucopia]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const modal = ensureCornucopiaModal();
        modal.classList.remove('hidden');
      });
    });

    // Subtle frog/serpent emblem in footer
    document.querySelectorAll('[data-frog-emblem]').forEach((btn) => {
      btn.addEventListener('click', () => {
        showToast(FLAVOR_TOASTS[emblemIndex % FLAVOR_TOASTS.length]);
        emblemIndex += 1;
      });
    });

    // Announce display mode switches when triggered interactively
    window.addEventListener('crawlband:displaymode', (evt) => {
      if (evt.detail && evt.detail.silent) return;
      const mode = evt.detail ? evt.detail.mode : 'tiles';
      showToast(
        mode === 'ascii'
          ? '[F10] Switched to Classic Colored ASCII Mode.'
          : '[F10] Switched to 32x32 DCSS 0.35.0 CC0 Tile Mode.'
      );
    });

    // Global F10 toggle + secret roguelike phrases
    let typedBuffer = '';
    document.addEventListener('keydown', (evt) => {
      if (evt.key === 'F10') {
        if (!isEditableTarget(evt.target) && window.CrawlBandSprites) {
          evt.preventDefault();
          window.CrawlBandSprites.toggleDisplayMode(false);
        }
        return;
      }

      if (isEditableTarget(evt.target) || evt.ctrlKey || evt.metaKey || evt.altKey) {
        return;
      }

      if (evt.key && evt.key.length === 1 && /^[a-zA-Z]$/.test(evt.key)) {
        typedBuffer = (typedBuffer + evt.key.toLowerCase()).slice(-12);
        const keys = Object.keys(SECRET_PHRASES);
        for (let i = 0; i < keys.length; i += 1) {
          if (typedBuffer.endsWith(keys[i])) {
            showToast(SECRET_PHRASES[keys[i]]);
            typedBuffer = '';
            break;
          }
        }
      }
    });
  });
})();
